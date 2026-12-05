import json
import tempfile
import unittest
from pathlib import Path

from app import config
from app.display import ScreenStalled
from app.status import ScreenStatus


class StatusTests(unittest.TestCase):
    def test_starts_not_frozen(self):
        self.assertFalse(ScreenStatus().frozen)

    def test_stall_while_running_is_not_frozen_yet(self):
        s = ScreenStatus()
        s.ready()
        self.assertIsNone(s.error(ScreenStalled("x"), during_open=False))
        self.assertFalse(s.frozen)

    def test_stall_during_reset_means_frozen_once(self):
        s = ScreenStatus()
        s.ready()
        s.error(ScreenStalled("x"), during_open=False)
        self.assertEqual(s.error(ScreenStalled("x"), during_open=True), "frozen")
        self.assertTrue(s.frozen)
        self.assertIsNone(s.error(ScreenStalled("x"), during_open=True), "only report it once")

    def test_other_errors_during_open_are_not_frozen(self):
        s = ScreenStatus()
        self.assertIsNone(s.error(RuntimeError("COM7 busy"), during_open=True))
        self.assertIsNone(s.error(OSError("port gone"), during_open=True))
        self.assertFalse(s.frozen)

    def test_ready_after_frozen_reports_recovered(self):
        s = ScreenStatus()
        s.error(ScreenStalled("x"), during_open=True)
        self.assertEqual(s.ready(), "recovered")
        self.assertFalse(s.frozen)
        self.assertIsNone(s.ready())


class FpsSettingTests(unittest.TestCase):
    def test_fps_default_and_choices(self):
        self.assertEqual(config.DEFAULTS["fps"], 5)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "settings.json"
            for value, expected in ((10, 10), (5, 5), (3, 3), (0, 5), (60, 5), ("x", 5)):
                p.write_text(json.dumps({"fps": value}))
                self.assertEqual(config.load(p)["fps"], expected, value)


if __name__ == "__main__":
    unittest.main()
