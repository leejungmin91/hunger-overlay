import unittest

import numpy

try:
    import cv2
except ImportError:
    cv2 = None


def texture(seed, side=1024):
    random = numpy.random.RandomState(seed)
    image = numpy.full((side, side), 200, numpy.uint8)
    for _ in range(500):
        x, y = random.randint(0, side, 2)
        kind = random.randint(3)
        tone = int(random.randint(20, 140))
        if kind == 0:
            cv2.circle(image, (int(x), int(y)), int(random.randint(4, 30)), tone, int(random.choice([-1, 2])))
        elif kind == 1:
            cv2.rectangle(image, (int(x), int(y)), (int(x + random.randint(6, 50)), int(y + random.randint(6, 50))), tone, int(random.choice([-1, 2])))
        else:
            cv2.line(image, (int(x), int(y)), (int(x + random.randint(-80, 80)), int(y + random.randint(-80, 80))), tone, 2)
    return image


def screen(image, scale, cx, cy, width=1920, height=1080):
    board = numpy.full((height, width, 3), 25, numpy.uint8)
    side = round(image.shape[0] * scale)
    picture = cv2.cvtColor(cv2.resize(image, (side, side), interpolation=cv2.INTER_AREA), cv2.COLOR_GRAY2BGR)
    picture = cv2.convertScaleAbs(picture, alpha=0.8, beta=-10)
    left, top = round(width / 2 - cx * side), round(height / 2 - cy * side)
    x0, y0, x1, y1 = max(0, left), max(0, top), min(width, left + side), min(height, top + side)
    board[y0:y1, x0:x1] = picture[y0 - top : y1 - top, x0 - left : x1 - left]
    cv2.rectangle(board, (40, 40), (400, 1040), (12, 12, 12), -1)
    return board, (left, top, side)


class CaptureTest(unittest.TestCase):
    def test_capture_only_runs_on_windows_and_rejects_empty_areas(self):
        import sys

        from hunger_overlay import capture

        self.assertIsNone(capture.shrunk(0, 0, 0, 100, 960))
        if sys.platform != "win32":
            self.assertIsNone(capture.shrunk(0, 0, 1920, 1080, 960))


@unittest.skipIf(cv2 is None, "OpenCV is not installed")
class MatcherTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from hunger_overlay import gamemap

        cls.zones = {"a": texture(1), "b": texture(2), "c": texture(3)}
        cls.matcher = gamemap.Matcher(cls.zones)

    def test_finds_zone_and_places_points_within_three_pixels(self):
        from hunger_overlay import gamemap

        for zone, scale, cx, cy in (("a", 1.0, 0.5, 0.5), ("b", 1.6, 0.3, 0.6), ("c", 0.85, 0.6, 0.4)):
            board, (left, top, side) = screen(self.zones[zone], scale, cx, cy)
            found = self.matcher.find(board)
            self.assertIsNotNone(found, zone)
            self.assertEqual(found[0], zone)
            for x, y in ((cx, cy), (cx + 0.08, cy - 0.08), (cx - 0.1, cy + 0.05)):
                px, py = gamemap.place(found[1], x, y)
                self.assertLess(abs(px - (left + x * side)), 3, (zone, x, y))
                self.assertLess(abs(py - (top + y * side)), 3, (zone, x, y))

    def test_known_zone_is_tried_first_and_gives_the_same_place(self):
        board, _ = screen(self.zones["b"], 1.2, 0.5, 0.5)
        first = self.matcher.find(board)
        again = self.matcher.find(board, "b")
        self.assertEqual(first[0], again[0])
        self.assertAlmostEqual(first[1][0][2], again[1][0][2], delta=1)
        wrong = self.matcher.find(board, "a")
        self.assertEqual(wrong[0], "b")

    def test_other_screens_are_not_a_map(self):
        blank = numpy.full((1080, 1920, 3), 60, numpy.uint8)
        self.assertIsNone(self.matcher.find(blank))
        other, _ = screen(texture(9), 1.0, 0.5, 0.5)
        self.assertIsNone(self.matcher.find(other))

    def test_small_or_empty_references_are_skipped(self):
        from hunger_overlay import gamemap

        matcher = gamemap.Matcher({"flat": numpy.full((256, 256), 128, numpy.uint8), "none": None})
        self.assertEqual(matcher.refs, {})
        self.assertIsNone(matcher.find(numpy.full((1080, 1920, 3), 60, numpy.uint8)))


