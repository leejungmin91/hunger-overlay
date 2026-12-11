import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PyQt6.QtCore import QPointF, Qt
    from PyQt6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter
    from PyQt6.QtWidgets import QApplication
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PyQt6 is not installed")
class LegendTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_legend_fits_two_rows_and_counts_what_it_leaves_out(self):
        from hunger_overlay import app

        metrics = QFontMetrics(QFont("Malgun Gothic", 9))
        few = app.legend_rows(["참나무 통", "밀가루 포대", "철 광맥"], 316)
        self.assertEqual([index for row in few for _, index, _ in row], [0, 1, 2])
        long = ["Oak barrel, Flour sack, Military crate, Chicken coop, Tinker case, Bullion box"]
        self.assertEqual([index for row in app.legend_rows(long, 316) for _, index, _ in row], [0])
        many = [f"Very long container name for legend overflow {n:02d}" for n in range(20)]
        rows = app.legend_rows(many, 316)
        entries = [entry for row in rows for entry in row]
        self.assertLessEqual(len(rows), 2)
        shown = [index for _, index, _ in entries if index is not None]
        self.assertEqual(shown, list(range(len(shown))))
        self.assertEqual(entries[-1][1:], (None, f"+{20 - len(shown)}"))
        for left, index, text in entries:
            self.assertLessEqual(left + (14 if index is not None else 0) + metrics.horizontalAdvance(text), 316)
        short = app.legend_rows([str(n) for n in range(20)], 2000)
        kept = [index for row in short for _, index, _ in row if index is not None]
        self.assertEqual(kept, list(range(16)))
        self.assertEqual(short[-1][-1][1:], (None, "+4"))
        self.assertEqual(app.legend_rows([], 316), [])

    def test_panel_background_only_covers_what_it_shows(self):
        from hunger_overlay import app, match

        clear = QColor(0, 0, 0, 0)

        def paint(results, map_size):
            image = QImage(340, 480, QImage.Format.Format_ARGB32)
            image.fill(clear)
            painter = QPainter(image)
            used = app.draw(painter, 340, 480, results, "퀘스트 창을 찾는 중", map_size)
            painter.end()
            return image, used

        image, used = paint([], 260)
        self.assertEqual(used, 26)
        self.assertEqual(image.pixelColor(5, 60), clear)
        self.assertNotEqual(image.pixelColor(330, 12), clear)
        quest = {"name": "Q", "objectives": [{"text": "one"}, {"text": "two", "note": "n"}]}
        result = match.Result(quest, 1.0, [match.Step(0, 1.0, None), match.Step(1, 1.0, (1, 3))])
        image, used = paint([result], 0)
        self.assertEqual(used, app.MARGIN * 2 + 4 * app.ROW)
        self.assertNotEqual(image.pixelColor(170, used - 6), clear)
        self.assertEqual(image.pixelColor(170, used + 4), clear)
        self.assertEqual(image.pixelColor(170, 470), clear)

    def test_all_shapes_draw(self):
        from hunger_overlay import app

        image = QImage(60, 60, QImage.Format.Format_RGB888)
        image.fill(QColor(0, 0, 0))
        painter = QPainter(image)
        painter.setBrush(QColor(255, 0, 0))
        for index in range(10):
            app.shape(painter, QPointF(30, 30), index, 4)
        painter.end()
        self.assertNotEqual(image.pixelColor(30, 30), QColor(0, 0, 0))


if __name__ == "__main__":
    unittest.main()


