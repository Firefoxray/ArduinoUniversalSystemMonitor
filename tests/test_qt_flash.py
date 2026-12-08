import tempfile
import unittest
from pathlib import Path
from uasm_qt.flash import Board, Settings, FlashError, StagedFlash, validate_board, validate_settings, c_string


class FlashTests(unittest.TestCase):
    def test_single_identity(self):
        board = Board("COM3", "UNO R4 WiFi", "ABC", "1-2", 0x1002)
        other = Board("COM4", "UNO R4 WiFi", "DEF", "1-3", 0x1002)
        self.assertEqual(validate_board(board, [board]), board)
        with self.assertRaises(FlashError):
            validate_board(board, [other])
        with self.assertRaises(FlashError):
            validate_board(board, [board, other])

    def test_require_target(self):
        with self.assertRaises(FlashError):
            validate_settings(Settings("UNO R4 WiFi", "3.5", 1, True, "wifi", "password"))

    def test_escape(self):
        self.assertEqual(c_string('a"b\\c'), '"a\\"b\\\\c"')

    def test_stage_isolated(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "R4_WIFI35"
            source.mkdir()
            (source / "R4_WIFI35.ino").write_text("// test")
            old = source / "wifi_config.local.h"
            old.write_text("old credentials")
            (source / "page_config.local.h").write_text("old pages")
            stage = StagedFlash(tmp, Settings("UNO R4 WiFi", "3.5", 3))
            try:
                self.assertIn("YOUR_WIFI_SSID", (stage.sketch / "wifi_config.local.h").read_text())
                self.assertIn(" 3", (stage.sketch / "display_config.local.h").read_text())
                self.assertEqual(old.read_text(), "old credentials")
                self.assertFalse((stage.sketch / "page_config.local.h").exists())
                self.assertIn("--input-dir", stage.upload_args("COM3"))
                self.assertIn("COM3", stage.upload_args("COM3"))
            finally:
                stage.close()
