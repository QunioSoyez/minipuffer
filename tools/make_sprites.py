"""
miniPuffer - one-off: cut the fish sprites out of the draft image

Reads ..\minipuffer-draft1.jpg (AI pixel-art draft, ~8.47 screen px per art pixel),
samples one colour per art pixel, snaps colours to a small palette, makes the white
background transparent and writes native-size sprites (fish facing RIGHT):

    assets\fish_0.png   deflated
    assets\fish_1.png   in-between (made from the deflated fish, stretched rounder)
    assets\fish_2.png   in-between (made from the inflated fish, shrunk)
    assets\fish_3.png   inflated
    ..\working\sprites_sheet.png   4x contact sheet for checking by eye

The PNGs can be touched up by hand afterwards in any paint program (keep the
palette colours exact, or recolour presets won't map them).

Run from the code folder:  ..\..\.venv\Scripts\python.exe tools\make_sprites.py
"""

from pathlib import Path

import numpy as np
from PIL import Image

CODE_DIR = Path(__file__).resolve().parents[1]
DRAFT = CODE_DIR.parent / "minipuffer-draft1.jpg"
ASSETS = CODE_DIR / "assets"
WORKING = CODE_DIR.parent / "working"

CELL = 8.47                       # draft px per art pixel (measured)
# draft-pixel boxes around each fish (x0, y0, x1, y1), with a little margin
BOXES = {"deflated": (90, 340, 522, 500), "inflated": (666, 186, 1192, 644)}
PALETTE_SIZE = 10


def _best_phase(gray, axis):
    """Offset (0..CELL) where grid lines line up with the biggest colour jumps."""
    d = np.abs(np.diff(gray, axis=axis)).sum(axis=1 - axis)
    best, best_ph = -1, 0.0
    for ph in np.arange(0, CELL, 0.25):
        idx = np.round(np.arange(ph, len(d) - 1, CELL)).astype(int)
        score = d[idx].mean()
        if score > best:
            best, best_ph = score, ph
    return best_ph + 1        # the jump sits between pixel i and i+1


def cut(img, box):
    """Sample the art pixels inside box. Returns RGBA uint8 array (rows, cols, 4)."""
    a = np.asarray(img.crop(box).convert("RGB")).astype(float)
    gray = a.mean(axis=2, keepdims=True).repeat(3, axis=2)
    px, py = _best_phase(gray, 1), _best_phase(gray, 0)
    xs = np.arange(px, a.shape[1] - CELL / 2, CELL)
    ys = np.arange(py, a.shape[0] - CELL / 2, CELL)
    out = np.zeros((len(ys), len(xs), 4), np.uint8)
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            cx, cy = int(x + CELL / 2), int(y + CELL / 2)
            patch = a[cy - 2:cy + 2, cx - 2:cx + 2].reshape(-1, 3)
            rgb = np.median(patch, axis=0)
            out[j, i, :3] = rgb
            out[j, i, 3] = 255
    _clear_background(out)
    return out


def _clear_background(arr):
    """Flood-fill near-white from the edges -> transparent (keeps white inside, e.g. the eye)."""
    h, w = arr.shape[:2]
    white = arr[:, :, :3].min(axis=2) > 225
    stack = [(y, x) for y in range(h) for x in (0, w - 1)] + [(y, x) for x in range(w) for y in (0, h - 1)]
    seen = np.zeros((h, w), bool)
    while stack:
        y, x = stack.pop()
        if not (0 <= y < h and 0 <= x < w) or seen[y, x] or not white[y, x]:
            continue
        seen[y, x] = True
        arr[y, x, 3] = 0
        stack += [(y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)]


def trim(arr):
    ys, xs = np.where(arr[:, :, 3] > 0)
    return arr[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def snap_palette(arrays):
    """Snap all opaque pixels of all sprites to one shared small palette."""
    opaque = np.concatenate([a[a[:, :, 3] > 0][:, :3] for a in arrays])
    strip = Image.fromarray(opaque.reshape(1, -1, 3))
    q = strip.quantize(colors=PALETTE_SIZE, method=Image.Quantize.MEDIANCUT)
    pal = np.array(q.getpalette()[:PALETTE_SIZE * 3]).reshape(-1, 3)
    for a in arrays:
        m = a[:, :, 3] > 0
        rgb = a[m][:, :3].astype(int)
        nearest = ((rgb[:, None, :] - pal[None, :, :]) ** 2).sum(2).argmin(1)
        a[m, :3] = pal[nearest]
    return pal


def clean_strays(arr):
    """Drop single opaque pixels with no opaque neighbours (JPEG noise)."""
    alpha = arr[:, :, 3] > 0
    h, w = alpha.shape
    for y in range(h):
        for x in range(w):
            if alpha[y, x]:
                n = alpha[max(0, y - 1):y + 2, max(0, x - 1):x + 2].sum() - 1
                if n == 0:
                    arr[y, x, 3] = 0
    return arr


def resize_nearest(arr, size):
    return np.asarray(Image.fromarray(arr, "RGBA").resize(size, Image.NEAREST)).copy()


def main():
    img = Image.open(DRAFT)
    deflated = clean_strays(trim(cut(img, BOXES["deflated"])))
    inflated = clean_strays(trim(cut(img, BOXES["inflated"])))[:, ::-1].copy()   # draft faces left
    snap_palette([deflated, inflated])

    dh, dw = deflated.shape[:2]
    ih, iw = inflated.shape[:2]
    # in-betweens: deflated stretched rounder, inflated shrunk
    f1 = resize_nearest(deflated, (round(dw * 0.95), round(dh * 1.7)))
    f2 = resize_nearest(inflated, (round(iw * 0.8), round(ih * 0.75)))

    ASSETS.mkdir(exist_ok=True)
    frames = [deflated, f1, f2, inflated]
    for i, f in enumerate(frames):
        Image.fromarray(f, "RGBA").save(ASSETS / f"fish_{i}.png")
        print(f"fish_{i}.png  {f.shape[1]}x{f.shape[0]}")

    WORKING.mkdir(exist_ok=True)
    sheet = Image.new("RGBA", (sum(f.shape[1] for f in frames) * 4 + 50, max(f.shape[0] for f in frames) * 4 + 20),
                      (60, 120, 170, 255))
    x = 10
    for f in frames:
        im = Image.fromarray(f, "RGBA").resize((f.shape[1] * 4, f.shape[0] * 4), Image.NEAREST)
        sheet.alpha_composite(im, (x, 10))
        x += im.width + 10
    sheet.save(WORKING / "sprites_sheet.png")
    print("Contact sheet:", WORKING / "sprites_sheet.png")


if __name__ == "__main__":
    main()
