"""
miniPuffer - settings

Defaults live here. Changes made from the tray are saved to settings.json in APP_DIR:
next to run.py when run from source, next to miniPuffer.exe when installed.
Anything missing or invalid in settings.json falls back to the default.
"""

import copy
import json
import sys
from pathlib import Path

# The app's own folder (settings.json, logs\, assets\, bkgd-images\ live here).
# Packaged with PyInstaller, __file__ points inside the bundle, so use the .exe's folder instead.
if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent       # ...\miniPuffer (installed)
else:
    APP_DIR = Path(__file__).resolve().parents[1]         # ...\minipuffer\minipuffer (source)
CODE_DIR = APP_DIR                                         # old name, kept for compatibility
SETTINGS_FILE = APP_DIR / "settings.json"

COLORS = ("gold", "blue", "pink", "green")
BRIGHTNESS_LEVELS = (10, 25, 50)
ROTATE_CHOICES = (0, 1, 2, 4)      # hours between background changes, 0 = off

# Seconds between automatic puffs: random within (min, max). None = never.
AUTO_PUFF = {
    "off": None,
    "sometimes": (180, 480),    # every 3-8 min
    "often": (60, 180),         # every 1-3 min
}

DEFAULTS = {
    "com_port": "COM7",
    "brightness": 25,            # %, keep <= 50 (Rev A screens get hot)
    "auto_puff": "sometimes",    # off / sometimes / often
    "color": "gold",             # gold / blue / pink / green
    "pixel_shift_minutes": 10,   # burn-in guard: nudge the whole picture a few px this often (0 = off)
    "rotate_hours": 2,           # burn-in guard: switch to the next background this often (0 = off)
    "fps": 5,                    # screen updates per second (1-10). Fewer = less data to the screen
}


def _validate(s):
    """Reset bad values instead of crashing."""
    if not isinstance(s["com_port"], str) or not s["com_port"].strip():
        s["com_port"] = DEFAULTS["com_port"]
    try:
        s["brightness"] = max(0, min(50, int(s["brightness"])))
    except (TypeError, ValueError):
        s["brightness"] = DEFAULTS["brightness"]
    if s["auto_puff"] not in AUTO_PUFF:
        s["auto_puff"] = DEFAULTS["auto_puff"]
    if s["color"] not in COLORS:
        s["color"] = DEFAULTS["color"]
    try:
        s["pixel_shift_minutes"] = max(0.0, min(1440.0, float(s["pixel_shift_minutes"])))
    except (TypeError, ValueError):
        s["pixel_shift_minutes"] = DEFAULTS["pixel_shift_minutes"]
    if isinstance(s["fps"], bool) or not isinstance(s["fps"], int) or not 1 <= s["fps"] <= 10:
        s["fps"] = DEFAULTS["fps"]
    if s["rotate_hours"] not in ROTATE_CHOICES or isinstance(s["rotate_hours"], bool):
        s["rotate_hours"] = DEFAULTS["rotate_hours"]
    return s


def load(path=SETTINGS_FILE):
    """Defaults with any valid values from settings.json applied."""
    s = copy.deepcopy(DEFAULTS)
    try:
        saved = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return s
    if isinstance(saved, dict):
        for key, value in saved.items():
            if key in s:
                s[key] = value
    return _validate(s)


def save(settings, path=SETTINGS_FILE):
    Path(path).write_text(json.dumps(settings, indent=2), encoding="utf-8")


if __name__ == "__main__":
    # Self-test: ..\..\.venv\Scripts\python.exe -m app.config
    print(load())
