import unittest

from hunger_overlay import hotkey


class HotkeyTest(unittest.TestCase):
    def test_parse_names_into_modifiers_and_virtual_keys(self):
        self.assertEqual(hotkey.parse("Ctrl+M"), (0x2, ord("M")))
        self.assertEqual(hotkey.parse(" ctrl + shift + 5 "), (0x6, ord("5")))
        self.assertEqual(hotkey.parse("Alt+F4"), (0x1, 0x73))
        self.assertEqual(hotkey.parse("F9"), (0, 0x78))
        for bad in ("", "M", "Ctrl+", "Hyper+M", "Ctrl+F13", "Ctrl+Space", "Ctrl+ㅁ", None, "Ctrl+MM"):
            self.assertIsNone(hotkey.parse(bad), bad)

    def test_nothing_is_registered_off_windows_or_with_a_bad_name(self):
        key = hotkey.Hotkey("not a key", lambda: None)
        self.assertFalse(key.registered)
        key.close()


if __name__ == "__main__":
    unittest.main()
