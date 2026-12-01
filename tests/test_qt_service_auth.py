import unittest
from uasm_qt.service_auth import terminal_command, service_command, service_reached


class ServiceAuthTests(unittest.TestCase):
    def test_konsole(self):
        cmd = terminal_command("stop", lambda name: "/usr/bin/konsole" if name == "konsole" else None)
        self.assertEqual(cmd, ("/usr/bin/konsole", ["--nofork", "-e", "/usr/bin/sudo", "/usr/bin/systemctl", "stop", "arduino-monitor.service"]))

    def test_no_terminal(self):
        self.assertIsNone(terminal_command("start", lambda name: None))

    def test_fixed_unit_and_action(self):
        with self.assertRaises(ValueError):
            service_command("restart other.service")
        self.assertTrue(service_reached("start", "active"))
        self.assertFalse(service_reached("start", "failed"))
        self.assertTrue(service_reached("stop", "inactive"))
        self.assertFalse(service_reached("stop", "activating"))
