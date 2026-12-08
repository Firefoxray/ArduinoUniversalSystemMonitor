import unittest
from uasm_qt.qbittorrent import summarize, frame, fallback
from uasm_qt.hardware import GPU
from uasm_qt.windows_sensors import parse_tree

class ParityTests(unittest.TestCase):
    def test_qbt_frame(self):
        result = summarize({"server_state":{"dl_info_speed":1024},"torrents":{"a":{"name":"a|b","state":"downloading","progress":0.5,"eta":60}}})
        self.assertEqual(result["progress"],"50.0%")
        self.assertEqual(result["active_downloads"],"1")
        self.assertEqual(len(frame(result).strip().split(b"|")),10)
        self.assertEqual(frame(fallback("disabled")).split(b"|")[0],b"QBT")
    def test_unknown_clock(self):
        self.assertIsNone(GPU().clock_mhz)
