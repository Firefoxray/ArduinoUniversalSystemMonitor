import tempfile
import unittest
from pathlib import Path
from uasm_qt.launcher import install_linux, desktop_quote

class LauncherTests(unittest.TestCase):
    def test_linux_menu(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo space"
            (root / "uasm_qt").mkdir(parents=True)
            (root / "uasm_qt/uasm.svg").write_text("<svg/>")
            (root / "uasm").touch()
            path = Path(install_linux(root, Path(tmp) / "data"))
            content = path.read_text()
            self.assertIn("Name=UASM Qt Control Center", content)
            self.assertIn(f"Exec={desktop_quote(root.resolve() / 'uasm')} gui", content)
            self.assertIn("Terminal=false", content)

    def test_percent(self):
        self.assertEqual(desktop_quote("/tmp/100%"), '"/tmp/100%%"')
