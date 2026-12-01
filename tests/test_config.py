import json
import tempfile
import unittest
from pathlib import Path

from app import config


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "settings.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_missing_file_gives_defaults(self):
        s = config.load(self.path)
        self.assertEqual(s, config.DEFAULTS)
        self.assertEqual(s["com_port"], "COM7")
        self.assertEqual(s["brightness"], 25)
        self.assertEqual(s["auto_puff"], "sometimes")
        self.assertEqual(s["color"], "gold")
        self.assertEqual(s["pixel_shift_minutes"], 10)

    def test_roundtrip_save_load(self):
        s = config.load(self.path)
        s["color"] = "blue"
        s["auto_puff"] = "often"
        s["brightness"] = 10
        config.save(s, self.path)
        self.assertEqual(config.load(self.path), s)

    def test_bad_values_fall_back(self):
        self.path.write_text(json.dumps({"color": "purple", "auto_puff": "always",
                                         "brightness": 900, "pixel_shift_minutes": -5}))
        s = config.load(self.path)
        self.assertEqual(s["color"], "gold")
        self.assertEqual(s["auto_puff"], "sometimes")
        self.assertEqual(s["brightness"], 50)
        self.assertEqual(s["pixel_shift_minutes"], 0)
        self.path.write_text(json.dumps({"brightness": "x", "com_port": 7}))
        s = config.load(self.path)
        self.assertEqual(s["brightness"], 25)
        self.assertEqual(s["com_port"], "COM7")

    def test_broken_json_gives_defaults(self):
        self.path.write_text("{ not json")
        self.assertEqual(config.load(self.path), config.DEFAULTS)

    def test_unknown_keys_ignored(self):
        self.path.write_text(json.dumps({"fish_count": 9, "color": "pink"}))
        s = config.load(self.path)
        self.assertNotIn("fish_count", s)
        self.assertEqual(s["color"], "pink")

    def test_auto_puff_ranges(self):
        self.assertIsNone(config.AUTO_PUFF["off"])
        self.assertEqual(config.AUTO_PUFF["sometimes"], (180, 480))
        self.assertEqual(config.AUTO_PUFF["often"], (60, 180))


if __name__ == "__main__":
    unittest.main()
