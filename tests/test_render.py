import random
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from app import render
from app.render import Renderer, load_background, default_background, merge_rects
from app.scene import Scene
from app.sprites import FishSprites, ASSETS

W, H = 480, 320


def scene_for(sprites, seed=1):
    return Scene(W, H, sprites.sizes(), sprites.mouth, auto_puff=None, rng=random.Random(seed))


class BackgroundTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_missing_background_uses_default(self):
        bg = load_background(self.dir)
        self.assertEqual(bg.size, (W, H))
        self.assertEqual(bg.mode, "RGB")
        self.assertEqual(bg.tobytes(), default_background((W, H)).tobytes())

    def test_big_jpg_resized_to_480x320(self):
        Image.new("RGB", (1920, 1080), (200, 0, 0)).save(self.dir / "background.jpg")
        bg = load_background(self.dir)
        self.assertEqual(bg.size, (W, H))
        r, g, b = bg.getpixel((240, 160))
        self.assertGreater(r, 150)

    def test_png_with_alpha_ok(self):
        Image.new("RGBA", (480, 320), (0, 200, 0, 128)).save(self.dir / "background.png")
        bg = load_background(self.dir)
        self.assertEqual((bg.size, bg.mode), ((W, H), "RGB"))

    def test_jpg_preferred_over_png(self):
        Image.new("RGB", (480, 320), (200, 0, 0)).save(self.dir / "background.jpg")
        Image.new("RGB", (480, 320), (0, 0, 200)).save(self.dir / "background.png")
        self.assertGreater(load_background(self.dir).getpixel((5, 5))[0], 150)

    def test_corrupt_file_uses_default(self):
        (self.dir / "background.jpg").write_bytes(b"this is not a jpeg")
        bg = load_background(self.dir)
        self.assertEqual(bg.tobytes(), default_background((W, H)).tobytes())

    def test_pad_gives_bigger_image(self):
        self.assertEqual(load_background(self.dir, pad=2).size, (W + 4, H + 4))


class RectTests(unittest.TestCase):
    def test_merge_rects_overlap_and_clip(self):
        out = merge_rects([(0, 0, 10, 10), (5, 5, 20, 20), (100, 100, 110, 110), (470, 310, 500, 340)], W, H)
        self.assertIn((0, 0, 20, 20), out)
        self.assertIn((100, 100, 110, 110), out)
        self.assertIn((470, 310, 480, 320), out)
        self.assertEqual(len(out), 3)

    def test_merge_touching(self):
        self.assertEqual(merge_rects([(0, 0, 10, 10), (10, 0, 20, 10)], W, H), [(0, 0, 20, 10)])

    def test_empty_and_offscreen_dropped(self):
        self.assertEqual(merge_rects([(-20, -20, -5, -5), (5, 5, 5, 9)], W, H), [])


class RendererTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sprites = FishSprites(ASSETS, "gold")

    def setUp(self):
        self.r = Renderer(default_background((W, H)), self.sprites)
        self.s = scene_for(self.sprites)

    def test_first_frame_is_full(self):
        parts = self.r.frame(self.s)
        self.assertEqual(len(parts), 1)
        img, x, y = parts[0]
        self.assertEqual((img.size, x, y), ((W, H), 0, 0))

    def test_idle_frame_after_no_change_is_empty(self):
        self.r.frame(self.s)
        self.assertEqual(self.r.frame(self.s), [])

    def test_moved_fish_rect_covers_old_and_new(self):
        self.r.frame(self.s)
        f = self.s.fish
        old = (f.x, f.y, f.x + f.w, f.y + f.h)
        f.cx += 5
        parts = self.r.frame(self.s)
        self.assertEqual(len(parts), 1)
        img, x, y = parts[0]
        new = (f.x, f.y, f.x + f.w, f.y + f.h)
        self.assertLessEqual(x, min(old[0], new[0]))
        self.assertLessEqual(y, min(old[1], new[1]))
        self.assertGreaterEqual(x + img.width, max(old[2], new[2]))
        self.assertGreaterEqual(y + img.height, max(old[3], new[3]))
        self.assertLess(img.width * img.height, W * H * 0.4)

    def test_sent_pixels_match_canvas(self):
        self.r.frame(self.s)
        self.s.fish.cx += 7
        img, x, y = self.r.frame(self.s)[0]
        self.assertEqual(img.tobytes(), self.r.canvas.crop((x, y, x + img.width, y + img.height)).tobytes())

    def test_big_change_sends_full_frame(self):
        self.r.frame(self.s)
        for i in range(40):
            self.s.bubbles.append(render_bubble(i))
        for _ in range(3):
            self.s.feed()
        self.s.fish.cx += 3
        parts = self.r.frame(self.s)
        area = sum(im.width * im.height for im, _, _ in parts)
        if area > W * H * 0.4:
            self.fail("over 40 % should be one full frame")
        # force a big change: move fish to another corner and add bubbles everywhere
        r2 = Renderer(default_background((W, H)), self.sprites)
        r2.frame(self.s)
        for b in self.s.bubbles:
            b.y -= 40
        for fl in self.s.flakes:
            fl.y += 50
        self.s.fish.cx = 60
        parts = r2.frame(self.s)
        area = sum(im.width * im.height for im, _, _ in parts)
        self.assertTrue(len(parts) == 1 and parts[0][0].size == (W, H) or area <= W * H * 0.4)

    def test_full_frame_threshold(self):
        self.r.frame(self.s)
        parts = self.r._to_parts([(0, 0, 400, 200)])
        self.assertEqual(len(parts), 1)
        self.assertEqual(parts[0][0].size, (W, H))

    def test_invalidate_gives_full_frame(self):
        self.r.frame(self.s)
        self.r.invalidate()
        self.assertEqual(self.r.frame(self.s)[0][0].size, (W, H))

    def test_color_change_redraws_fish(self):
        self.r.frame(self.s)
        self.r.set_sprites(FishSprites(ASSETS, "blue"))
        self.assertEqual(len(self.r.frame(self.s)), 1)

    def test_shift_moves_background(self):
        big = load_background(Path("/nonexistent"), pad=2)
        r = Renderer(big, self.sprites, pad=2)
        r.frame(self.s)
        a = r.canvas.getpixel((10, 300))
        r.set_shift(2, 2)
        self.assertEqual(r.frame(self.s)[0][0].size, (W, H))
        self.assertEqual(r.canvas.getpixel((12, 302)), a)


def render_bubble(i):
    from app.scene import Bubble
    return Bubble(20 + i * 10, 100 + (i % 5) * 30, 4, 0)


if __name__ == "__main__":
    unittest.main()
