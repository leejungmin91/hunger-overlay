import subprocess
import sys

from PyQt6.QtCore import QObject, QPointF, QRectF, Qt, QThread, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QDesktopServices, QFont, QFontMetrics, QIcon, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QApplication, QInputDialog, QMenu, QMessageBox, QSystemTrayIcon, QWidget

from . import match, ocr, store

MARGIN = 12
ROW = 18
MAP_MIN = 140


class Worker(QObject):
    done = pyqtSignal(str, object)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.reader = None

    def read(self, mode, image):
        try:
            if self.reader is None:
                self.reader = ocr.Reader(self.config["language"])
            self.done.emit(mode, match.split(self.reader.rows(image)))
        except Exception as error:
            self.done.emit(mode, error)


class Panel(QWidget):
    tick = pyqtSignal(str, object)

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
        self.place()
        self.empty = 0
        self.pending = None
        self.thread = QThread(self)
        self.worker = Worker(config)
        self.worker.moveToThread(self.thread)
        self.tick.connect(self.worker.read)
        self.worker.done.connect(self.take)
        self.thread.start()
        self.busy = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.ask)
        self.timer.start(config["interval_ms"])
        self.ask()

    def place(self):
        self.screen_ = ocr.pick_screen(self.config["monitor"])
        screen = self.screen_.availableGeometry()
        width, height = 340, min(220 + self.config["map_size"], screen.height())
        left = screen.x() + int(screen.width() * self.config["panel"][0])
        top = screen.y() + int(screen.height() * self.config["panel"][1])
        self.setGeometry(
            max(screen.x(), min(left, screen.right() - width)),
            max(screen.y(), min(top, screen.bottom() - height)),
            width,
            height,
        )

    def ask(self, mode="show"):
        if self.busy:
            if mode != "show":
                self.pending = mode
            return
        self.busy = True
        self.tick.emit(mode, ocr.grab(self.screen_, self.config["region"]))

    def take(self, mode, blocks):
        self.busy = False
        try:
            self.use(mode, blocks)
        except Exception as error:
            if mode == "show":
                self.show_result(error)
            else:
                tell("오류", str(error))
        if self.pending:
            mode, self.pending = self.pending, None
            self.ask(mode)

    def use(self, mode, blocks):
        if mode == "show":
            self.show_result(blocks if isinstance(blocks, Exception) else match.find_all(blocks, store.load_quests()))
        elif isinstance(blocks, Exception):
            tell("읽기 오류", str(blocks))
        elif mode == "learn":
            quests = store.own_quests()
            added = match.new_quests(blocks, quests)
            if added:
                store.save_quests(quests + added)
                tell("퀘스트 등록", "\n".join(f"{q['name']}  ({len(q['objectives'])})" for q in added))
            else:
                tell("퀘스트 등록", "새로 등록할 퀘스트가 없어요.\n\n" + "\n".join(match.describe(blocks, [])[:-1]))
        else:
            tell("읽은 글자", "\n".join(match.describe(blocks, match.find_all(blocks, store.load_quests()))))

    def show_result(self, result):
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


def tell(title, text):
    box = QMessageBox(QMessageBox.Icon.NoIcon, title, text or "(없음)")
    box.setWindowFlags(box.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
    box.exec()


def open_file(path):
    if sys.platform == "win32" and path.is_file():
        subprocess.Popen(["notepad.exe", str(path)])
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


class Tray:
    def __init__(self, app, panel):
        self.app, self.panel, self.window = app, panel, None
        dot = QPixmap(32, 32)
        dot.fill(QColor(236, 200, 120))
        self.icon = QSystemTrayIcon(QIcon(dot), app)
        menu = QMenu()
        for label, action in (
            ("보이기/숨기기", self.toggle),
            ("지금 보이는 퀘스트 등록", lambda: panel.ask("learn")),
            ("지금 읽은 글자 보기", lambda: panel.ask("peek")),
            ("읽을 영역과 창 자리 정하기", self.calibrate),
            ("지도 위치 찍기", self.mark),
            ("퀘스트 메모 고치기", self.edit),
            ("지도 그림 폴더 열기", lambda: open_file(store.ensure() / "maps")),
            ("끝내기", app.quit),
        ):
            item = QAction(label, menu)
            item.triggered.connect(action)
            menu.addAction(item)
        self.menu = menu
        self.icon.setContextMenu(menu)
        self.icon.activated.connect(self.clicked)
        self.icon.setToolTip("Hunger overlay")
        self.icon.show()

    def clicked(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle()

    def toggle(self):
        self.panel.setVisible(not self.panel.isVisible())

    def pause(self):
        self.panel.timer.stop()
        self.panel.hide()
        QApplication.processEvents()

    def resume(self, saved):
        self.window = None
        self.panel.place()
        self.panel.show()
        self.panel.timer.start(self.panel.config["interval_ms"])

    def calibrate(self):
        self.pause()
        QTimer.singleShot(300, self.open_region)

    def open_region(self):
        from . import pick

        self.window = pick.Region(self.panel.config, self.resume)
        self.window.showFullScreen()
        self.window.activateWindow()

    def mark(self):
        from . import pick

        try:
            quests = store.own_quests()
        except ValueError as error:
            tell("지도 위치 찍기", f"quests.json을 읽지 못했어요: {error}")
            return
        steps = [(q, i) for q in quests for i in range(len(q.get("objectives", [])))]
        if not steps:
            tell("지도 위치 찍기", "먼저 '지금 보이는 퀘스트 등록'으로 퀘스트를 등록해 주세요.")
            return
        maps = store.map_names()
        if not maps:
            tell("지도 위치 찍기", "지도 화면을 캡처해서 열리는 폴더에 넣어 주세요.")
            open_file(store.ensure() / "maps")
            return
        labels = [f"{q['name']}  {i + 1}. {q['objectives'][i]['text']}" for q, i in steps]
        label, ok = QInputDialog.getItem(None, "지도 위치 찍기", "단계", labels, 0, False)
        if not ok:
            return
        name, ok = QInputDialog.getItem(None, "지도 위치 찍기", "지도", maps, 0, False)
        if not ok:
            return
        quest, index = steps[labels.index(label)]
        self.window = pick.Spot(quest, index, name, self.marked)
        self.window.show()
        self.window.activateWindow()

    def marked(self, saved):
        self.window = None
        if not saved:
            tell("지도 위치 찍기", "저장하지 않았어요.")

    def edit(self):
        path = store.DATA / "quests.json"
        if not path.exists():
            store.save_quests([])
        open_file(path)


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
    tray = Tray(app, panel)
    app.aboutToQuit.connect(panel.stop)
    code = app.exec()
    tray.icon.hide()
    return code
