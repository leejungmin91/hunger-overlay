import math
import subprocess
import sys
import time

from PyQt6.QtCore import QObject, QPointF, QRectF, Qt, QThread, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QDesktopServices, QFont, QFontMetrics, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import QApplication, QInputDialog, QMenu, QMessageBox, QSystemTrayIcon, QWidget

import numpy

from . import capture, mapimage, match, ocr, site, store, sync

MARGIN = 12
ROW = 18
MAP_MIN = 140
COLORS = [QColor(214, 48, 49), QColor(35, 120, 220), QColor(30, 150, 70), QColor(200, 120, 0), QColor(140, 60, 190)]


class Worker(QObject):
    done = pyqtSignal(str, object)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.reader = None

    def read(self, mode, image):
        try:
            if self.reader is None:
                self.reader = ocr.Reader(self.config["language"], int(self.config.get("ocr_threads", 1)))
            began = time.perf_counter()
            rows = self.reader.rows(image)
            capture.meter.add("read", time.perf_counter() - began)
            self.done.emit(mode, match.split(rows))
        except Exception as error:
            self.done.emit(mode, error)


def signature(results):
    return [(r.quest.get("name"), [(step.index, step.progress) for step in r.steps]) for r in results]


class Panel(QWidget):
    tick = pyqtSignal(str, object)
    map_found = pyqtSignal(str)
    status = pyqtSignal(str)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.results = []
        self.last = []
        self.steady = 0
        self.read = None
        self.frame = None
        self.quiet = lambda: False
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
        self.pending = []
        self.thread = QThread(self)
        self.worker = Worker(config)
        self.worker.moveToThread(self.thread)
        self.tick.connect(self.worker.read)
        self.worker.done.connect(self.take)
        self.thread.start()
        self.busy = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.ask)
        self.timer.start(self.base())
        self.ask()

    def place(self):
        self.screen_ = ocr.pick_screen(self.config["monitor"])
        screen = self.screen_.availableGeometry()
        width, height = 340, min(220 + (self.config["map_size"] if self.config.get("panel_map") else 0), screen.height())
        left = screen.x() + int(screen.width() * self.config["panel"][0])
        top = screen.y() + int(screen.height() * self.config["panel"][1])
        self.setGeometry(
            max(screen.x(), min(left, screen.right() - width)),
            max(screen.y(), min(top, screen.bottom() - height)),
            width,
            height,
        )

    def ask(self, mode="show", image=None):
        if self.busy:
            if mode != "show":
                self.pending.append((mode, image))
            return
        if mode == "show" and image is None:
            if self.quiet():
                return
            image = ocr.grab(self.screen_, self.config["region"])
            fresh = self.read is not None and time.monotonic() - self.read[2] < float(self.config.get("ocr_refresh_s", 30))
            if fresh and not capture.changed(image, self.read[0]):
                try:
                    self.use("show", self.read[1])
                except Exception as error:
                    self.show_result(error)
                return
            self.frame = image
        self.busy = True
        self.tick.emit(mode, ocr.grab(self.screen_, self.config["region"]) if image is None else image)

    def take(self, mode, blocks):
        self.busy = False
        if mode == "show":
            self.read = None if isinstance(blocks, Exception) or self.frame is None else (self.frame, blocks, time.monotonic())
            self.frame = None
        try:
            self.use(mode, blocks)
        except Exception as error:
            if mode in ("show", "before"):
                self.show_result(error)
            else:
                tell("오류", str(error))
        if self.pending:
            mode, image = self.pending.pop(0)
            self.ask(mode, image)

    def use(self, mode, blocks):
        if mode == "show":
            self.show_result(blocks if isinstance(blocks, Exception) else match.find_all(blocks, store.load_quests()))
        elif mode == "before":
            found = [] if isinstance(blocks, Exception) else match.find_all(blocks, store.load_quests())
            if found:
                self.show_result(found)
        elif mode == "map":
            self.map_found.emit("" if isinstance(blocks, Exception) else " ".join(line for block in blocks for line in block))
        elif isinstance(blocks, Exception):
            tell("읽기 오류", str(blocks))
        elif mode == "learn":
            quests = store.own_quests()
            added = match.new_quests(blocks, store.load_quests())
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
            if [r.quest.get("name") for r in result] != [r.quest.get("name") for r in self.last]:
                self.status.emit("추적 중: " + ", ".join(r.quest.get("name", "") for r in result))
            self.steady = self.steady + 1 if signature(result) == signature(self.results) else 0
            self.results = result
            self.last = result
        else:
            self.empty += 1
            self.steady = 0
            if self.empty >= 3:
                self.results = []
                self.message = "퀘스트 창을 찾는 중"
        self.pace()
        self.update()

    def reveal(self):
        self.setVisible(bool(self.config.get("panel_show")))

    def base(self):
        return int(self.config["interval_ms"]) if self.config.get("panel_show") else int(self.config.get("quest_ms", 15000))

    def pace(self):
        base = self.base()
        watched = bool(self.config.get("panel_show"))
        if self.steady >= 2:
            wanted = max(base, int(self.config.get("interval_steady_ms", 8000 if watched else 30000)))
        elif self.empty >= 3:
            wanted = max(base, int(self.config.get("interval_idle_ms", 5000 if watched else 30000)))
        else:
            wanted = base
        if self.timer.interval() != wanted:
            self.timer.setInterval(wanted)

    def stop(self):
        self.timer.stop()
        self.thread.quit()
        self.thread.wait()

    def paintEvent(self, event):
        if not self.config.get("panel_show"):
            return
        painter = QPainter(self)
        draw(painter, self.width(), self.height(), self.results, self.message, self.config["map_size"] if self.config.get("panel_map") else 0, self.config.get("zone", ""))


