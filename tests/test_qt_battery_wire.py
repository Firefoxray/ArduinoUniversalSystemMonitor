import unittest
from types import SimpleNamespace
from unittest.mock import patch
from uasm_qt.hardware import GPU
from uasm_qt.sender import packet

class BatteryWireTests(unittest.TestCase):
    def test_labels_then_states(self):
        snapshot = SimpleNamespace(cpu=5, per_cpu=(), ram=40, temperature=40,
            hostname="test", os_name="Linux", uptime_seconds=100,
            down_bytes_per_sec=0, up_bytes_per_sec=0, used_gb=4, total_gb=8,
            gpu=GPU(), top_processes=())
        batteries = ("100", "Not Charging", "LAPTOP", [
            {"label":"Logitech G502","percent":"82","status":"Unknown"},
            {"label":"Phone","percent":"70","status":"Charging"},
        ])
        with patch("uasm_qt.sender.drives", return_value=[]), patch("uasm_qt.storage_labels.linux_disks", return_value=[]):
            fields = packet(snapshot,battery=batteries).decode().strip().split("|")
        self.assertEqual(len(fields),73)
        self.assertEqual(fields[67:70], ["Logitech G502: 82%", "Phone: 70%", "--"])
        self.assertEqual(fields[70:73], ["--", "Charging", "--"])
