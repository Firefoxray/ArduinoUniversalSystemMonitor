import tempfile
import unittest
from pathlib import Path
from uasm_qt.flash import Settings, StagedFlash

class DisplayOptionsTests(unittest.TestCase):
    def test_custom_display_options(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "R4_WIFI35"
            source.mkdir()
            (source / "R4_WIFI35.ino").write_text("// test")
            stage = StagedFlash(tmp, Settings("UNO R4 WiFi", "3.5", 3, driver="HX8357D", inversion=0, touch=False))
            try:
                header = (stage.sketch / "display_config.local.h").read_text()
                self.assertIn("UASM_TFT_HX8357D 1", header)
                self.assertIn("UASM_TFT_INVERT 0", header)
                self.assertIn("UASM_TOUCH_ENABLED 0", header)
            finally:
                stage.close()
