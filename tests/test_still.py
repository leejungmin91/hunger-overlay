import os
import unittest

import numpy

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PyQt6.QtWidgets import QApplication
except ImportError:
    QApplication = None


class ThumbTest(unittest.TestCase):
    def test_same_ignores_noise_and_sees_real_change(self):
        from hunger_overlay import capture

        random = numpy.random.RandomState(4)
        base = random.randint(0, 255, (540, 960, 3)).astype(numpy.uint8)
        noisy = numpy.clip(base.astype(int) + random.randint(-2, 3, base.shape), 0, 255).astype(numpy.uint8)
        moved = numpy.roll(base, 40, axis=1)
        self.assertTrue(capture.same(capture.thumb(base), capture.thumb(noisy)))
        self.assertFalse(capture.same(capture.thumb(base), capture.thumb(moved)))
        self.assertFalse(capture.same(capture.thumb(base), None))
        self.assertFalse(capture.same(capture.thumb(base), capture.thumb(base[:300])))


@unittest.skipIf(QApplication is None, "PyQt6 is not installed")
class StillTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_quest_reading_pauses_under_the_game_map(self):
        from hunger_overlay import app, ocr

        sent = []
        panel = app.Panel.__new__(app.Panel)
        app.QWidget.__init__(panel)
        panel.busy, panel.pending, panel.screen_, panel.config = False, [], None, {"region": [0, 0, 1, 1]}
        panel.read, panel.frame = None, None
        panel.quiet = lambda: True
        panel.tick = type("T", (), {"emit": lambda self, mode, image: sent.append(mode)})()
        old = ocr.grab
        ocr.grab = lambda screen, region: numpy.zeros((10, 10, 3), numpy.uint8)
        try:
            panel.ask()
            self.assertEqual(sent, [])
            panel.ask("learn", numpy.zeros((10, 10, 3), numpy.uint8))
            self.assertEqual(sent, ["learn"])
            panel.busy = False
            panel.quiet = lambda: False
            panel.ask()
            self.assertEqual(sent, ["learn", "show"])
        finally:
            ocr.grab = old

    def test_unchanged_region_reuses_the_last_read_but_small_text_changes_read_again(self):
        from hunger_overlay import app, capture, ocr

        base = numpy.full((120, 400, 3), 30, numpy.uint8)
        base[40:60, 20:300] = 220
        digit = base.copy()
        digit[44:47, 300:304] = 220
        self.assertEqual(int((digit != base).any(axis=2).sum()), 12)
        noisy = numpy.clip(base.astype(int) + 6, 0, 255).astype(numpy.uint8)
        self.assertFalse(capture.changed(base, noisy))
        self.assertTrue(capture.changed(base, digit))
        self.assertTrue(capture.changed(base, base[:100]))
        self.assertTrue(capture.changed(base, None))

        frames = [base, noisy, digit]
        sent, used = [], []
        panel = app.Panel.__new__(app.Panel)
        app.QWidget.__init__(panel)
        panel.busy, panel.pending, panel.screen_, panel.config = False, [], None, {"region": [0, 0, 1, 1]}
        panel.read, panel.frame = None, None
        panel.quiet = lambda: False
        panel.tick = type("T", (), {"emit": lambda self, mode, image: sent.append(image)})()
        panel.use = lambda mode, blocks: used.append(blocks)
        old = ocr.grab
        ocr.grab = lambda screen, region: frames.pop(0)
        try:
            panel.ask()
            self.assertEqual(len(sent), 1)
            panel.take("show", [["Q", "step"]])
            self.assertEqual(used, [[["Q", "step"]]])
            panel.ask()
            self.assertEqual(len(sent), 1)
            self.assertEqual(used, [[["Q", "step"]], [["Q", "step"]]])
            panel.ask()
            self.assertEqual(len(sent), 2)
            panel.take("show", [["Q", "step"]])
            panel.read = (panel.read[0], panel.read[1], panel.read[2] - 31)
            frames.append(panel.read[0].copy())
            panel.ask()
            self.assertEqual(len(sent), 3)
            panel.take("show", [["Q", "step"]])
            failed = []
            panel.show_result = lambda result: failed.append(result)

            def broken(mode, blocks):
                raise ValueError("bad quests.json")

            panel.use = broken
            frames.append(digit.copy())
            panel.ask()
            self.assertIsInstance(failed[0], ValueError)
            panel.take("show", RuntimeError("x"))
            self.assertIsNone(panel.read)
        finally:
            ocr.grab = old

    def test_reading_slows_down_while_the_quest_stays_the_same(self):
        from PyQt6.QtCore import QTimer

        from hunger_overlay import app, match

        panel = app.Panel.__new__(app.Panel)
        app.QWidget.__init__(panel)
        panel.config = {"interval_ms": 2000, "panel_show": True}
        panel.results, panel.last, panel.empty, panel.steady, panel.message = [], [], 0, 0, ""
        panel.timer = QTimer()
        panel.timer.setInterval(2000)
        quest = {"name": "Q", "objectives": [{"text": "a"}, {"text": "b"}]}
        one = [match.Result(quest, 1.0, [match.Step(0, 1.0, (1, 3))])]
        more = [match.Result(quest, 1.0, [match.Step(0, 1.0, (2, 3))])]
        for _ in range(3):
            panel.show_result(list(one))
        self.assertEqual(panel.timer.interval(), 8000)
        panel.show_result(more)
        self.assertEqual(panel.timer.interval(), 2000)
        for _ in range(3):
            panel.show_result([])
        self.assertEqual(panel.timer.interval(), 5000)
        panel.show_result(one)
        self.assertEqual(panel.timer.interval(), 2000)
        panel.config["panel_show"] = False
        panel.pace()
        self.assertEqual(panel.timer.interval(), 15000)
        for _ in range(3):
            panel.show_result(list(one))
        self.assertEqual(panel.timer.interval(), 30000)

    def test_quests_are_read_from_the_frame_before_the_game_map_opened(self):
        from PyQt6.QtCore import QTimer

        from hunger_overlay import app, gameview, match, store

        regions = iter(["r1", "r2", "r3", "r4"])
        asked = []
        panel = type("P", (), {})()
        panel.config, panel.results, panel.last = {}, [], []
        panel.screen_ = self.app.primaryScreen()
        panel.ask = lambda mode, image: asked.append((mode, image))
        shown = type("O", (), {"visible": False, "zone": "", "affine": None})()
        shown.isVisible = lambda: shown.visible
        shown.show = lambda: setattr(shown, "visible", True)
        shown.hide = lambda: setattr(shown, "visible", False)
        shown.setGeometry = lambda rect: None
        shown.aim = lambda zone, affine, results: None
        watcher = gameview.Watcher.__new__(gameview.Watcher)
        gameview.QObject.__init__(watcher)
        watcher.timer = QTimer()
        watcher.panel, watcher.overlay, watcher.misses, watcher.busy, watcher.seen = panel, shown, 0, False, None
        watcher.history = []
        watcher.skipped = 0
        watcher.blocked = lambda: False
        watcher.looker = type("L", (), {"matcher": None, "fresh": False})()
        watcher.ask = type("A", (), {"emit": lambda self, image, factor, zone: None})()
        watcher.quest_region = lambda: next(regions)
        frames = iter([numpy.full((54, 96, 3), v, numpy.uint8) for v in (10, 10, 10, 10)])
        watcher.grab = lambda: (next(frames), 1.0)
        watcher.tick()
        watcher.busy = False
        watcher.take(None)
        watcher.tick()
        watcher.busy = False
        watcher.take(None)
        watcher.tick()
        watcher.busy = False
        watcher.take(("sarlat", [[1, 0, 0], [0, 1, 0]], 50))
        self.assertEqual(asked, [("before", "r1"), ("before", "r2")])
        self.assertTrue(shown.visible)
        watcher.tick()
        watcher.busy = False
        watcher.take(("sarlat", [[1, 0, 0], [0, 1, 0]], 50))
        self.assertEqual(len(asked), 2)

        quest = {"name": "Q", "objectives": [{"text": "Find the well."}]}
        used = []
        reader = app.Panel.__new__(app.Panel)
        app.QWidget.__init__(reader)
        reader.show_result = lambda result: used.append(result)
        old = store.load_quests
        store.load_quests = lambda: [quest]
        try:
            reader.use("before", [["Something else"]])
            self.assertEqual(used, [])
            reader.use("before", [["Q", "Find the well."]])
            self.assertEqual([r.quest["name"] for r in used[0]], ["Q"])
            reader.use("before", RuntimeError("x"))
            self.assertEqual(len(used), 1)
        finally:
            store.load_quests = old

    def test_map_matching_skips_a_still_screen_only_while_showing_a_match(self):
        from hunger_overlay import gameview

        still = numpy.full((540, 960, 3), 50, numpy.uint8)
        asked = []
        aimed = []
        shown = type("O", (), {"visible": False, "zone": "sarlat", "affine": [[1, 0, 0], [0, 1, 0]], "isVisible": lambda self: self.visible, "hide": lambda self: None, "aim": lambda self, zone, affine, results: aimed.append(results)})()
        watcher = gameview.Watcher.__new__(gameview.Watcher)
        gameview.QObject.__init__(watcher)
        from PyQt6.QtCore import QTimer

        watcher.timer = QTimer()
        watcher.panel = type("P", (), {"results": [], "last": ["kept"], "config": {}})()
        watcher.blocked, watcher.busy, watcher.seen, watcher.overlay, watcher.misses = (lambda: False), False, None, shown, 0
        watcher.history = []
        watcher.skipped = 0
        watcher.quest_region = lambda: None
        watcher.looker = type("L", (), {"matcher": None, "fresh": False})()
        watcher.grab = lambda: (still, 1.0)
        watcher.ask = type("A", (), {"emit": lambda self, image, factor, zone: asked.append(1)})()

        def tick():
            watcher.tick()
            watcher.busy = False

        tick()
        tick()
        self.assertEqual(len(asked), 2)
        shown.visible = True
        tick()
        tick()
        self.assertEqual(len(asked), 2)
        self.assertEqual(aimed, [["kept"], ["kept"]])
        watcher.misses = 1
        tick()
        self.assertEqual(len(asked), 3)
        watcher.misses = 0
        watcher.looker.fresh = True
        tick()
        self.assertEqual(len(asked), 4)
        watcher.looker.fresh = False
        watcher.hide()
        self.assertIsNone(watcher.seen)
        tick()
        self.assertEqual(len(asked), 5)

    def test_a_moving_screen_is_matched_only_every_third_look_until_it_stops(self):
        from PyQt6.QtCore import QTimer

        from hunger_overlay import capture, gameview

        values = iter([10, 60, 110, 160, 210, 210, 60])
        asked = []
        watcher = gameview.Watcher.__new__(gameview.Watcher)
        gameview.QObject.__init__(watcher)
        watcher.timer = QTimer()
        watcher.panel = type("P", (), {"results": [], "last": [], "config": {}})()
        watcher.blocked, watcher.busy, watcher.seen, watcher.overlay, watcher.misses = (lambda: False), False, None, None, 0
        watcher.history, watcher.skipped = [], 0
        watcher.quest_region = lambda: None
        watcher.looker = type("L", (), {"matcher": None, "fresh": False})()
        watcher.grab = lambda: (numpy.full((54, 96, 3), next(values), numpy.uint8), 1.0)
        watcher.ask = type("A", (), {"emit": lambda self, image, factor, zone: asked.append(int(image[0, 0, 0]))})()
        capture.meter.line()
        for _ in range(6):
            watcher.tick()
            watcher.busy = False
        self.assertEqual(asked, [10, 160, 210])
        watcher.looker.fresh = True
        watcher.tick()
        self.assertEqual(asked, [10, 160, 210, 60])
        line = capture.meter.line()
        self.assertIn("capture 7x", line)
        self.assertIn("moving 3x", line)
        self.assertEqual(capture.meter.line(), "")

    def test_load_log_keeps_the_newest_lines(self):
        import tempfile
        from pathlib import Path

        from hunger_overlay import store

        old = store.DATA
        with tempfile.TemporaryDirectory() as folder:
            store.DATA = Path(folder) / "data"
            try:
                store.note_load("")
                self.assertFalse((store.DATA / "load.log").exists())
                for number in range(store.LOAD_LINES + 5):
                    store.note_load(f"capture {number}x")
                lines = (store.DATA / "load.log").read_text(encoding="utf-8").splitlines()
                self.assertEqual(len(lines), store.LOAD_LINES + 1)
                self.assertTrue(lines[-1].endswith(f"capture {store.LOAD_LINES + 4}x"))
            finally:
                store.DATA = old

if __name__ == "__main__":
    unittest.main()
