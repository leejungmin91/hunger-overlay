import sys

from PyQt6.QtCore import QObject, QPointF, QRectF, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QFont, QGuiApplication, QIcon, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QWidget

from . import match, ocr, store


class Worker(QObject):
    done = pyqtSignal(object)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.reader = None

    def read(self, image):
        try:
            if self.reader is None:
                self.reader = ocr.Reader(self.config["language"])
            self.done.emit(match.find_all(self.reader.lines(image), store.load_quests()))
        except Exception as error:
            self.done.emit(error)


class Panel(QWidget):
    tick = pyqtSignal(object)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.result = None
        self.results = []
        self.message = "퀘스트 창을 찾는 중"
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.screen_ = ocr.pick_screen(config["monitor"])
        screen = self.screen_.availableGeometry()
        width, height = 340, min(220 + config["map_size"], screen.height())
        left = screen.x() + int(screen.width() * config["panel"][0])
        top = screen.y() + int(screen.height() * config["panel"][1])
        self.setGeometry(
            max(screen.x(), min(left, screen.right() - width)),
            max(screen.y(), min(top, screen.bottom() - height)),
            width,
            height,
        )
        self.empty = 0
        self.thread = QThread(self)
        self.worker = Worker(config)
        self.worker.moveToThread(self.thread)
        self.tick.connect(self.worker.read)
        self.worker.done.connect(self.show_result)
        self.thread.start()
        self.busy = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.ask)
        self.timer.start(config["interval_ms"])
        self.ask()

    def ask(self):
        if not self.busy:
            self.busy = True
            self.tick.emit(ocr.grab(self.screen_, self.config["region"]))

    def show_result(self, result):
        self.busy = False
        if isinstance(result, Exception):
            self.message = f"읽기 오류: {result}"
            self.result = None
        elif result:
            self.empty = 0
            self.results = result
            self.result = result[0]
        else:
            self.empty += 1
            if self.empty >= 3:
                self.result = None
                self.results = []
                self.message = "퀘스트 창을 찾는 중"
        self.update()

    def stop(self):
        self.timer.stop()
        self.thread.quit()
        self.thread.wait()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(16, 16, 18, 205))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 8, 8)
        width = self.width() - 24
        y = 12
        if self.result is None:
            painter.setPen(QColor(200, 200, 200))
            painter.setFont(QFont("Malgun Gothic", 10))
            painter.drawText(QRectF(12, y, width, 40), int(Qt.TextFlag.TextWordWrap), self.message)
            return
        quest = self.result.quest
        objectives = quest.get("objectives", [])
        index = self.result.objective_index
        objective = objectives[index] if 0 <= index < len(objectives) else None
        painter.setPen(QColor(236, 200, 120))
        painter.setFont(QFont("Malgun Gothic", 11, QFont.Weight.Bold))
        painter.drawText(QRectF(12, y, width, 22), int(Qt.AlignmentFlag.AlignLeft), quest["name"])
        y += 26
        painter.setFont(QFont("Malgun Gothic", 10))
        painter.setPen(QColor(235, 235, 235))
        if objective is None:
            painter.drawText(QRectF(12, y, width, 40), int(Qt.TextFlag.TextWordWrap), "지금 단계를 못 읽었어요")
            return
        step = f"{index + 1}/{len(objectives)}  {objective['text']}"
        if self.result.progress:
            step += f"  ({self.result.progress[0]}/{self.result.progress[1]})"
        painter.drawText(QRectF(12, y, width, 40), int(Qt.TextFlag.TextWordWrap), step)
        y += 44
        if objective.get("note"):
            painter.setPen(QColor(170, 200, 170))
            painter.drawText(QRectF(12, y, width, 40), int(Qt.TextFlag.TextWordWrap), objective["note"])
            y += 44
        painter.setPen(QColor(150, 150, 150))
        for other in self.results[1:4]:
            steps = other.quest.get("objectives", [])
            text = steps[other.objective_index]["text"] if 0 <= other.objective_index < len(steps) else ""
            painter.drawText(QRectF(12, y, width, 20), int(Qt.AlignmentFlag.AlignLeft), f"{other.quest['name']}: {text}")
            y += 22
        path = store.map_image(objective.get("map"))
        if path is None or objective.get("x") is None:
            return
        size = self.config["map_size"]
        picture = QPixmap(str(path)).scaled(
            size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        )
        painter.drawPixmap(12, y, picture)
        point = QPointF(12 + picture.width() * objective["x"], y + picture.height() * objective["y"])
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(0, 0, 0), 5))
        painter.drawEllipse(point, 9, 9)
        painter.setPen(QPen(QColor(255, 70, 70), 3))
        painter.drawEllipse(point, 9, 9)


def run():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    panel = Panel(store.load_config())
    panel.show()
    dot = QPixmap(32, 32)
    dot.fill(QColor(236, 200, 120))
    tray = QSystemTrayIcon(QIcon(dot), app)
    menu = QMenu()
    toggle = QAction("보이기/숨기기", menu)
    toggle.triggered.connect(lambda: panel.setVisible(not panel.isVisible()))
    leave = QAction("끝내기", menu)
    leave.triggered.connect(app.quit)
    menu.addAction(toggle)
    menu.addAction(leave)
    tray.setContextMenu(menu)
    tray.setToolTip("Hunger overlay")
    tray.show()
    app.aboutToQuit.connect(panel.stop)
    return app.exec()