@unittest.skipIf(QApplication is None, "PyQt6 is not installed")
class MapWindowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_map_window_draws_tiles_and_follows_clicks_zoom_and_keys(self):
        import json
        import tempfile
        from pathlib import Path

        from PyQt6.QtCore import QEvent, QPointF
        from PyQt6.QtGui import QKeyEvent

        from hunger_overlay import mapview, match, store, wiki
        from tests.test_layers import SOURCES, ZONE, DOUGH, FRONT

        old = store.DATA, store.CONFIG
        with tempfile.TemporaryDirectory() as folder:
            store.DATA, store.CONFIG = Path(folder) / "data", Path(folder) / "config.json"
            try:
                mapview.pictures.clear()
                store.save_site({"quests": [], "sources": SOURCES})
                store.save_wiki("sarlat", dict(ZONE, name="사를라 농장"))
                tile = QImage(256, 256, QImage.Format.Format_RGB888)
                tile.fill(QColor(200, 30, 30))
                for x, y in wiki.tiles():
                    (store.wiki_dir() / "sarlat").mkdir(parents=True, exist_ok=True)
                    self.assertTrue(tile.save(str(store.wiki_tile("sarlat", x, y)), "WEBP"))
                results = [match.Result(q, 1.0, [match.Step(0, 1.0, None)]) for q in (DOUGH, FRONT)]
                window = mapview.MapWindow(dict(store.DEFAULTS), results)
                window.resize(1920, 1080)
                self.assertEqual(window.zone, "sarlat")
                shot = window.grab().toImage()
                area = window.area()
                self.assertGreater(shot.pixelColor(int(area.x() + 30), int(area.y() + 300)).red(), 150)
                self.assertIn(("layer", "container"), [action for _, action in window.hits])
                self.assertIn(("zone", "jacques"), [action for _, action in window.hits])
                window.act(("layer", "container"))
                self.assertIn("container", json.loads(store.CONFIG.read_text(encoding="utf-8"))["map_layers"])
                window.grab()
                sack = window.to_screen(0.5, 0.5, window.frame())
                tip = window.tip_at(sack)
                self.assertIn("밀가루 포대", tip)
                self.assertIn("51%", tip)
                window.hover(sack)
                from PyQt6.QtGui import QMouseEvent

                def mouse(kind, point, buttons):
                    return QMouseEvent(kind, point, point, Qt.MouseButton.LeftButton, buttons, Qt.KeyboardModifier.NoModifier)

                start = QPointF(area.center().x() + 300, area.center().y() + 200)
                window.mousePressEvent(mouse(QEvent.Type.MouseButtonPress, start, Qt.MouseButton.LeftButton))
                window.mouseMoveEvent(mouse(QEvent.Type.MouseMove, start + QPointF(40, 0), Qt.MouseButton.LeftButton))
                self.assertIsNone(window.cursor)
                window.mouseReleaseEvent(mouse(QEvent.Type.MouseButtonRelease, start + QPointF(40, 0), Qt.MouseButton.NoButton))
                self.assertEqual(window.cursor, start + QPointF(40, 0))
                window.tips.append((QPointF(area.x() - 30, area.y() + 40), 40, "hidden"))
                self.assertIsNone(window.tip_at(QPointF(area.x() - 30, area.y() + 40)))
                window.tips.append((QPointF(area.x() - 5, area.y() + 200), 14, "edge"))
                self.assertIsNone(window.tip_at(QPointF(area.x() + 2, area.y() + 200)))
                self.assertNotEqual(window.grab().toImage(), shot)
                window.zoom_at(area.center(), 100)
                self.assertEqual(window.zoom, mapview.MAX_ZOOM)
                window.zoom_at(area.center(), 0.001)
                self.assertEqual((window.zoom, window.center), (1.0, [0.5, 0.5]))
                window.grab()
                window.act(("zone", "jacques"))
                self.assertEqual(window.zone, "jacques")
                window.grab()
                self.assertIsNone(window.tip_at(sack))
                empty = window.grab().toImage()
                self.assertLess(empty.pixelColor(int(area.x() + 30), int(area.y() + 300)).red(), 100)
                seen = []
                window.closed.connect(lambda: seen.append(1))
                window.show()
                window.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier))
                self.assertFalse(window.isVisible())
                self.assertEqual(seen, [1])
            finally:
                store.DATA, store.CONFIG = old
                mapview.pictures.clear()


