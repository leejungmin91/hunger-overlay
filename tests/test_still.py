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
        panel.config = {"interval_ms": 2000}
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

if __name__ == "__main__":
    unittest.main()
