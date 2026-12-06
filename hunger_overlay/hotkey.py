import sys

MODS = {"ctrl": 0x2, "control": 0x2, "alt": 0x1, "shift": 0x4, "win": 0x8}
NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
ID = 0xB17E


def parse(text):
    parts = [part.strip().lower() for part in str(text).split("+") if part.strip()]
    if not parts:
        return None
    mods = 0
    for part in parts[:-1]:
        if part not in MODS:
            return None
        mods |= MODS[part]
    key = parts[-1]
    if len(key) == 1 and (key.isalpha() or key.isdigit()) and key.isascii():
        vk = ord(key.upper())
    elif key.startswith("f") and key[1:].isdigit() and 1 <= int(key[1:]) <= 12:
        vk = 0x70 + int(key[1:]) - 1
    else:
        return None
    if not mods and vk < 0x70:
        return None
    return mods, vk


class Hotkey:
    def __init__(self, text, action):
        self.action = action
        self.filter = None
        self.registered = False
        self.last = None
        self.text = text
        found = parse(text)
        if found is None or sys.platform != "win32":
            return
        import ctypes
        from ctypes import wintypes

        from PyQt6.QtCore import QAbstractNativeEventFilter, QCoreApplication

        user32 = ctypes.windll.user32
        user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
        user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
        self.user32 = user32
        owner = self

        class Filter(QAbstractNativeEventFilter):
            def nativeEventFilter(self, kind, message):
                if kind in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
                    msg = wintypes.MSG.from_address(int(message))
                    if msg.message == WM_HOTKEY and msg.wParam == ID:
                        stamp = (msg.time, msg.lParam)
                        if stamp != owner.last:
                            owner.last = stamp
                            owner.action()
                        return True, 0
                return False, 0

        self.filter = Filter()
        QCoreApplication.instance().installNativeEventFilter(self.filter)
        mods, vk = found
        self.registered = bool(user32.RegisterHotKey(None, ID, mods | NOREPEAT, vk))

    def close(self):
        if self.registered:
            self.user32.UnregisterHotKey(None, ID)
            self.registered = False
        if self.filter is not None:
            from PyQt6.QtCore import QCoreApplication

            QCoreApplication.instance().removeNativeEventFilter(self.filter)
            self.filter = None
