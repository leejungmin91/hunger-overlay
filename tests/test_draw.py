import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PyQt6.QtCore import QPointF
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
