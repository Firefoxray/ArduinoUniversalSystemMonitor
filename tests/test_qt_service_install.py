import tempfile
import unittest
from pathlib import Path
from uasm_qt.service_runner import save_targets, load_targets
from uasm_qt.service_install import render_dropin

class ServiceInstallTests(unittest.TestCase):
    def test_targets_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            saved = save_targets('[{"kind":"usb","port":"/dev/ttyACM0","serial":"ABC","pid":4098}]',tmp)
            self.assertEqual(load_targets(tmp),saved)
            with self.assertRaises(ValueError):
                save_targets('[{"kind":"wifi","port":"192.168.0.5:5000","name":"old"}]',tmp)
            self.assertEqual(load_targets(tmp),saved)
    def test_override(self):
        text = render_dropin("/home/user/repo space","/usr/bin/python3","enabled","inactive")
        self.assertIn("ExecStart=\nExecStart=",text)
        self.assertIn("-m uasm_qt.service_runner",text)
        self.assertIn("WorkingDirectory=/home/user/repo space\n",text)
        self.assertNotIn('WorkingDirectory="',text)
        self.assertNotIn("User=root",text)
        self.assertIn("# original-active=inactive",text)
        with self.assertRaises(ValueError):
            render_dropin("/tmp/test","/usr/bin/python3","masked","active")

    def test_report_on_preflight_error(self):
        import json
        from unittest.mock import patch
        from uasm_qt.service_install import main
        from pathlib import Path
        import os
        cwd = os.getcwd()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                report = Path(tmp) / "result.json"
                with patch("sys.argv", ["service_install", "migrate", "--report-file", str(report)]), patch("uasm_qt.service_install.migrate", side_effect=ValueError("Existing override")):
                    self.assertEqual(main(), 1)
                result = json.loads(report.read_text())
                self.assertEqual(result["code"], 1)
                self.assertIn("Existing override", result["message"])
        finally:
            os.chdir(cwd)

    def test_fedora_vendor_dropin_allowed(self):
        from uasm_qt.service_install import conflicting_dropins
        vendor = "/usr/lib/systemd/system/service.d/10-timeout-abort.conf"
        custom = "/etc/systemd/system/arduino-monitor.service.d/override.conf"
        self.assertEqual(conflicting_dropins(""), [])
        self.assertEqual(conflicting_dropins(vendor), [])
        self.assertEqual(conflicting_dropins(vendor + " " + custom), [custom])
        self.assertEqual(conflicting_dropins("/etc/systemd/system/service.d/10-timeout-abort.conf"), ["/etc/systemd/system/service.d/10-timeout-abort.conf"])


    def test_systemd_accepts_generated_unit(self):
        import sys
        import shutil
        import subprocess
        analyze = shutil.which("systemd-analyze")
        if sys.platform != "linux" or not analyze:
            self.skipTest("systemd-analyze unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo space"
            root.mkdir()
            unit = Path(tmp) / "uasm-test.service"
            unit.write_text("[Unit]\nDescription=UASM syntax test\n" +
                            render_dropin(root, sys.executable, "enabled", "inactive"))
            result = subprocess.run([analyze, "verify", str(unit)], capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