@unittest.skipIf(QApplication is None, "PyQt6 is not installed")
class MapStateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_small_screen_pan_limits_tile_refresh_and_empty_layers(self):
        import tempfile
        from pathlib import Path

        from hunger_overlay import mapview, store, wiki
        from tests.test_layers import ZONE

        old = store.DATA, store.CONFIG
        with tempfile.TemporaryDirectory() as folder:
            store.DATA, store.CONFIG = Path(folder) / "data", Path(folder) / "config.json"
            try:
                mapview.pictures.clear()
                store.save_wiki("sarlat", ZONE)
                window = mapview.MapWindow(dict(store.DEFAULTS, map_layers=[]), [])
                self.assertEqual(window.shown, set())
                window.resize(1280, 720)
                self.assertIsNone(mapview.picture("sarlat"))
                window.grab()
                rows = [rect for rect, action in window.hits if action[0] == "layer"]
                self.assertEqual(len(rows), 11)
                self.assertLessEqual(rows[-1].bottom(), 720 - 60)
                area = window.area()
                window.zoom = 2.0
                window.center = [0.5, -5.0]
                window.clamp()
                frame = window.frame()
                self.assertLessEqual(frame.top(), area.top() + 0.5)
                self.assertGreaterEqual(frame.bottom(), area.bottom() - 0.5)
                window.center = [9.0, 0.5]
                window.clamp()
                frame = window.frame()
                self.assertGreaterEqual(frame.right(), area.right() - 0.5)
                from PyQt6.QtCore import QEvent, QPointF
                from PyQt6.QtGui import QMouseEvent

                def mouse(kind, x, y, held=True):
                    buttons = Qt.MouseButton.LeftButton if held else Qt.MouseButton.NoButton
                    return QMouseEvent(kind, QPointF(x, y), QPointF(x, y), Qt.MouseButton.LeftButton, buttons, Qt.KeyboardModifier.NoModifier)

                window.center = [0.5, 0.5]
                window.clamp()
                start = list(window.center)
                inside = area.center()
                window.mousePressEvent(mouse(QEvent.Type.MouseButtonPress, inside.x(), inside.y()))
                window.mouseMoveEvent(mouse(QEvent.Type.MouseMove, 5, inside.y()))
                outside = list(window.center)
                self.assertNotEqual(outside, start)
                window.mouseMoveEvent(mouse(QEvent.Type.MouseMove, inside.x(), inside.y() - 80))
                self.assertNotEqual(window.center, outside)
                window.mouseReleaseEvent(mouse(QEvent.Type.MouseButtonRelease, inside.x(), inside.y() - 80, False))
                tile = QImage(256, 256, QImage.Format.Format_RGB888)
                tile.fill(QColor(10, 200, 10))
                (store.wiki_dir() / "sarlat").mkdir(parents=True, exist_ok=True)
                for x, y in wiki.tiles():
                    tile.save(str(store.wiki_tile("sarlat", x, y)), "WEBP")
                self.assertIsNotNone(mapview.picture("sarlat"))
            finally:
                store.DATA, store.CONFIG = old
                mapview.pictures.clear()


class FakePanel:
    def __init__(self):
        from PyQt6.QtCore import QTimer
        from PyQt6.QtGui import QGuiApplication

        from hunger_overlay import store

        self.config = dict(store.DEFAULTS)
        self.results = []
        self.last = []
        self.timer = QTimer()
        self.timer.start(60000)
        self.screen_ = QGuiApplication.primaryScreen()
        self.visible = True

    def base(self):
        return 15000

    def pace(self):
        pass

    def reveal(self):
        self.visible = bool(self.config.get("panel_show"))

    def show(self):
        self.visible = True

    def hide(self):
        self.visible = False

    def isVisible(self):
        return self.visible

    def setVisible(self, value):
        self.visible = value

    def place(self):
        pass

    def update(self):
        pass