class Job(QThread):
    result = pyqtSignal(object)

    def __init__(self, work):
        super().__init__()
        self.work = work

    def run(self):
        try:
            self.result.emit(self.work())
        except Exception as error:
            self.result.emit(error)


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
            ("퀘스트 글자 창 보이기/숨기기", self.toggle),
            ("큰 지도 열기/닫기", self.toggle_map),
            ("지금 보이는 퀘스트 등록", lambda: panel.ask("learn")),
            ("지금 읽은 글자 보기", lambda: panel.ask("peek")),
            ("읽을 영역과 창 자리 정하기", self.calibrate),
            ("퀘스트 자료 받기 (지도 사이트 + 한글 패치)", self.sync),
            ("지도 화면 저장 (게임 지도를 연 채로)", self.save_map),
            ("지도 위치 찍기", self.mark),
            ("퀘스트 메모 고치기", self.edit),
            ("지도 그림 폴더 열기", lambda: open_file(store.ensure() / "maps")),
            ("끝내기", app.quit),
        ):
            item = QAction(label, menu)
            item.triggered.connect(action)
            menu.addAction(item)
        self.mini = QAction("패널에 작은 지도 보이기", menu)
        self.mini.setCheckable(True)
        self.mini.setChecked(bool(panel.config.get("panel_map")))
        self.mini.triggered.connect(self.set_mini)
        menu.insertAction(menu.actions()[2], self.mini)
        self.over = QAction("게임 지도(M) 위에 표시", menu)
        self.over.setCheckable(True)
        self.over.setChecked(bool(panel.config.get("game_map", True)))
        self.over.triggered.connect(self.set_over)
        menu.insertAction(menu.actions()[2], self.over)
        self.zones = QMenu("보여 줄 지도", menu)
        self.zones.aboutToShow.connect(self.fill_zones)
        menu.insertMenu(menu.actions()[-1], self.zones)
        self.menu = menu
        self.watcher = None
        self.job = None
        self.big = None
        self.held = False
        self.shot = None
        self.capturing = False
        panel.map_found.connect(self.map_titled)
        panel.status.connect(lambda text: self.icon.setToolTip("Hunger overlay\n" + text))
        self.icon.setContextMenu(menu)
        self.icon.activated.connect(self.clicked)
        self.icon.setToolTip("Hunger overlay")
        self.icon.show()

    def clicked(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle()

    def toggle(self):
        if self.big is not None and self.big.isVisible():
            return
        self.panel.config["panel_show"] = not self.panel.config.get("panel_show")
        try:
            store.save_config(self.panel.config)
        except OSError:
            pass
        self.panel.pace()
        self.panel.reveal()
        self.panel.update()

    def blocked(self):
        return (self.big is not None and self.big.isVisible()) or self.window is not None or self.capturing or self.held

    def set_over(self, checked):
        self.panel.config["game_map"] = bool(checked)
        try:
            store.save_config(self.panel.config)
        except OSError:
            pass
        if self.watcher is not None:
            if checked:
                self.watcher.timer.start(int(self.panel.config.get("game_map_ms", 1000)))
            else:
                self.watcher.timer.stop()
                self.watcher.hide()

    def set_mini(self, checked):
        self.panel.config["panel_map"] = bool(checked)
        try:
            store.save_config(self.panel.config)
        except OSError:
            pass
        self.panel.place()
        self.panel.update()

    def toggle_map(self):
        if self.big is not None and self.big.isVisible():
            self.big.hide()
            return
        if self.window is not None or self.capturing or self.held:
            return
        from . import mapview

        self.panel.timer.stop()
        self.panel.hide()
        if self.watcher is not None:
            self.watcher.hide()
        self.big = mapview.MapWindow(self.panel.config, list(self.panel.results or self.panel.last))
        self.big.closed.connect(self.map_closed)
        self.big.setGeometry(self.panel.screen_.geometry())
        self.big.show()
        self.big.raise_()

    def map_closed(self):
        if self.window is None and not self.capturing and not self.held:
            self.panel.reveal()
            self.panel.timer.start(self.panel.base())

    def pause(self):
        self.panel.timer.stop()
        self.panel.hide()
        if self.watcher is not None:
            self.watcher.hide()
        if self.big is not None and self.big.isVisible():
            self.big.hide()
        QApplication.processEvents()

    def resume(self, saved):
        self.window = None
        self.held = False
        self.panel.place()
        self.panel.reveal()
        self.panel.timer.start(self.panel.base())

    def calibrate(self):
        if self.held or self.window is not None or self.capturing:
            return
        self.held = True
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
            quests = store.load_quests()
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

    def zone_names(self):
        return store.site_data().get("zones") or dict(site.ZONES)

    def fill_zones(self):
        self.zones.clear()
        current = self.panel.config.get("zone", "")
        for key, label in [("", "자동 (위치가 가장 많은 지도)")] + list(self.zone_names().items()):
            item = QAction(label, self.zones)
            item.setCheckable(True)
            item.setChecked(key == current)
            item.triggered.connect(lambda checked, key=key: self.pick_zone(key))
            self.zones.addAction(item)

    def pick_zone(self, key):
        self.panel.config["zone"] = key
        store.save_config(self.panel.config)
        self.panel.update()

    def sync(self, quiet=False):
        if self.job is not None:
            return
        self.job = Job(lambda: sync.run(dict(self.panel.config)))
        self.job.result.connect(lambda result: self.synced(result, quiet))
        self.job.finished.connect(self.job_done)
        self.job.start()

    def job_done(self):
        self.job = None

    def synced(self, result, quiet):
        if isinstance(result, Exception):
            tell("퀘스트 자료 받기", f"받지 못했어요: {result}")
        elif not quiet or not result.get("patch"):
            tell("퀘스트 자료 받기", sync.summary(result))
        from . import mapview

        mapview.pictures.clear()
        if self.watcher is not None:
            self.watcher.refresh()
        if self.big is not None:
            self.big.update()
        self.panel.update()

    def save_map(self):
        if self.capturing:
            return
        self.capturing = True
        self.pause()
        QTimer.singleShot(400, self.grab_map)

    def grab_map(self):
        shot = self.panel.screen_.grabWindow(0)
        self.panel.reveal()
        self.panel.timer.start(self.panel.base())
        box = mapimage.parchment(ocr.to_array(shot.toImage()))
        if box is None:
            tell("지도 화면 저장", "지도 전체가 보이지 않아요. 게임에서 지도를 열고 끝까지 축소한 뒤 다시 눌러 주세요.")
            self.capturing = False
            return
        left, top, right, bottom = box
        self.shot = shot.copy(left, top, right - left, bottom - top)
        image = ocr.to_array(self.shot.toImage())
        title = mapimage.title_area((0, 0, image.shape[1], image.shape[0]))
        self.panel.ask("map", numpy.ascontiguousarray(image[title[1] : title[3], title[0] : title[2]]))

    def map_titled(self, text):
        shot, self.shot, self.capturing = self.shot, None, False
        if shot is None:
            return
        zones = self.zone_names()
        names = list(zones.values())
        score, index = match.best(text, names) if text else (0.0, -1)
        if score < 0.5:
            label, ok = QInputDialog.getItem(None, "지도 화면 저장", f"어느 지도인가요? (읽은 제목: {text or '없음'})", names, 0, False)
            if not ok:
                return
            index = names.index(label)
        key = list(zones)[index]
        path = store.ensure() / "maps" / f"{key}.png"
        shot.save(str(path))
        tell("지도 화면 저장", f"{names[index]} 지도를 저장했어요.")
        self.panel.update()

    def marked(self, saved):
        self.window = None
        if (self.big is None or not self.big.isVisible()) and not self.held and not self.capturing:
            self.panel.reveal()
            self.panel.timer.start(self.panel.base())
        if not saved:
            tell("지도 위치 찍기", "저장하지 않았어요.")

    def edit(self):
        store.ensure_own({result.quest["name"] for result in self.panel.results})
        path = store.DATA / "quests.json"
        if not path.exists():
            store.save_quests([])
        open_file(path)


def draw(painter, width, height, results, message, map_size, prefer=""):
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    inner = width - 2 * MARGIN
    if not results:
        font = QFont("Malgun Gothic", 9)
        painter.setFont(font)
        chip = min(inner, QFontMetrics(font).horizontalAdvance(message) + 2 * MARGIN)
        painter.setBrush(QColor(16, 16, 18, 150))
        painter.drawRoundedRect(QRectF(width - chip - 1, 1, chip, 24), 12, 12)
        painter.setPen(QColor(180, 180, 180))
        painter.drawText(QRectF(width - chip - 1, 1, chip, 24), int(Qt.AlignmentFlag.AlignCenter), message)
        return 26
    sources = store.site_data().get("sources", {})
    zone = match.choose_map(results, prefer, sources)
    path = store.map_image(zone) if map_size > 0 else None
    room = height - 2 * MARGIN
    rows = sum(1 + len(group.lines) for group in match.fit(results, 1000))
    kinds = list(dict.fromkeys(kind for result in results for kind, _, _ in match.finds(result, sources, zone))) if path else []
    legend = legend_rows(kinds, inner)
    shown = {index for row in legend for _, index, _ in row if index is not None}
    size = min(map_size, max(MAP_MIN, room - rows * ROW - MARGIN - len(legend) * ROW)) if path else 0
    groups = match.fit(results, (room - (size + MARGIN + len(legend) * ROW if path else 0)) // ROW)
    picture = QPixmap(str(path)).scaled(inner, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation) if path else None
    used = MARGIN + sum(1 + len(group.lines) for group in groups) * ROW + MARGIN
    if picture is not None:
        used += MARGIN + picture.height() + 2 + len(legend) * ROW
    used = min(height, used)
    painter.setBrush(QColor(16, 16, 18, 205))
    painter.drawRoundedRect(QRectF(1, 1, width - 2, used - 2), 8, 8)
    y = MARGIN

    def write(text, left, color, bold=False):
        font = QFont("Malgun Gothic", 10, QFont.Weight.Bold if bold else QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(color)
        space = inner - left
        text = QFontMetrics(font).elidedText(text, Qt.TextElideMode.ElideRight, space)
        painter.drawText(QRectF(MARGIN + left, y, space, ROW), int(Qt.AlignmentFlag.AlignVCenter), text)

    def badge(point, number):
        painter.setFont(QFont("Malgun Gothic", 8, QFont.Weight.Bold))
        painter.setPen(QPen(QColor(255, 255, 255), 2))
        painter.setBrush(COLORS[(number - 1) % len(COLORS)])
        painter.drawEllipse(point, 8, 8)
        painter.drawText(QRectF(point.x() - 8, point.y() - 8, 16, 16), int(Qt.AlignmentFlag.AlignCenter), str(number))

    marks, dots = [], []
    for number, group in enumerate(groups, 1):
        quest = group.result.quest
        here = [spot for spot in match.spots(group.result) if spot["map"] == zone] if path else []
        found = match.finds(group.result, sources, zone) if path else []
        marks += [(number, spot) for spot in here]
        dots += [(number, point) for point in found]
        left = 0
        if here or found:
            badge(QPointF(MARGIN + 8, y + ROW / 2), number)
            left = 22
        write(quest["name"] + (f"  +{group.hidden}" if group.hidden else ""), left, QColor(236, 200, 120), True)
        y += ROW
        for kind, value in group.lines:
            if kind == "note":
                write(value, 20, QColor(170, 200, 170))
            else:
                amount = f"  {value.progress[0]}/{value.progress[1]}" if value.progress else ""
                write(quest["objectives"][value.index]["text"] + amount, 20, QColor(235, 235, 235))
            y += ROW
    if picture is None:
        return used
    top = y + MARGIN
    painter.drawPixmap(MARGIN, top, picture)
    painter.setPen(QPen(QColor(15, 15, 15, 220), 1))
    for number, (kind, x, y) in dots:
        if kinds.index(kind) in shown:
            painter.setBrush(COLORS[(number - 1) % len(COLORS)])
            shape(painter, QPointF(MARGIN + picture.width() * x, top + picture.height() * y), kinds.index(kind), 3.6)
    for number, spot in marks:
        badge(QPointF(MARGIN + picture.width() * spot["x"], top + picture.height() * spot["y"]), number)
    painter.setFont(QFont("Malgun Gothic", 9))
    for row, entries in enumerate(legend):
        y = top + picture.height() + 2 + row * ROW
        for left, index, text in entries:
            if index is not None:
                painter.setPen(QPen(QColor(15, 15, 15, 220), 1))
                painter.setBrush(QColor(235, 235, 235))
                shape(painter, QPointF(MARGIN + left + 5, y + ROW / 2), index, 4.5)
                left += 14
            painter.setPen(QColor(220, 220, 220))
            painter.drawText(QRectF(MARGIN + left, y, inner, ROW), int(Qt.AlignmentFlag.AlignVCenter), text)
    return used


def legend_rows(kinds, inner, most=2, limit=16):
    metrics = QFontMetrics(QFont("Malgun Gothic", 9))
    rows, left = [], inner
    for index, kind in enumerate(kinds[:limit]):
        text = metrics.elidedText(kind, Qt.TextElideMode.ElideRight, inner - 40)
        width = 14 + metrics.horizontalAdvance(text) + 12
        if left + width > inner:
            if len(rows) == most:
                break
            rows.append([])
            left = 0
        rows[-1].append((left, index, text, width))
        left += width
    while rows:
        shown = sum(len(row) for row in rows)
        if shown == len(kinds):
            break
        more = f"+{len(kinds) - shown}"
        end = rows[-1][-1][0] + rows[-1][-1][3] if rows[-1] else 0
        if not rows[-1] or end + metrics.horizontalAdvance(more) <= inner:
            rows[-1].append((end, None, more, 0))
            break
        rows[-1].pop()
    return [[entry[:3] for entry in row] for row in rows]


def shape(painter, point, index, radius):
    x, y, r = point.x(), point.y(), radius
    form = index % 8
    if form == 0:
        painter.drawEllipse(point, r, r)
    elif form == 1:
        painter.drawRect(QRectF(x - r * 0.85, y - r * 0.85, r * 1.7, r * 1.7))
    elif form == 2:
        painter.drawPolygon(QPolygonF([QPointF(x, y - r * 1.1), QPointF(x + r, y + r * 0.8), QPointF(x - r, y + r * 0.8)]))
    elif form == 3:
        painter.drawPolygon(QPolygonF([QPointF(x, y - r * 1.2), QPointF(x + r, y), QPointF(x, y + r * 1.2), QPointF(x - r, y)]))
    elif form == 4:
        painter.drawPolygon(QPolygonF([QPointF(x, y + r * 1.1), QPointF(x + r, y - r * 0.8), QPointF(x - r, y - r * 0.8)]))
    elif form == 5:
        painter.drawPolygon(
            QPolygonF([QPointF(x + a * r, y + b * r) for a, b in ((-0.4, -1), (0.4, -1), (0.4, -0.4), (1, -0.4), (1, 0.4), (0.4, 0.4), (0.4, 1), (-0.4, 1), (-0.4, 0.4), (-1, 0.4), (-1, -0.4), (-0.4, -0.4))])
        )
    elif form == 6:
        painter.drawPolygon(
            QPolygonF([QPointF(x + r * (1.25 if k % 2 == 0 else 0.55) * math.sin(k * math.pi / 5), y - r * (1.25 if k % 2 == 0 else 0.55) * math.cos(k * math.pi / 5)) for k in range(10)])
        )
    else:
        painter.drawPolygon(QPolygonF([QPointF(x + r * math.cos(a), y + r * math.sin(a)) for a in (k * math.pi / 3 for k in range(6))]))
    if index >= 8:
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255))
        painter.drawEllipse(point, r * 0.35, r * 0.35)
        painter.restore()


def run():
    capture.lower_priority()
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    panel = Panel(store.load_config())
    panel.reveal()
    tray = Tray(app, panel)
    from . import gameview, hotkey

    tray.watcher = gameview.Watcher(panel, tray.blocked)
    panel.quiet = lambda: tray.watcher.overlay is not None and tray.watcher.overlay.isVisible()
    app.aboutToQuit.connect(tray.watcher.stop)

    key = hotkey.Hotkey(panel.config.get("map_hotkey", "Ctrl+M"), tray.toggle_map)
    if sys.platform == "win32" and not key.registered:
        tray.icon.showMessage("큰 지도", f"단축키 {panel.config.get('map_hotkey')}를 쓸 수 없어요. 트레이 메뉴로 여세요.")
    app.aboutToQuit.connect(key.close)
    log = QTimer()
    log.timeout.connect(lambda: store.note_load(capture.meter.line()))
    log.start(60000)
    app.aboutToQuit.connect(panel.stop)
    app.aboutToQuit.connect(lambda: tray.job is not None and tray.job.wait())
    if not (store.DATA / store.SITE).exists():
        QTimer.singleShot(1500, lambda: tray.sync(quiet=True))
    code = app.exec()
    tray.icon.hide()
    return code
