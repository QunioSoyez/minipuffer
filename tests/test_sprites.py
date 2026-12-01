import unittest

import numpy as np
from PIL import Image, ImageOps

from app import sprites
from app.config import COLORS


class SpriteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gold = sprites.FishSprites(sprites.ASSETS, "gold")
        cls.native = [Image.open(sprites.ASSETS / f"fish_{i}.png").size for i in range(sprites.LEVELS)]

    def test_four_frames_load_and_scale_2x(self):
        self.assertEqual(sprites.LEVELS, 4)
        for lvl in range(4):
            w, h = self.native[lvl]
            self.assertEqual(self.gold.size(lvl), (w * 2, h * 2))
            self.assertEqual(self.gold.frame(lvl, False).size, (w * 2, h * 2))
            self.assertEqual(self.gold.frame(lvl, False).mode, "RGBA")

    def test_frames_get_bigger(self):
        areas = [w * h for w, h in (self.gold.size(l) for l in range(4))]
        self.assertEqual(areas, sorted(areas))

    def test_transparent_background(self):
        for lvl in range(4):
            self.assertEqual(self.gold.frame(lvl, False).getpixel((0, 0))[3], 0)

    def test_flip_mirrors(self):
        for lvl in range(4):
            right = self.gold.frame(lvl, False)
            left = self.gold.frame(lvl, True)
            self.assertEqual(np.asarray(left).tolist(), np.asarray(ImageOps.mirror(right)).tolist())

    def test_recolor_changes_body_keeps_outline(self):
        g = np.asarray(self.gold.frame(3, False)).astype(int)
        dark = (g[:, :, 3] > 0) & (g[:, :, :3].max(axis=2) < 60)
        self.assertTrue(dark.any())
        for color in COLORS[1:]:
            c = np.asarray(sprites.FishSprites(sprites.ASSETS, color).frame(3, False)).astype(int)
            self.assertTrue((c != g).any(), color)
            self.assertTrue((c[dark] == g[dark]).all(), color)
            self.assertTrue((c[:, :, 3] == g[:, :, 3]).all(), color)

    def test_unknown_color_uses_gold(self):
        odd = sprites.FishSprites(sprites.ASSETS, "purple")
        self.assertEqual(np.asarray(odd.frame(0, False)).tolist(), np.asarray(self.gold.frame(0, False)).tolist())

    def test_mouth_inside_frame(self):
        for lvl in range(4):
            w, h = self.gold.size(lvl)
            for left in (False, True):
                mx, my = self.gold.mouth(lvl, left)
                self.assertTrue(0 <= mx < w and 0 <= my < h, (lvl, left, mx, my))
            # facing right -> mouth on the right half
            self.assertGreater(self.gold.mouth(lvl, False)[0], w // 2)
            self.assertLess(self.gold.mouth(lvl, True)[0], w // 2)


if __name__ == "__main__":
    unittest.main()
