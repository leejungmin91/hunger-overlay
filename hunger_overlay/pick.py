import sys

from PyQt6.QtCore import QPoint, QRect, Qt
from PyQt6.QtGui import QColor, QGuiApplication, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QApplication, QWidget

from . import ocr, store


class Region(QWidget):
    def __init__(self, config, done):
        super().__init__()
        self.config = config
        self.done = done
        self.screen_ = ocr.pick_screen(config["monitor"])
        self.shot = self.screen_.grabWindow(0)
        self.start = None
        self.box = None
        self.panel = None
        self.finished = False
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setGeometry(self.screen_.geometry())
        self.setCursor(Qt.CursorShape.CrossCursor)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.drawPixmap(self.rect(), self.shot)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 90))
        painter.setPen(QColor(255, 255, 255))
        painter.drawText(20, 30, "왼쪽 끌기: 읽을 영역 / 오른쪽 클릭: 안내 창 자리 / Enter: 저장 / Esc: 취소")
        if self.box:
            painter.setPen(QPen(QColor(80, 220, 120), 2))
            painter.drawRect(self.box)
        if self.panel:
            painter.setPen(QPen(QColor(236, 200, 120), 2))
            painter.drawRect(QRect(self.panel, self.panel + QPoint(340, 220 + self.config["map_size"])))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            self.panel = event.pos()
        else:
            self.start = event.pos()
            self.box = QRect(self.start, self.start)
        self.update()

    def mouseMoveEvent(self, event):
        if self.start is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.box = QRect(self.start, event.pos()).normalized()
            self.update()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.finish(False)
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            width, height = self.width(), self.height()
            if self.box and self.box.width() > 10 and self.box.height() > 10:
                self.config["region"] = [
                    round(self.box.x() / width, 4),
                    round(self.box.y() / height, 4),
                    round(self.box.width() / width, 4),
                    round(self.box.height() / height, 4),
                ]
            if self.panel:
                self.config["panel"] = [round(self.panel.x() / width, 4), round(self.panel.y() / height, 4)]
            store.save_config(self.config)
            print("saved", self.config["region"], self.config["panel"])
            self.finish(True)

    def finish(self, saved):
        if not self.finished:
            self.finished = True
            self.close()
            self.done(saved)

    def closeEvent(self, event):
        if not self.finished:
            self.finished = True
            self.done(False)
        super().closeEvent(event)


class Spot(QWidget):
    def __init__(self, quest, index, name, done):
        super().__init__()
        self.quest, self.index, self.name, self.done = quest, index, name, done
        self.finished = False
        self.picture = QPixmap(str(store.map_image(name)))
        area = QGuiApplication.primaryScreen().availableGeometry()
        self.picture = self.picture.scaled(
            area.width() - 80, area.height() - 120, Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.setFixedSize(self.picture.size())
        self.setWindowTitle(f"{quest['name']} / {quest['objectives'][index]['text']}: 위치를 클릭")
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setCursor(Qt.CursorShape.CrossCursor)

    def paintEvent(self, event):
        QPainter(self).drawPixmap(0, 0, self.picture)

    def mousePressEvent(self, event):
        x, y = round(event.pos().x() / self.width(), 4), round(event.pos().y() / self.height(), 4)
        try:
            saved = store.set_spot(self.quest["name"], self.quest["objectives"][self.index]["text"], self.name, x, y)
        except (OSError, ValueError) as error:
            print(error)
            saved = False
        print("saved" if saved else "not saved", x, y)
        self.finished = True
        self.close()
        self.done(saved)

    def closeEvent(self, event):
        if not self.finished:
            self.finished = True
            self.done(False)
        super().closeEvent(event)


def calibrate():
    app = QApplication(sys.argv)
    window = Region(store.load_config(), lambda saved: app.quit())
    window.showFullScreen()
    window.activateWindow()
    return app.exec()


def mark(quest_name, number, map_name):
    from . import match

    quests = store.own_quests()
    index = match.closest(quest_name, quests)
    if index < 0:
        raise SystemExit(f"no quest like: {quest_name}")
    quest = quests[index]
    if not 1 <= number <= len(quest.get("objectives", [])):
        raise SystemExit(f"{quest['name']} has {len(quest.get('objectives', []))} objectives")
    if store.map_image(map_name) is None:
        raise SystemExit(f"put the map picture at data/maps/{map_name}.png first")
    app = QApplication(sys.argv)
    window = Spot(quest, number - 1, map_name, lambda saved: app.quit())
    window.show()
    return app.exec()
