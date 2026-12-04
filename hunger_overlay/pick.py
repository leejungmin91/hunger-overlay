import sys

from PyQt6.QtCore import QPoint, QRect, Qt
from PyQt6.QtGui import QColor, QGuiApplication, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QApplication, QWidget

from . import store


class Region(QWidget):
    def __init__(self, config):
        super().__init__()
        self.config = config
        screens = QGuiApplication.screens()
        self.screen_ = screens[min(max(config["monitor"] - 1, 0), len(screens) - 1)]
        self.shot = self.screen_.grabWindow(0)
        self.start = None
        self.box = None
        self.panel = None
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
            QApplication.quit()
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
            QApplication.quit()


class Spot(QWidget):
    def __init__(self, quests, quest, index, name):
        super().__init__()
        self.quests, self.quest, self.index, self.name = quests, quest, index, name
        self.picture = QPixmap(str(store.map_image(name)))
        area = QGuiApplication.primaryScreen().availableGeometry()
        self.picture = self.picture.scaled(
            area.width() - 80, area.height() - 120, Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.setFixedSize(self.picture.size())
        self.setWindowTitle(f"{quest['name']} / {quest['objectives'][index]['text']}: 위치를 클릭")
        self.setCursor(Qt.CursorShape.CrossCursor)

    def paintEvent(self, event):
        QPainter(self).drawPixmap(0, 0, self.picture)

    def mousePressEvent(self, event):
        objective = self.quest["objectives"][self.index]
        objective["map"] = self.name
        objective["x"] = round(event.pos().x() / self.width(), 4)
        objective["y"] = round(event.pos().y() / self.height(), 4)
        store.save_quests(self.quests)
        print("saved", objective["x"], objective["y"])
        QApplication.quit()


def calibrate():
    app = QApplication(sys.argv)
    window = Region(store.load_config())
    window.showFullScreen()
    window.activateWindow()
    return app.exec()


def mark(quest_name, number, map_name):
    from . import match

    quests = store.load_quests()
    score, index, _ = match.best([quest_name], [quest["name"] for quest in quests])
    if score < 0.6:
        raise SystemExit(f"no quest like: {quest_name}")
    quest = quests[index]
    if not 1 <= number <= len(quest.get("objectives", [])):
        raise SystemExit(f"{quest['name']} has {len(quest.get('objectives', []))} objectives")
    if store.map_image(map_name) is None:
        raise SystemExit(f"put the map picture at data/maps/{map_name}.png first")
    app = QApplication(sys.argv)
    window = Spot(quests, quest, number - 1, map_name)
    window.show()
    return app.exec()
