import sys
import time

from PyQt6.QtCore import QObject, QPointF, QRectF, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QCursor, QPainter

from . import capture, gamemap, layers, mapview, ocr, store

GAME_LAYERS = ["extraction", "boss", "dungeon_entrance", "door_locked", "quest"]
MISSES = 3
HISTORY = 4
SKIPS = 2


class Overlay(mapview.MapWindow):
    def __init__(self, config, results):
        super().__init__(config, results)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowTransparentForInput)
        saved = config.get("game_layers")
        self.shown = set(saved) if isinstance(saved, list) else set(GAME_LAYERS)
        self.floor = "surface"
        self.affine = None
        self.poll = QTimer(self)
        self.poll.timeout.connect(lambda: self.hover(QPointF(self.mapFromGlobal(QCursor.pos()))))

    def save(self):
        pass

    def aim(self, zone, affine, results):
        same = zone == self.zone and results == self.results and self.affine is not None
        if same and all(abs(a - b) < 0.6 for row, old in zip(affine, self.affine) for a, b in zip(row[2:], old[2:])) and all(abs(a - b) < 0.0005 * max(1.0, abs(b)) for row, old in zip(affine, self.affine) for a, b in zip(row[:2], old[:2])):
            return
        self.zone, self.affine, self.results = zone, affine, results
        self.update()

    def area(self):
        return QRectF(self.rect())

    def frame(self):
        if self.affine is None:
            return QRectF(self.rect())
        left, top = gamemap.place(self.affine, 0, 0)
        right, bottom = gamemap.place(self.affine, 1, 1)
        return QRectF(left, top, right - left, bottom - top)

    def to_screen(self, x, y, frame):
        if self.affine is None:
            return super().to_screen(x, y, frame)
        return QPointF(*gamemap.place(self.affine, x, y))

    def backdrop(self, painter, zone, area, frame):
        return bool(zone) and self.affine is not None

    def border(self, painter, area):
        pass

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.hits = []
        zone = store.wiki_zone(self.zone)
        sources = store.site_data().get("sources", {})
        quests = layers.tracked(self.results, sources, self.zone, zone, self.floor) if zone else []
        self.draw_map(painter, zone, quests)
        self.draw_tip(painter)
        painter.end()

    def hideEvent(self, event):
        self.poll.stop()
        self.cursor = None
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self.poll.start(50)
        if sys.platform == "win32":
            import ctypes

            ctypes.windll.user32.SetWindowDisplayAffinity(int(self.winId()), 0x11)


class Looker(QObject):
    found = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self.matcher = None
        self.fresh = False

    def look(self, image, scale, prefer):
        try:
            if self.matcher is None or self.fresh:
                self.fresh = False
                self.matcher = gamemap.load()
            began = time.perf_counter()
            hit = self.matcher.find(image, prefer or None)
            capture.meter.add("match", time.perf_counter() - began)
            if hit is not None:
                zone, affine, count = hit
                affine = [[value / scale for value in row] for row in affine]
                hit = (zone, affine, count)
            self.found.emit(hit)
        except Exception:
            self.found.emit(None)


class Watcher(QObject):
    ask = pyqtSignal(object, float, str)

    def __init__(self, panel, blocked):
        super().__init__()
        self.panel = panel
        self.blocked = blocked
        self.overlay = None
        self.misses = 0
        self.busy = False
        self.seen = None
        self.skipped = 0
        self.history = []
        self.thread = QThread(self)
        self.looker = Looker()
        self.looker.moveToThread(self.thread)
        self.ask.connect(self.looker.look)
        self.looker.found.connect(self.take)
        self.thread.start()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        if panel.config.get("game_map", True):
            self.timer.start(int(panel.config.get("game_map_ms", 1000)))

    def refresh(self):
        self.looker.fresh = True
        if self.overlay is not None:
            self.overlay.update()

    def tick(self):
        if self.blocked():
            self.hide()
            return
        if self.busy:
            return
        if self.looker.matcher is not None and not self.looker.matcher.refs and not self.looker.fresh:
            return
        began = time.perf_counter()
        found = self.grab()
        if found is None:
            return
        visible = self.overlay is not None and self.overlay.isVisible()
        if not visible:
            self.history = (self.history + [self.quest_region()])[-HISTORY:]
        capture.meter.add("capture", time.perf_counter() - began)
        image, factor = found
        seen = capture.thumb(image)
        still = capture.same(seen, self.seen)
        if visible and self.misses == 0 and still and not self.looker.fresh:
            self.overlay.aim(self.overlay.zone, self.overlay.affine, list(self.panel.results or self.panel.last))
            return
        moving = not visible and self.seen is not None and not still and not self.looker.fresh
        self.seen = seen
        if moving and self.skipped < SKIPS:
            self.skipped += 1
            capture.meter.add("moving", 0.0)
            return
        self.skipped = 0
        self.busy = True
        self.ask.emit(image, factor, self.overlay.zone if self.overlay is not None and self.overlay.isVisible() else "")

    def quest_region(self):
        try:
            return ocr.grab(self.panel.screen_, self.panel.config["region"])
        except Exception:
            return None

    def grab(self):
        screen = self.panel.screen_
        ratio = screen.devicePixelRatio()
        area = screen.geometry()
        fast = capture.shrunk(area.x(), area.y(), round(area.width() * ratio), round(area.height() * ratio), gamemap.WIDTH)
        if fast is not None:
            return fast[0], fast[1] * ratio
        shot = screen.grabWindow(0).toImage()
        if shot.isNull() or shot.width() == 0:
            return None
        ratio = shot.devicePixelRatio()
        scale = min(1.0, gamemap.WIDTH / shot.width())
        if scale < 1:
            shot = shot.scaledToWidth(gamemap.WIDTH, Qt.TransformationMode.FastTransformation)
        return ocr.to_array(shot), scale * ratio

    def take(self, hit):
        self.busy = False
        if self.blocked() or not self.panel.config.get("game_map", True):
            self.hide()
            return
        if hit is None:
            self.misses += 1
            if self.misses >= MISSES:
                self.hide()
            return
        self.misses = 0
        zone, affine, _ = hit
        if self.overlay is None:
            self.overlay = Overlay(self.panel.config, [])
        self.overlay.setGeometry(self.panel.screen_.geometry())
        self.overlay.aim(zone, affine, list(self.panel.results or self.panel.last))
        if not self.overlay.isVisible():
            for frame in self.history[:-1]:
                if frame is not None:
                    self.panel.ask("before", frame)
            self.history = []
            self.overlay.show()
            self.timer.setInterval(int(self.panel.config.get("game_map_fast_ms", 80)))

    def hide(self):
        self.misses = 0
        self.seen = None
        self.skipped = 0
        if self.overlay is not None and self.overlay.isVisible():
            self.overlay.hide()
        if hasattr(self, "timer"):
            self.timer.setInterval(int(self.panel.config.get("game_map_ms", 1000)))

    def stop(self):
        self.timer.stop()
        self.thread.quit()
        self.thread.wait()
