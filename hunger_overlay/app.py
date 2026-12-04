import sys

from PyQt6.QtCore import QObject, QPointF, QRectF, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QFont, QFontMetrics, QIcon, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QWidget

from . import match, ocr, store

MARGIN = 12
ROW = 18
MAP_MIN = 140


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
            blocks = match.split(self.reader.rows(image))
            self.done.emit(match.find_all(blocks, store.load_quests()))
        except Exception as error:
            self.done.emit(error)


class Panel(QWidget):
    tick = pyqtSignal(object)

    def __init__(self, config):
        super().__init__()
        self.config = config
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
            self.results = []
        elif result:
            self.empty = 0
            self.results = result
        else:
            self.empty += 1
            if self.empty >= 3:
                self.results = []
                self.message = "퀘스트 창을 찾는 중"
        self.update()

    def stop(self):
        self.timer.stop()
        self.thread.quit()
        self.thread.wait()

    def paintEvent(self, event):
        painter = QPainter(self)
        draw(painter, self.width(), self.height(), self.results, self.message, self.config["map_size"])


def first_map(results):
    for result in results:
        for step in result.steps:
            objective = result.quest["objectives"][step.index]
            path = store.map_image(objective.get("map"))
            if path is not None and objective.get("x") is not None:
                return objective["map"], path
    return None, None


def draw(painter, width, height, results, message, map_size):
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(16, 16, 18, 205))
    painter.drawRoundedRect(QRectF(1, 1, width - 2, height - 2), 8, 8)
    inner = width - 2 * MARGIN
    if not results:
        painter.setPen(QColor(200, 200, 200))
        painter.setFont(QFont("Malgun Gothic", 10))
        painter.drawText(QRectF(MARGIN, MARGIN, inner, 40), int(Qt.TextFlag.TextWordWrap), message)
        return
    name, path = first_map(results)
    room = height - 2 * MARGIN
    rows = sum(1 + len(group.lines) for group in match.fit(results, 1000))
    size = min(map_size, max(MAP_MIN, room - rows * ROW - MARGIN)) if path else 0
    groups = match.fit(results, (room - (size + MARGIN if path else 0)) // ROW)
    spots = []
    y = MARGIN

    def write(text, left, color, bold=False):
        font = QFont("Malgun Gothic", 10, QFont.Weight.Bold if bold else QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(color)
        space = inner - left
        text = QFontMetrics(font).elidedText(text, Qt.TextElideMode.ElideRight, space)
        painter.drawText(QRectF(MARGIN + left, y, space, ROW), int(Qt.AlignmentFlag.AlignVCenter), text)

    for group in groups:
        quest = group.result.quest
        write(quest["name"] + (f"  +{group.hidden}" if group.hidden else ""), 0, QColor(236, 200, 120), True)
        y += ROW
        for kind, value in group.lines:
            if kind == "note":
                write(value, 20, QColor(170, 200, 170))
            else:
                objective = quest["objectives"][value.index]
                if path and objective.get("map") == name and objective.get("x") is not None:
                    spots.append(objective)
                    write(str(len(spots)), 4, QColor(255, 110, 110), True)
                amount = f"  {value.progress[0]}/{value.progress[1]}" if value.progress else ""
                write(objective["text"] + amount, 20, QColor(235, 235, 235))
            y += ROW
    if not path:
        return
    picture = QPixmap(str(path)).scaled(
        inner, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
    )
    top = y + MARGIN
    painter.drawPixmap(MARGIN, top, picture)
    painter.setFont(QFont("Malgun Gothic", 8, QFont.Weight.Bold))
    for number, spot in enumerate(spots, 1):
        point = QPointF(MARGIN + picture.width() * spot["x"], top + picture.height() * spot["y"])
        painter.setPen(QPen(QColor(255, 255, 255), 2))
        painter.setBrush(QColor(200, 40, 40))
        painter.drawEllipse(point, 9, 9)
        painter.drawText(QRectF(point.x() - 9, point.y() - 9, 18, 18), int(Qt.AlignmentFlag.AlignCenter), str(number))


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
