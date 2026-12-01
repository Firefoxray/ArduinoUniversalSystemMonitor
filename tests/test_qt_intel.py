import unittest
from uasm_qt.hardware import intel_busy


class IntelTests(unittest.TestCase):
    def test_latest_complete_engine_sample(self):
        text = '{"engines":{"Render/3D":{"busy":20.5},"Video":{"busy":0}}},'
        text += '{"engines":{"Render/3D":{"busy":5},"Video":{"busy":51}}},'
        text += '{"engines":{"Render/3D":'
        self.assertEqual(intel_busy(text), 51.0)

    def test_missing_and_invalid(self):
        self.assertIsNone(intel_busy('{"clients":{"busy":50}}'))
        self.assertIsNone(intel_busy('{"engines":{"Video":{"busy":-1}}}'))

    def test_zero_valid(self):
        self.assertEqual(intel_busy(b'{"engines":{"Render":{"busy":0}}}'), 0.0)
