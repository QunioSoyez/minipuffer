"""
miniPuffer - background rotation (burn-in guard)

The pictures to cycle through: assets\\background.jpg (or .png) first, then every
.jpg / .jpeg / .png in bkgd-images\\ in name order. Files with identical content are
listed once (e.g. background.jpg copied from stones.jpg). The folder is re-read on
every change, so new pictures are picked up without a restart. Unreadable files are
skipped; with no pictures at all the built-in water + sand is used.

Every `rotate_hours` hours due() returns True and the app shows the next picture
(one full redraw). Changing every pixel now and then is the best guard against
image retention on a screen that is on most of the day.
"""

import hashlib
import time
from pathlib import Path

from app.render import default_background, load_picture

from app.config import APP_DIR

CODE_DIR = APP_DIR                     # source folder, or the .exe's folder when installed
ASSETS = CODE_DIR / "assets"
SAMPLES = CODE_DIR / "bkgd-images"
EXTS = (".jpg", ".jpeg", ".png")


class Backgrounds:
    def __init__(self, assets_dir=ASSETS, samples_dir=SAMPLES, size=(480, 320), pad=0,
                 rotate_hours=2, clock=time.monotonic):
        self.assets_dir = Path(assets_dir)
        self.samples_dir = Path(samples_dir)
        self.size, self.pad = size, pad
        self.clock = clock
        self.index = 0
        self.set_interval(rotate_hours)

    # ---- which pictures ------------------------------------------------------
    def files(self):
        found = []
        for name in ("background.jpg", "background.png"):
            p = self.assets_dir / name
            if p.is_file():
                found.append(p)
                break
        if self.samples_dir.is_dir():
            found += sorted((p for p in self.samples_dir.iterdir()
                             if p.is_file() and p.suffix.lower() in EXTS), key=lambda p: p.name.lower())
        unique, seen = [], set()
        for p in found:
            try:
                digest = hashlib.sha1(p.read_bytes()).hexdigest()
            except OSError:
                continue
            if digest not in seen:
                seen.add(digest)
                unique.append(p)
        return unique

    def _default(self):
        return default_background((self.size[0] + 2 * self.pad, self.size[1] + 2 * self.pad))

    def _load_from(self, files, start):
        """First readable picture from position start onwards (wrapping). Sets self.index."""
        for k in range(len(files)):
            i = (start + k) % len(files)
            img = load_picture(files[i], self.size, self.pad)
            if img is not None:
                self.index = i
                return img
        return self._default()

    # ---- pictures --------------------------------------------------------------
    def current(self):
        files = self.files()
        return self._load_from(files, self.index % len(files)) if files else self._default()

    def next(self):
        """Next picture in the list (wraps). Restarts the rotation timer."""
        self._restart_timer()
        files = self.files()
        return self._load_from(files, (self.index + 1) % len(files)) if files else self._default()

    def reset(self):
        """Back to the first picture (assets\\background.jpg). Restarts the rotation timer."""
        self._restart_timer()
        self.index = 0
        return self.current()

    # ---- timer -----------------------------------------------------------------
    def set_interval(self, hours):
        self.rotate_hours = hours
        self._restart_timer()

    def _restart_timer(self):
        self.next_change = self.clock() + self.rotate_hours * 3600 if self.rotate_hours else None

    def due(self):
        """True once every rotate_hours (then the timer restarts)."""
        if self.next_change is None or self.clock() < self.next_change:
            return False
        self._restart_timer()
        return True
