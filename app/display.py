"""
miniPuffer - screen wrapper

Talks to the Turing Smart Screen 3.5" (Rev A) through the upstream
turing-smart-screen-python driver (never modified), vendored in vendor/turing/
(see vendor/turing/README.txt). Landscape, 480x320.
Copied from miniDisplay's app/display.py (stall guard included), minus the gauges.

A full-screen send takes ~1.4 s over the serial link, so the renderer only hands
us the small rectangles that changed each frame.

Stall guard: the upstream driver opens COM7 with no write timeout, so if the screen
stops taking data (seen on the Plugable dock) a send waits forever and the screen
freezes. Every write gets WRITE_TIMEOUT; a stall raises ScreenStalled, which run.py
catches to close the port, reset the screen and redraw.

Burn-in guard: every `pixel_shift_minutes` the background moves to the next spot in a
+/-6 px pattern (shift_due() tells run.py when; the renderer does the moving).
run.py also switches to the next background picture every few hours (app/backgrounds.py).

Note: the upstream logger writes log.log to the current folder.
"""

import sys
import time
from pathlib import Path

import serial

CODE_DIR = Path(__file__).resolve().parents[1]                     # ...\minipuffer\minipuffer
# Driver files copied from turing-smart-screen-python. In the packaged .exe PyInstaller
# bundles them (pathex in the .spec), so this path is only needed when running from source.
UPSTREAM = CODE_DIR / "vendor" / "turing"                          # ...\minipuffer\minipuffer\vendor\turing

SHIFT_PAD = 6
SHIFT_PATTERN = [(0, 0), (6, 0), (6, 6), (0, 6), (-6, 6), (-6, 0), (-6, -6), (0, -6), (6, -6)]

WIDTH, HEIGHT = 480, 320
WRITE_TIMEOUT = 5   # seconds a single serial write may take before we call the screen stalled


class ScreenStalled(Exception):
    """The screen stopped accepting data.

    Deliberately NOT a serial.SerialException: upstream's WriteLine catches those
    (and swallows timeouts as "Too fast! Slow down!"), so this one gets through to run.py.
    """


def _upstream():
    if str(UPSTREAM) not in sys.path:
        sys.path.insert(0, str(UPSTREAM))
    from library.lcd.lcd_comm_rev_a import LcdCommRevA, Orientation
    return LcdCommRevA, Orientation


def _guarded_write(lcd):
    """Replacement for lcd.serial_write that can't block forever."""
    def write(data):
        ser = lcd.lcd_serial
        # Reset() and upstream's error handler open a new port object, so check every time
        if ser.write_timeout != WRITE_TIMEOUT:
            ser.write_timeout = WRITE_TIMEOUT
        try:
            ser.write(data)
        except serial.SerialTimeoutException:
            # diagnostics: CTS = screen says "ready for data" (upstream opens the port with RTS/CTS flow control)
            try:
                state = f"cts={ser.cts} dsr={ser.dsr} out_waiting={ser.out_waiting} write_size={len(data)}"
            except Exception as e:
                state = f"line state unavailable ({e})"
            raise ScreenStalled(f"screen did not accept data within {WRITE_TIMEOUT} s [{state}]") from None
    return write


def port_state(com_port):
    """"free", "busy" (another app, e.g. miniDisplay, has it) or "missing" (screen unplugged)."""
    try:
        serial.Serial(com_port).close()
        return "free"
    except serial.SerialException as e:
        text = str(e).lower()
        if "access is denied" in text or "permissionerror" in text:
            return "busy"
        return "missing"


def port_free(com_port):
    return port_state(com_port) == "free"


class Screen:
    def __init__(self, settings):
        self.settings = settings
        self.lcd = None
        self.shift_i = 0
        self.next_shift = 0.0

    @property
    def offset(self):
        return SHIFT_PATTERN[self.shift_i]

    def open(self):
        LcdCommRevA, Orientation = _upstream()
        # Upstream expects portrait dimensions; orientation flips it to 480x320
        self.lcd = LcdCommRevA(com_port=self.settings["com_port"], display_width=320, display_height=480)
        self.lcd.serial_write = _guarded_write(self.lcd)   # stall guard (see top of file)
        self.lcd.Reset()              # clears the screen (takes ~5 s)
        self.lcd.InitializeComm()
        self.lcd.SetBrightness(level=self.settings["brightness"])
        self.lcd.SetOrientation(orientation=Orientation.LANDSCAPE)
        self.next_shift = time.monotonic() + self.settings["pixel_shift_minutes"] * 60

    def shift_due(self):
        """Step to the next pixel-shift spot if it's time. True = caller must redraw with the new offset."""
        minutes = self.settings["pixel_shift_minutes"]
        if minutes <= 0 or time.monotonic() < self.next_shift:
            return False
        self.shift_i = (self.shift_i + 1) % len(SHIFT_PATTERN)
        self.next_shift = time.monotonic() + minutes * 60
        return True

    def send(self, parts):
        """parts: [(PIL image, x, y)] from Renderer.frame()."""
        for img, x, y in parts:
            self.lcd.DisplayPILImage(img, x, y)

    def set_brightness(self, level):
        self.lcd.SetBrightness(level=level)

    def off(self):
        if self.lcd:
            self.lcd.ScreenOff()

    def close(self):
        if self.lcd:
            try:
                self.lcd.closeSerial()
            except Exception:
                pass


if __name__ == "__main__":
    # Hardware self-test: quit miniDisplay first. Slides the deflated fish across the
    # built-in background for 15 s and prints the frame rate.
    # Run from C:\01apps\miniDisplay\minipuffer\minipuffer with:  ..\..\.venv\Scripts\python.exe -m app.display
    from app import config
    from app.render import Renderer, load_background
    from app.scene import Scene
    from app.sprites import FishSprites, ASSETS

    s = config.load()
    if not port_free(s["com_port"]):
        sys.exit(f"{s['com_port']} is busy - quit miniDisplay first.")
    sprites = FishSprites(ASSETS, s["color"])
    scene = Scene(WIDTH, HEIGHT, sprites.sizes(), sprites.mouth, auto_puff=None)
    renderer = Renderer(load_background(ASSETS), sprites)
    scr = Screen(s)
    print("Opening screen (reset takes ~5 s)...")
    scr.open()
    scr.send(renderer.frame(scene))
    print("Sliding the fish for 15 s...")
    sends, send_time, t0 = 0, 0.0, time.perf_counter()
    step = 0
    while time.perf_counter() - t0 < 15:
        scene.fish.cx = 60 + step * 2              # 2 px per frame, as fast as the screen takes it
        if scene.fish.cx > 420:
            step, scene.fish.cx = 0, 60
        parts = renderer.frame(scene)
        if parts:
            s0 = time.perf_counter()
            scr.send(parts)
            send_time += time.perf_counter() - s0
            sends += 1
        step += 1
    print(f"{sends} screen updates in 15 s = {sends / 15:.1f} updates/s, "
          f"avg send {send_time / max(1, sends) * 1000:.0f} ms (app runs at 10/s = 100 ms budget)")
    scr.off()
    scr.close()
    print("Done.")
