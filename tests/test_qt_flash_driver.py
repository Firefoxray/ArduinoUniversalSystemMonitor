import tempfile
import unittest
from pathlib import Path
from uasm_qt.flash import Settings, StagedFlash, FlashError, validate_settings


class DriverTests(unittest.TestCase):
    def test_hx_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "R4_WIFI35"
            source.mkdir()
            (source / "R4_WIFI35.ino").write_text("// test")
            stage = StagedFlash(tmp, Settings("UNO R4 WiFi", "3.5", 1, driver="HX8357D"))
            try:
                self.assertIn("UASM_TFT_HX8357D 1", (stage.sketch / "display_config.local.h").read_text())
            finally:
                stage.close()

    def test_r3_rejects_hx(self):
        with self.assertRaises(FlashError):
            validate_settings(Settings("UNO R3", "3.5", 1, driver="HX8357D"))
