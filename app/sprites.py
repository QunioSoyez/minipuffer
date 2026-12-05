"""
miniPuffer - fish sprites

Loads assets\\fish_0.png .. fish_3.png (0 = deflated, 3 = fully inflated; drawn facing
RIGHT at native art size), scales them 2x (nearest neighbour, keeps the pixel look),
recolours them for the colour presets and makes the left-facing copies.

Recolour: the gold body/fin colours (saturated browns/yellows) get a new hue; the dark
outline, eye and cream belly stay as they are.
"""

import colorsys
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from app.config import APP_DIR

CODE_DIR = APP_DIR                     # source folder, or the .exe's folder when installed
ASSETS = CODE_DIR / "assets"

LEVELS = 4
SCALE = 2

# Mouth position per level as a fraction of the sprite size (fish facing right)
MOUTH = [(0.97, 0.62), (0.94, 0.55), (0.90, 0.45), (0.88, 0.45)]

# Colour presets: None = original, else (hue degrees, saturation multiplier)
PRESETS = {
    "gold": None,
    "blue": (205, 1.1),
    "pink": (330, 0.9),
    "green": (110, 0.9),
}


def _is_body(rgb):
    """True for the colours that get recoloured (not outline, not cream belly)."""
    h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    return s >= 0.3 and v >= 0.3


def _shift(rgb, hue, sat_mul):
    h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    r, g, b = colorsys.hsv_to_rgb(hue / 360, min(1.0, s * sat_mul), v)
    return round(r * 255), round(g * 255), round(b * 255)


def recolor(img, color):
    """Copy of an RGBA sprite with the body colours shifted to the preset."""
    preset = PRESETS.get(color)
    if preset is None:
        return img.copy()
    a = np.asarray(img).copy()
    opaque = a[:, :, 3] > 0
    for rgb in {tuple(int(c) for c in p) for p in a[opaque][:, :3]}:
        if _is_body(rgb):
            mask = opaque & (a[:, :, :3] == rgb).all(axis=2)
            a[mask, :3] = _shift(rgb, *preset)
    return Image.fromarray(a, "RGBA")


class FishSprites:
    def __init__(self, assets_dir=ASSETS, color="gold"):
        self.color = color if color in PRESETS else "gold"
        self._right, self._left = [], []
        for lvl in range(LEVELS):
            img = Image.open(Path(assets_dir) / f"fish_{lvl}.png").convert("RGBA")
            img = img.resize((img.width * SCALE, img.height * SCALE), Image.NEAREST)
            img = recolor(img, self.color)
            self._right.append(img)
            self._left.append(ImageOps.mirror(img))

    def frame(self, level, facing_left):
        return (self._left if facing_left else self._right)[level]

    def size(self, level):
        return self._right[level].size

    def sizes(self):
        return [self.size(lvl) for lvl in range(LEVELS)]

    def mouth(self, level, facing_left):
        w, h = self.size(level)
        fx, fy = MOUTH[level]
        x = int(w * fx)
        if facing_left:
            x = w - 1 - x
        return x, int(h * fy)
