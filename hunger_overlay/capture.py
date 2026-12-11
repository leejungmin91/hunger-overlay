import sys
import threading

import numpy

SRCCOPY = 0x00CC0020
THUMB = 96
STILL = 3.0
HALFTONE = 4


def shrunk(left, top, width, height, wide):
    if sys.platform != "win32" or width <= 0 or height <= 0:
        return None
    import ctypes
    from ctypes import wintypes

    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    for name, args, result in (
        ("GetDC", [wintypes.HWND], wintypes.HDC),
        ("ReleaseDC", [wintypes.HWND, wintypes.HDC], ctypes.c_int),
    ):
        getattr(user32, name).argtypes, getattr(user32, name).restype = args, result
    for name, args, result in (
        ("CreateCompatibleDC", [wintypes.HDC], wintypes.HDC),
        ("CreateCompatibleBitmap", [wintypes.HDC, ctypes.c_int, ctypes.c_int], wintypes.HBITMAP),
        ("SelectObject", [wintypes.HDC, wintypes.HGDIOBJ], wintypes.HGDIOBJ),
        ("SetStretchBltMode", [wintypes.HDC, ctypes.c_int], ctypes.c_int),
        ("StretchBlt", [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.DWORD], wintypes.BOOL),
        ("GetDIBits", [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT], ctypes.c_int),
        ("DeleteObject", [wintypes.HGDIOBJ], wintypes.BOOL),
        ("DeleteDC", [wintypes.HDC], wintypes.BOOL),
    ):
        getattr(gdi32, name).argtypes, getattr(gdi32, name).restype = args, result
    out_w = min(width, wide)
    out_h = max(1, round(height * out_w / width))
    screen = user32.GetDC(None)
    if not screen:
        return None
    memory = gdi32.CreateCompatibleDC(screen)
    bitmap = gdi32.CreateCompatibleBitmap(screen, out_w, out_h)
    old = gdi32.SelectObject(memory, bitmap)
    chosen = True
    try:
        gdi32.SetStretchBltMode(memory, HALFTONE)
        if not gdi32.StretchBlt(memory, 0, 0, out_w, out_h, screen, left, top, width, height, SRCCOPY):
            return None
        gdi32.SelectObject(memory, old)
        chosen = False
        header = (ctypes.c_uint32 * 16)(40, out_w, (-out_h) & 0xFFFFFFFF, 1 | (32 << 16), 0, 0, 0, 0, 0, 0)
        pixels = numpy.empty((out_h, out_w, 4), numpy.uint8)
        if gdi32.GetDIBits(memory, bitmap, 0, out_h, pixels.ctypes.data, ctypes.byref(header), 0) != out_h:
            return None
        return numpy.ascontiguousarray(pixels[:, :, :3]), out_w / width
    finally:
        if chosen:
            gdi32.SelectObject(memory, old)
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(memory)
        user32.ReleaseDC(None, screen)


class Meter:
    def __init__(self):
        self.lock = threading.Lock()
        self.kept = {}

    def add(self, name, seconds):
        with self.lock:
            count, total, most = self.kept.get(name, (0, 0.0, 0.0))
            self.kept[name] = (count + 1, total + seconds, max(most, seconds))

    def line(self):
        with self.lock:
            kept, self.kept = self.kept, {}
        return "  ".join(f"{name} {count}x avg {total / count * 1000:.0f}ms max {most * 1000:.0f}ms" for name, (count, total, most) in sorted(kept.items()))


meter = Meter()


def thumb(image):
    step = max(1, image.shape[1] // THUMB)
    small = image[::step, ::step]
    return (small.mean(axis=2) if small.ndim == 3 else small).astype(numpy.int16)


def same(a, b, limit=STILL):
    return a is not None and b is not None and a.shape == b.shape and float(numpy.abs(a - b).mean()) < limit


def changed(a, b, step=48, pixels=8):
    if a is None or b is None or a.shape != b.shape:
        return True
    moved = numpy.abs(a.astype(numpy.int16) - b.astype(numpy.int16))
    moved = (moved.max(axis=2) if moved.ndim == 3 else moved) > step
    return int(moved.sum()) > pixels


def lower_priority():
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
