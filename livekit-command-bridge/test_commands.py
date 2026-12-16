import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from commands import command_from_speech


class Commands(unittest.TestCase):
    def test_volume_mute_hdmi_and_unknown(self):
        self.assertEqual(command_from_speech("Volume up"), {"kind": "key", "key": "KEY_VOLUP"})
        self.assertEqual(command_from_speech("mute"), {"kind": "key", "key": "KEY_MUTE"})
        self.assertEqual(command_from_speech("power off"), {"kind": "power", "on": False})
        self.assertEqual(command_from_speech("hdmi 2"), {"kind": "input", "source": "HDMI2"})
        self.assertIsNone(command_from_speech("what's the weather"))
        self.assertIsNone(command_from_speech(""))


if __name__ == "__main__":
    unittest.main()