@unittest.skipIf(QApplication is None, "PyQt6 is not installed")
class TrayMapTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_panel_hidden_by_default_and_tray_shows_it(self):
        import tempfile
        from pathlib import Path

        from hunger_overlay import app as overlay
        from hunger_overlay import store

        self.assertFalse(store.DEFAULTS["panel_show"])
        panel = FakePanel()
        painted = []
        panel.update = lambda: painted.append(panel.config["panel_show"])
        tray = overlay.Tray.__new__(overlay.Tray)
        tray.panel, tray.big = panel, None
        old = store.CONFIG
        with tempfile.TemporaryDirectory() as folder:
            store.CONFIG = Path(folder) / "config.json"
            try:
                panel.reveal()
                self.assertFalse(panel.visible)
                tray.toggle()
                self.assertEqual(painted, [True])
                self.assertTrue(panel.visible)
                tray.toggle()
                self.assertEqual(painted, [True, False])
                self.assertFalse(panel.visible)
            finally:
                store.CONFIG = old
        shown = overlay.Panel.__new__(overlay.Panel)
        shown.config = {"panel_show": False}
        self.assertIsNone(overlay.Panel.paintEvent(shown, None))
        real = overlay.Panel.__new__(overlay.Panel)
        overlay.QWidget.__init__(real)
        real.config = {"panel_show": False}
        real.show()
        real.reveal()
        self.assertFalse(real.isVisible())
        real.config["panel_show"] = True
        real.reveal()
        self.assertTrue(real.isVisible())
        real.hide()

    def test_map_panel_calibrate_and_capture_do_not_overlap(self):
        from hunger_overlay import app as overlay

        panel = FakePanel()
        panel.config["panel_show"] = True
        tray = overlay.Tray.__new__(overlay.Tray)
        tray.app, tray.panel, tray.window, tray.big, tray.held, tray.capturing, tray.shot, tray.job = self.app, panel, None, None, False, False, None, None
        hidden = []
        tray.watcher = type("W", (), {"hide": lambda self: hidden.append(1)})()
        from hunger_overlay import match

        kept = match.Result({"name": "Q", "objectives": [{"text": "one"}]}, 1.0, [match.Step(0, 1.0, None)])
        panel.last = [kept]
        tray.toggle_map()
        self.assertEqual(tray.big.results, [kept])
        self.assertEqual(hidden, [1])
        self.assertTrue(tray.big.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus)
        self.assertTrue(tray.big.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating))
        self.assertEqual(tray.big.focusPolicy(), Qt.FocusPolicy.NoFocus)
        self.assertTrue(tray.big.isVisible())
        self.assertFalse(panel.visible)
        self.assertFalse(panel.timer.isActive())
        tray.toggle()
        self.assertFalse(panel.visible)
        tray.toggle_map()
        self.assertFalse(tray.big.isVisible())
        self.assertTrue(panel.visible and panel.timer.isActive())
        tray.toggle_map()
        tray.open_region = lambda: None
        tray.calibrate()
        self.assertTrue(tray.held)
        self.assertFalse(tray.big.isVisible())
        self.assertFalse(panel.visible or panel.timer.isActive())
        tray.toggle_map()
        self.assertFalse(tray.big.isVisible())
        tray.calibrate()
        tray.resume(True)
        self.assertFalse(tray.held)
        self.assertTrue(panel.visible and panel.timer.isActive())
        tray.toggle_map()
        tray.window = object()
        tray.toggle_map()
        self.assertFalse(panel.visible or panel.timer.isActive())
        tray.marked(True)
        self.assertTrue(panel.visible and panel.timer.isActive())
        tray.toggle_map()
        tray.grab_map = lambda: None
        tray.save_map()
        self.assertTrue(tray.capturing)
        self.assertFalse(tray.big.isVisible())
        self.assertFalse(panel.visible or panel.timer.isActive())
        tray.toggle_map()
        self.assertFalse(tray.big.isVisible())
