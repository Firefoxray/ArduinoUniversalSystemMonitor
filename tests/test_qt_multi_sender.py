import json
import unittest
from types import SimpleNamespace
from uasm_qt.multi_sender import parse_targets, usb_port, payload_for

class MultiTests(unittest.TestCase):
    def test_duplicate_physical_board(self):
        with self.assertRaises(ValueError):
            parse_targets(json.dumps([
                {"kind":"usb","port":"COM3","serial":"ABC","pid":4098},
                {"kind":"wifi","port":"192.168.0.5:5000","serial":"abc","name":"test"},
            ]))

    def test_usb_serial_survives_port_change(self):
        target = parse_targets('[{"kind":"usb","port":"COM3","serial":"ABC","pid":4098}]')[0]
        board = SimpleNamespace(vid=0x2341,pid=4098,serial_number="ABC",device="COM4")
        self.assertEqual(usb_port(target,[board]),"COM4")
        with self.assertRaises(ConnectionError):
            usb_port(target,[])

    def test_route_ip_field(self):
        frame = b"|".join([b"x"]*73)+b"\n"
        result = payload_for(frame,"192.168.0.22").split(b"|")
        self.assertEqual(len(result),73)
        self.assertEqual(result[23],b"192.168.0.22")
