import tempfile
import unittest
from pathlib import Path

from PIL import Image

from app import config
from app.backgrounds import Backgrounds
from app.render import default_background

W, H = 480, 320


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def solid(path, color, size=(480, 320)):
    Image.new("RGB", size, color).save(path)


class BackgroundsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.assets = root / "assets"
        self.samples = root / "bkgd-images"
        self.assets.mkdir()
        self.samples.mkdir()
        self.clock = FakeClock()

    def tearDown(self):
        self.tmp.cleanup()

    def make(self, hours=2):
        return Backgrounds(self.assets, self.samples, rotate_hours=hours, clock=self.clock)

    def red(self, img):
        return img.getpixel((W // 2, H // 2))[0] > 150

    def test_starts_with_assets_background(self):
        solid(self.assets / "background.jpg", (220, 0, 0))
        solid(self.samples / "a.jpg", (0, 0, 220))
        self.assertTrue(self.red(self.make().current()))

    def test_order_assets_first_then_samples_sorted(self):
        solid(self.assets / "background.jpg", (220, 0, 0))
        solid(self.samples / "b.jpg", (0, 0, 200))
        solid(self.samples / "a.png", (0, 200, 0))
        names = [p.name for p in self.make().files()]
        self.assertEqual(names, ["background.jpg", "a.png", "b.jpg"])

    def test_duplicates_skipped(self):
        solid(self.samples / "stones.jpg", (10, 120, 10))
        (self.assets / "background.jpg").write_bytes((self.samples / "stones.jpg").read_bytes())
        solid(self.samples / "sand.jpg", (200, 180, 120))
        names = [p.name for p in self.make().files()]
        self.assertEqual(names, ["background.jpg", "sand.jpg"])

    def test_non_images_ignored(self):
        (self.samples / "how-to-change-bkgd.txt").write_text("hi")
        solid(self.samples / "a.jpg", (0, 0, 200))
        self.assertEqual([p.name for p in self.make().files()], ["a.jpg"])

    def test_next_cycles_and_wraps(self):
        solid(self.assets / "background.jpg", (220, 0, 0))
        solid(self.samples / "a.jpg", (0, 0, 220))
        b = self.make()
        self.assertFalse(self.red(b.next()))
        self.assertTrue(self.red(b.next()))

    def test_reset_goes_back_to_assets_background(self):
        solid(self.assets / "background.jpg", (220, 0, 0))
        solid(self.samples / "a.jpg", (0, 0, 220))
        b = self.make()
        b.next()
        self.assertTrue(self.red(b.reset()))

    def test_unreadable_file_skipped(self):
        solid(self.assets / "background.jpg", (220, 0, 0))
        (self.samples / "a.jpg").write_bytes(b"not an image")
        solid(self.samples / "b.jpg", (0, 0, 220))
        b = self.make()
        self.assertEqual(b.next().getpixel((10, 10))[2] > 150, True)

    def test_no_images_uses_default(self):
        b = self.make()
        self.assertEqual(b.current().tobytes(), default_background((W, H)).tobytes())
        self.assertEqual(b.next().tobytes(), default_background((W, H)).tobytes())

    def test_new_sample_picked_up_without_restart(self):
        solid(self.assets / "background.jpg", (220, 0, 0))
        b = self.make()
        solid(self.samples / "new.jpg", (0, 0, 220))
        self.assertFalse(self.red(b.next()))

    def test_pad_size(self):
        solid(self.assets / "background.jpg", (220, 0, 0))
        b = Backgrounds(self.assets, self.samples, pad=6, clock=self.clock)
        self.assertEqual(b.current().size, (W + 12, H + 12))

    def test_rotation_due_every_2_hours(self):
        b = self.make(2)
        self.clock.t = 2 * 3600 - 1
        self.assertFalse(b.due())
        self.clock.t = 2 * 3600 + 1
        self.assertTrue(b.due())
        self.assertFalse(b.due(), "timer restarts after it fires")
        self.clock.t = 4 * 3600 + 2
        self.assertTrue(b.due())

    def test_rotation_off(self):
        b = self.make(0)
        self.clock.t = 100 * 3600
        self.assertFalse(b.due())

    def test_set_interval_restarts_timer(self):
        b = self.make(0)
        self.clock.t = 10 * 3600
        b.set_interval(1)
        self.clock.t = 10 * 3600 + 3599
        self.assertFalse(b.due())
        self.clock.t = 10 * 3600 + 3601
        self.assertTrue(b.due())

    def test_next_restarts_timer(self):
        solid(self.samples / "a.jpg", (0, 0, 220))
        b = self.make(1)
        self.clock.t = 3000
        b.next()
        self.clock.t = 3600 + 100
        self.assertFalse(b.due())


class RotateSettingTests(unittest.TestCase):
    def test_rotate_hours_setting(self):
        self.assertEqual(config.DEFAULTS["rotate_hours"], 2)
        self.assertEqual(config.ROTATE_CHOICES, (0, 1, 2, 4))

    def test_bad_rotate_hours_falls_back(self):
        import json
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "settings.json"
            p.write_text(json.dumps({"rotate_hours": 7}))
            self.assertEqual(config.load(p)["rotate_hours"], 2)
            p.write_text(json.dumps({"rotate_hours": 0}))
            self.assertEqual(config.load(p)["rotate_hours"], 0)


if __name__ == "__main__":
    unittest.main()
