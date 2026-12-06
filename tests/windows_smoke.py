import ctypes
import json
import sys
import time
from ctypes import wintypes
from pathlib import Path

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter
from PyQt6.QtWidgets import QApplication, QWidget

from hunger_overlay import app as overlay
from hunger_overlay import match, ocr, store
from test_tracker import TRACKER, quest

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "smoke")
REGION = [0.45, 0.05, 0.54, 0.8]


class Game(QWidget):
    def __init__(self, screen):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setGeometry(screen.geometry())

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(58, 48, 40))
        right = self.width() * (REGION[0] + REGION[2]) - 10
        y = self.height() * REGION[1] + 6
        for name, steps in TRACKER:
            font = QFont("Georgia", 13)
            font.setItalic(True)
            painter.setFont(font)
            painter.setPen(QColor(235, 228, 210))
            painter.drawText(QRectF(0, y, right, 24), int(Qt.AlignmentFlag.AlignRight), name)
            y += 25
            painter.setFont(QFont("Georgia", 11))
            for step in steps:
                painter.drawText(QRectF(0, y, right, 22), int(Qt.AlignmentFlag.AlignRight), step)
                y += 22
            y += 14


def wait(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.05)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report = {}
    app = QApplication(sys.argv)
    screen = ocr.pick_screen(1)
    report["screen"] = [screen.geometry().width(), screen.geometry().height(), screen.devicePixelRatio()]
    game = Game(screen)
    game.show()
    wait(app, 2)
    game.grab().save(str(OUT / "tracker.png"))
    image = ocr.grab(screen, REGION)
    from PyQt6.QtGui import QImage

    QImage(image.tobytes(), image.shape[1], image.shape[0], image.shape[1] * 3, QImage.Format.Format_BGR888).save(
        str(OUT / "grab.png")
    )
    reader = ocr.Reader("korean")
    reader.rows(image)
    began, cpu = time.perf_counter(), time.process_time()
    blocks = match.split(reader.rows(image))
    report["ocr_ms"] = {"wall": round((time.perf_counter() - began) * 1000), "cpu": round((time.process_time() - cpu) * 1000)}
    found = match.find_all(blocks, [quest(*entry) for entry in TRACKER])
    report["read"] = match.describe(blocks, found)
    report["quests"] = [[r.quest["name"], len(r.steps)] for r in found]
    config = {**store.DEFAULTS, "region": [0.0, 0.0, 0.05, 0.05], "panel": [0.3, 0.3], "interval_ms": 60000}
    panel = overlay.Panel(config)
    panel.show()
    wait(app, 2)
    hwnd = int(panel.winId())
    user32 = ctypes.windll.user32
    user32.GetWindowLongW.restype = ctypes.c_long
    style = user32.GetWindowLongW(wintypes.HWND(hwnd), -20)
    centre = panel.geometry().center()
    ratio = screen.devicePixelRatio()
    point = wintypes.POINT(int(centre.x() * ratio), int(centre.y() * ratio))
    user32.WindowFromPoint.restype = wintypes.HWND
    user32.WindowFromPoint.argtypes = [wintypes.POINT]
    under = user32.WindowFromPoint(point)
    user32.GetAncestor.restype = wintypes.HWND
    root = user32.GetAncestor(under, 2) if under else None
    report["panel"] = {
        "topmost": bool(style & 0x8),
        "transparent": bool(style & 0x20),
        "layered": bool(style & 0x80000),
        "click_goes_to_panel": int(root or 0) == hwnd,
        "click_goes_to_game": int(root or 0) == int(game.winId()),
    }
    panel.grab().save(str(OUT / "panel.png"))
    panel.stop()
    from hunger_overlay import mapview

    game.activateWindow()
    wait(app, 1)
    user32.GetForegroundWindow.restype = wintypes.HWND
    before = int(user32.GetForegroundWindow() or 0)
    big = mapview.MapWindow(dict(config), [])
    big.setGeometry(screen.geometry())
    big.show()
    big.raise_()
    wait(app, 1)
    after_show = int(user32.GetForegroundWindow() or 0)
    middle = big.area().center()
    user32.SetCursorPos(int(middle.x() * ratio), int(middle.y() * ratio))
    user32.mouse_event(0x2, 0, 0, 0, 0)
    user32.mouse_event(0x4, 0, 0, 0, 0)
    wait(app, 1)
    after_click = int(user32.GetForegroundWindow() or 0)
    map_hwnd = int(big.winId())
    report["map_focus"] = {
        "noactivate": bool(user32.GetWindowLongW(wintypes.HWND(map_hwnd), -20) & 0x08000000),
        "game_was_foreground": before == int(game.winId()),
        "game_after_show": after_show == int(game.winId()),
        "game_after_click": after_click == int(game.winId()),
        "map_ever_foreground": map_hwnd in (after_show, after_click),
    }
    big.hide()
    from hunger_overlay import gameview

    over = gameview.Overlay(dict(config), [])
    over.setGeometry(screen.geometry())
    over.aim("sarlat", [[400, 0, 200], [0, 400, 100]], [])
    over.show()
    wait(app, 1)
    affinity = wintypes.DWORD(0)
    user32.GetWindowDisplayAffinity(wintypes.HWND(int(over.winId())), ctypes.byref(affinity))
    over_style = user32.GetWindowLongW(wintypes.HWND(int(over.winId())), -20)
    report["game_overlay"] = {
        "hidden_from_capture": affinity.value == 0x11,
        "transparent": bool(over_style & 0x20),
        "noactivate": bool(over_style & 0x08000000),
        "game_still_foreground": int(user32.GetForegroundWindow() or 0) == int(game.winId()),
    }
    over.hide()
    import numpy

    from hunger_overlay import capture

    ratio = screen.devicePixelRatio()
    area = screen.geometry()
    box = (area.x(), area.y(), round(area.width() * ratio), round(area.height() * ratio))
    began = time.perf_counter()
    for _ in range(10):
        fast = capture.shrunk(*box, 960)
    fast_ms = (time.perf_counter() - began) * 100
    began = time.perf_counter()
    for _ in range(10):
        slow = screen.grabWindow(0).toImage().scaledToWidth(960)
    slow_ms = (time.perf_counter() - began) * 100
    same = None
    if fast is not None:
        qt = ocr.to_array(slow.convertToFormat(QImage.Format.Format_RGB888))
        rows = min(qt.shape[0], fast[0].shape[0])
        same = float(numpy.abs(qt[:rows].astype(int) - fast[0][:rows].astype(int)).mean())
    report["capture"] = {
        "fast_ms": round(fast_ms, 1),
        "qt_ms": round(slow_ms, 1),
        "shape": list(fast[0].shape) if fast is not None else None,
        "mean_difference": same,
    }
    from hunger_overlay import hotkey

    pressed = []
    key = hotkey.Hotkey("Ctrl+Alt+F11", lambda: pressed.append(1))
    user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    ctypes.windll.kernel32.GetCurrentThreadId.restype = wintypes.DWORD
    user32.PostThreadMessageW(ctypes.windll.kernel32.GetCurrentThreadId(), hotkey.WM_HOTKEY, hotkey.ID, 0)
    wait(app, 1)
    second = hotkey.Hotkey("Ctrl+Alt+F11", lambda: None)
    report["hotkey"] = {"registered": key.registered, "fired": len(pressed), "taken_twice": second.registered}
    second.close()
    key.close()
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))
    want = [[name, len(steps)] for name, steps in TRACKER]
    ok = report["quests"] == want and report["panel"]["transparent"] and report["panel"]["topmost"]
    ok = ok and report["panel"]["click_goes_to_game"] and not report["panel"]["click_goes_to_panel"]
    ok = ok and report["hotkey"]["registered"] and report["hotkey"]["fired"] >= 1 and not report["hotkey"]["taken_twice"]
    focus = report["map_focus"]
    ok = ok and focus["noactivate"] and focus["game_was_foreground"] and focus["game_after_show"] and focus["game_after_click"]
    ok = ok and all(report["game_overlay"].values())
    ok = ok and report["capture"]["shape"] is not None and report["capture"]["shape"][1] == 960 and report["capture"]["mean_difference"] < 25
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
