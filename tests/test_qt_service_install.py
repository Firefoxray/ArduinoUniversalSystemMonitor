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
        text = render_dropin(Path("/home/user/repo space"),Path("/usr/bin/python3"),"enabled","inactive")
        self.assertIn("ExecStart=\nExecStart=",text)
        self.assertIn("-m uasm_qt.service_runner",text)
        self.assertNotIn("User=root",text)
        self.assertIn("# original-active=inactive",text)
        with self.assertRaises(ValueError):
            render_dropin("/tmp/test","/usr/bin/python3","masked","active")
