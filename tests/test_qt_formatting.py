import unittest
from unittest.mock import patch
from uasm_qt.formatting import os_label, uptime_label, frequency_label, gpu_label
from uasm_qt.storage_labels import storage_lines

class FormattingTests(unittest.TestCase):
    def test_fedora(self):
        os_label.cache_clear()
        try:
            with patch("uasm_qt.formatting.sys.platform", "linux"), patch("uasm_qt.formatting.platform.freedesktop_os_release", return_value={"PRETTY_NAME":"Fedora Linux 45 (KDE Plasma Desktop Edition)"}):
                self.assertEqual(os_label(), "Fedora Linux 45")
        finally:
            os_label.cache_clear()
    def test_time_frequency_gpu(self):
        self.assertEqual(uptime_label(142*3600), "5d 22h")
        self.assertEqual(uptime_label(3660), "1h 1m")
        self.assertEqual(frequency_label(800), "800 MHz")
        self.assertEqual(frequency_label(2300), "2.30 GHz")
        self.assertEqual(gpu_label("Intel Corporation Alder Lake-UP3 GT2 [Iris Xe Graphics] (rev 0c)"), "Intel Iris Xe Graphics")
    def test_storage(self):
        rows = [("/", "/dev/nvme0n1p3", 1, 2, 50), ("/boot", "/dev/nvme0n1p2", 1, 2, 50), ("/home","/dev/nvme0n1p3",1,2,50)]
        lines = storage_lines(rows, [{"model":"Samsung PM9A1","size":512000000000}])
        self.assertEqual(lines[:5], ["/ 50%", "/home 50%", "/boot 50%", "Physical drives:", "Samsung PM9A1 512GB"])
        self.assertEqual(len(lines),8)
