"""
miniPuffer - preview without the screen

Runs the aquarium for a while and saves an animated GIF (10 fps) plus a few PNG
frames to ..\working\, so the look can be checked without touching COM7.
Also prints how many pixels would be sent each frame (rough speed estimate).

Run from the code folder:
    ..\..\.venv\Scripts\python.exe tools\preview.py --seconds 30 --color gold
"""

import argparse
import random
import sys
from pathlib import Path

CODE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE_DIR))

from app.render import Renderer, load_background       # noqa: E402
from app.scene import Scene                             # noqa: E402
from app.sprites import FishSprites, ASSETS             # noqa: E402

WORKING = CODE_DIR.parent / "working"
FPS = 10
BYTES_PER_SEC = 480 * 320 * 2 / 1.4      # measured: full frame ~1.4 s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=30)
    ap.add_argument("--color", default="gold")
    ap.add_argument("--feed-at", type=float, default=4)
    ap.add_argument("--bubbles-at", type=float, default=12)
    ap.add_argument("--puff-at", type=float, default=17)
    ap.add_argument("--deflate-at", type=float, default=24)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--scale", type=float, default=1.0, help="GIF size multiplier")
    a = ap.parse_args()

    sprites = FishSprites(ASSETS, a.color)
    scene = Scene(480, 320, sprites.sizes(), sprites.mouth, auto_puff=None, rng=random.Random(a.seed))
    renderer = Renderer(load_background(ASSETS), sprites)
    events = sorted([(a.feed_at, scene.feed), (a.bubbles_at, scene.blow_bubbles),
                     (a.puff_at, scene.toggle_puff), (a.deflate_at, scene.toggle_puff)], key=lambda e: e[0])

    WORKING.mkdir(exist_ok=True)
    frames, sent = [], []
    n = int(a.seconds * FPS)
    for i in range(n):
        t = i / FPS
        while events and events[0][0] <= t:
            events.pop(0)[1]()
        scene.step(1 / FPS)
        parts = renderer.frame(scene)
        sent.append(sum(im.width * im.height for im, _, _ in parts))
        img = renderer.canvas
        if a.scale != 1:
            img = img.resize((int(480 * a.scale), int(320 * a.scale)))
        frames.append(img.copy())
        if i % (5 * FPS) == 0:
            img.save(WORKING / f"preview_{int(t):03d}s.png")

    out = WORKING / f"preview_{a.color}.gif"
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=1000 // FPS, loop=0)
    steady = sent[1:]
    worst = max(steady)
    print(f"Saved {out}")
    print(f"Pixels sent per frame: avg {sum(steady) / len(steady):.0f}, max {worst}")
    print(f"Estimated send time: avg {sum(steady) / len(steady) * 2 / BYTES_PER_SEC * 1000:.0f} ms, "
          f"max {worst * 2 / BYTES_PER_SEC * 1000:.0f} ms (target {1000 // FPS} ms)")


if __name__ == "__main__":
    main()
