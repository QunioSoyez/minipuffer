"""
miniPuffer - drawing

Keeps a full 480x320 canvas (background + flakes + fish + bubbles) and works out
which parts changed since the last frame, so only those small rectangles are sent
to the screen (a full-screen send takes ~1.4 s; a fish-sized patch is ~0.05 s).

Background: assets\\background.jpg (or background.png), scaled to fill 480x320 and
centre-cropped (no stretching). If there is none, or it can't be read, a built-in
water gradient with a sandy bottom is used.
"""

import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from app.scene import FLAKE_SIZE

FULL_FRAME_SHARE = 0.4      # changed area above this share of the screen -> send one full frame

BUBBLE_EDGE = (205, 235, 255)
BUBBLE_SHINE = (255, 255, 255)
FLAKE_COLORS = ((235, 140, 55), (205, 165, 95))


def default_background(size=(480, 320)):
    """Blue water gradient with a sandy bottom (always the same picture)."""
    w, h = size
    img = Image.new("RGB", size)
    d = ImageDraw.Draw(img)
    top, bottom = (40, 110, 160), (12, 45, 85)
    for y in range(h):
        t = y / max(1, h - 1)
        d.line([(0, y), (w, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)))
    sand_top = h - 24
    rnd = random.Random(42)
    for x in range(w):
        bump = round(2 * ((x // 37) % 2) + rnd.random())       # gentle uneven sand line
        d.line([(x, sand_top + bump), (x, h)], fill=(190, 165, 115))
    for _ in range(140):                                     # pebbles / speckles
        x, y = rnd.randrange(w), rnd.randrange(sand_top + 4, h)
        c = rnd.choice(((160, 135, 90), (215, 195, 150), (140, 120, 85)))
        d.point((x, y), fill=c)
    return img


def load_picture(path, size=(480, 320), pad=0):
    """One picture scaled to fill size (+pad px per side) and centre-cropped. None if unreadable."""
    full = (size[0] + 2 * pad, size[1] + 2 * pad)
    try:
        with Image.open(path) as im:
            im = im.convert("RGBA")
            flat = Image.new("RGBA", im.size, (0, 0, 0, 255))
            flat.alpha_composite(im)
            return ImageOps.fit(flat.convert("RGB"), full, Image.LANCZOS)
    except Exception as e:  # corrupt / unreadable file
        print(f"Could not read {Path(path).name} ({e}); skipping it.")
        return None


def load_background(assets_dir, size=(480, 320), pad=0):
    """assets\\background.jpg (or .png) at size (+pad px on every side for the burn-in pixel shift).
    Falls back to the built-in water + sand."""
    for name in ("background.jpg", "background.png"):
        path = Path(assets_dir) / name
        if path.exists():
            img = load_picture(path, size, pad)
            if img is not None:
                return img
            break
    return default_background((size[0] + 2 * pad, size[1] + 2 * pad))


def merge_rects(rects, width, height):
    """Clip boxes (x0, y0, x1, y1) to the screen and merge any that overlap or touch."""
    boxes = []
    for x0, y0, x1, y1 in rects:
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(width, x1), min(height, y1)
        if x1 > x0 and y1 > y0:
            boxes.append([x0, y0, x1, y1])
    merged = True
    while merged:
        merged = False
        out = []
        while boxes:
            a = boxes.pop()
            for b in boxes:
                if a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]:
                    boxes.remove(b)
                    boxes.append([min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])])
                    merged = True
                    break
            else:
                out.append(a)
        boxes = out
    return sorted(tuple(b) for b in boxes)


class Renderer:
    def __init__(self, bg, sprites, pad=0, size=(480, 320)):
        self.width, self.height = size
        self.pad = pad
        self.bg_big = bg
        self.sprites = sprites
        self.offset = (0, 0)
        self.bg = None
        self._crop_bg()
        self.canvas = self.bg.copy()
        self._last = None            # set of (kind, box, state) drawn last frame; None = full frame next

    # ---- changes from outside ------------------------------------------------
    def invalidate(self):
        self._last = None

    def set_background(self, bg):
        self.bg_big = bg
        self._crop_bg()
        self.invalidate()

    def set_sprites(self, sprites):
        self.sprites = sprites
        if self._last is not None:      # forget the fish so it gets redrawn in the new colour
            self._last = {item for item in self._last if item[0] != "fish"}

    def set_shift(self, dx, dy):
        self.offset = (dx, dy)
        self._crop_bg()
        self.invalidate()

    def _crop_bg(self):
        dx, dy = self.offset
        left, top = self.pad - dx, self.pad - dy
        self.bg = self.bg_big.crop((left, top, left + self.width, top + self.height))

    # ---- drawing -------------------------------------------------------------
    def _items(self, scene):
        """Everything on screen as (kind, box, state)."""
        items = set()
        for fl in scene.flakes:
            x, y = int(round(fl.x)), int(round(fl.y))
            items.add(("flake", (x, y, x + FLAKE_SIZE, y + FLAKE_SIZE), (id(fl) % 2,)))
        f = scene.fish
        items.add(("fish", (f.x, f.y, f.x + f.w, f.y + f.h), (f.level, f.facing_left)))
        for b in scene.bubbles:
            x, y = int(round(b.x)), int(round(b.y))
            items.add(("bubble", (x - b.r, y - b.r, x + b.r + 1, y + b.r + 1), (b.r,)))
        return items

    def _compose(self, items):
        self.canvas = self.bg.copy()
        d = ImageDraw.Draw(self.canvas)
        order = {"flake": 0, "fish": 1, "bubble": 2}
        for kind, box, state in sorted(items, key=lambda i: (order[i[0]], i[1])):
            x0, y0, x1, y1 = box
            if kind == "flake":
                d.rectangle((x0, y0, x1 - 1, y1 - 1), fill=FLAKE_COLORS[state[0]])
                d.point((x0, y0), fill=FLAKE_COLORS[1 - state[0]])
            elif kind == "fish":
                level, left = state
                spr = self.sprites.frame(level, left)
                self.canvas.paste(spr, (x0, y0), spr)
            else:
                r = state[0]
                d.ellipse((x0, y0, x1 - 1, y1 - 1), outline=BUBBLE_EDGE)
                d.point((x0 + r // 2 + 1, y0 + r // 2), fill=BUBBLE_SHINE)

    def frame(self, scene):
        """Parts to send: [(image, x, y)]. Full frame first time / after invalidate."""
        items = self._items(scene)
        if self._last is None:
            self._compose(items)
            self._last = items
            return [(self.canvas.copy(), 0, 0)]
        changed = items ^ self._last
        if not changed:
            return []
        self._compose(items)
        self._last = items
        return self._to_parts([box for _, box, _ in changed])

    def _to_parts(self, boxes):
        rects = merge_rects(boxes, self.width, self.height)
        area = sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in rects)
        if area > self.width * self.height * FULL_FRAME_SHARE:
            return [(self.canvas.copy(), 0, 0)]
        return [(self.canvas.crop(r), r[0], r[1]) for r in rects]