try:
    from PyQt6.QtWidgets import QApplication
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None or cv2 is None, "PyQt6 or OpenCV is not installed")
class OverlayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import os

        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def test_overlay_draws_markers_where_the_game_map_is_and_lets_input_through(self):
        import json
        import tempfile
        from pathlib import Path

        from PyQt6.QtCore import Qt

        from hunger_overlay import gameview, store

        zone = {
            "name": "Z",
            "kinds": [{"cat": "boss", "sub": "", "name": "B", "name_en": "B", "ref": ""}, {"cat": "container", "sub": "", "name": "C", "name_en": "C", "ref": ""}],
            "markers": [[0, 0.25, 0.5, 0], [1, 0.75, 0.5, 0]],
        }
        old = store.DATA, store.CONFIG
        with tempfile.TemporaryDirectory() as folder:
            store.DATA, store.CONFIG = Path(folder) / "data", Path(folder) / "config.json"
            try:
                (store.DATA / "wiki").mkdir(parents=True)
                (store.DATA / "wiki" / "sarlat.json").write_text(json.dumps(zone), encoding="utf-8")
                overlay = gameview.Overlay(dict(store.DEFAULTS), [])
                self.assertTrue(overlay.windowFlags() & Qt.WindowType.WindowTransparentForInput)
                self.assertTrue(overlay.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus)
                overlay.resize(800, 600)
                overlay.aim("sarlat", [[400, 0, 200], [0, 400, 100]], [])
                image = overlay.grab().toImage()
                self.assertNotEqual(image.pixelColor(300, 300).alpha(), 0)
                self.assertEqual(image.pixelColor(500, 300).alpha(), 0)
                self.assertEqual(image.pixelColor(50, 50).alpha(), 0)
                self.assertEqual(sorted(overlay.shown), sorted(gameview.GAME_LAYERS))
                self.assertFalse(store.CONFIG.exists())
                overlay.hits = [1, 2]
                overlay.grab()
                self.assertEqual(overlay.hits, [])
                panel = type("P", (), {})()
                panel.config = dict(store.DEFAULTS, game_map=False)
                panel.results, panel.last = [], []
                watcher = gameview.Watcher.__new__(gameview.Watcher)
                gameview.QObject.__init__(watcher)
                watcher.history = []
                watcher.panel, watcher.blocked, watcher.overlay, watcher.misses, watcher.busy = panel, lambda: False, overlay, 0, True
                from PyQt6.QtCore import QTimer

                watcher.timer = QTimer()
                watcher.timer.setInterval(700)
                overlay.show()
                watcher.take(("sarlat", [[400, 0, 200], [0, 400, 100]], 50))
                self.assertFalse(overlay.isVisible())
                panel.config["game_map"] = True
                panel.screen_ = self.app.primaryScreen()
                watcher.take(("sarlat", [[400, 0, 200], [0, 400, 100]], 50))
                self.assertTrue(overlay.isVisible())
                self.assertEqual(watcher.timer.interval(), 80)
                from PyQt6.QtCore import QPointF

                overlay.grab()
                painted = []
                overlay.update = lambda: painted.append(1)
                overlay.aim("sarlat", [[400.0001, 0, 200.3], [0, 400, 100.2]], [])
                self.assertEqual(painted, [])
                overlay.aim("sarlat", [[400, 0, 203], [0, 400, 100]], [])
                self.assertEqual(painted, [1])
                overlay.aim("sarlat", [[400, 0, 200], [0, 400, 100]], [])
                watcher.looker = type("L", (), {"fresh": False})()
                watcher.refresh()
                self.assertEqual(painted, [1, 1, 1])
                self.assertTrue(watcher.looker.fresh)
                del overlay.update
                self.assertIn("보스", overlay.tip_at(QPointF(302, 299)))
                self.assertIsNone(overlay.tip_at(QPointF(450, 450)))
                for _ in range(gameview.MISSES - 1):
                    watcher.take(None)
                self.assertTrue(overlay.isVisible())
                watcher.take(None)
                self.assertFalse(overlay.isVisible())
                self.assertEqual(watcher.timer.interval(), 1000)
                overlay.show()
                watcher.busy, watcher.blocked = True, lambda: True
                watcher.tick()
                self.assertFalse(overlay.isVisible())
            finally:
                store.DATA, store.CONFIG = old


if __name__ == "__main__":
    unittest.main()
