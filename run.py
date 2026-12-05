"""
miniPuffer - entry point

Aquarium with a pixel puffer fish on the Turmo 3.5" USB screen (480x320).
Starts the animation loop in a background thread and the tray icon on the main thread.
No admin rights needed. The screen's COM port is picked in the tray (COM port menu).
Only one app can use that port: quit miniDisplay first.

Start (messages show in the window):
    cd C:\\01apps\\miniDisplay\\minipuffer\\minipuffer
    ..\\..\\.venv\\Scripts\\python.exe run.py
or double-click launch.pyw (no window; messages go to logs\\minipuffer.log).
Installed: miniPuffer.exe (PyInstaller build) does the same; logs\\ is next to the .exe.

Stop with tray icon -> Quit (turns the screen off).
"""

import os
import sys
import threading
import time
import traceback
from pathlib import Path

# Same rule as app/config.py APP_DIR: the .exe's folder when packaged, else this file's folder
if getattr(sys, "frozen", False):
    CODE_DIR = Path(sys.executable).resolve().parent
else:
    CODE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(CODE_DIR))

# Upstream's logger writes log.log to the current folder: keep it in logs\
LOG_DIR = CODE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)
os.chdir(LOG_DIR)

# Started windowless (pythonw.exe): there is no console, so send messages to a log file
if sys.stdout is None or sys.stderr is None:
    _log = open(LOG_DIR / "minipuffer.log", "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = _log
print(f"\n==== miniPuffer start {time.strftime('%Y-%m-%d %H:%M:%S')} ====")

import win32api                        # noqa: E402
import win32event                      # noqa: E402
import winerror                        # noqa: E402

from app import config                 # noqa: E402
from app.config import AUTO_PUFF       # noqa: E402
from app.display import Screen, port_state, SHIFT_PAD, WIDTH, HEIGHT  # noqa: E402
from app.backgrounds import Backgrounds                # noqa: E402
from app.render import Renderer                        # noqa: E402
from app.scene import Scene            # noqa: E402
from app.sprites import FishSprites, ASSETS           # noqa: E402
from app.status import ScreenStatus                    # noqa: E402
from app.tray import Tray              # noqa: E402

def log(msg):
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {msg}")


RETRY_SECONDS = 5   # wait before reopening the screen after an error (unplugged, port busy)
MAX_DT = 0.5        # never step the fish more than this at once (e.g. after a slow send)


class App:
    def __init__(self):
        self.settings = config.load()
        self.stop = threading.Event()
        self.pending = []
        self.status = ScreenStatus()
        self.on_frozen = lambda frozen: None     # set by main(): tray notification
        self.lock = threading.Lock()
        self.sprites = FishSprites(ASSETS, self.settings["color"])
        self.scene = Scene(WIDTH, HEIGHT, self.sprites.sizes(), self.sprites.mouth,
                           auto_puff=AUTO_PUFF[self.settings["auto_puff"]])
        self.backgrounds = Backgrounds(pad=SHIFT_PAD, rotate_hours=self.settings["rotate_hours"])
        self.renderer = Renderer(self.backgrounds.current(), self.sprites, pad=SHIFT_PAD)
        self.open_port = None       # the COM port the screen was opened on
        self.reconnect = False      # set when a different port is picked in the tray

    # called from the tray thread
    def on_action(self, kind):
        with self.lock:
            self.pending.append(kind)

    def on_quit(self):
        self.stop.set()

    def _apply(self, kind, screen):
        if kind == "puff":
            self.scene.toggle_puff()
        elif kind == "feed":
            self.scene.feed()
        elif kind == "bubbles":
            self.scene.blow_bubbles()
        elif kind == "auto_puff":
            self.scene.set_auto_puff(AUTO_PUFF[self.settings["auto_puff"]])
        elif kind == "color":
            self.sprites = FishSprites(ASSETS, self.settings["color"])
            self.renderer.set_sprites(self.sprites)
        elif kind == "brightness":
            screen.set_brightness(self.settings["brightness"])
        elif kind == "background":
            self.renderer.set_background(self.backgrounds.reset())
            log("Background reloaded (assets\\background.jpg).")
        elif kind == "next_bg":
            self.renderer.set_background(self.backgrounds.next())
            log("Next background.")
        elif kind == "rotate_hours":
            self.backgrounds.set_interval(self.settings["rotate_hours"])
        elif kind == "com_port":
            if self.settings["com_port"] != self.open_port:
                self.reconnect = True

    # background thread: owns the serial port
    def loop(self):
        screen = None
        last = time.monotonic()
        opened_at, frames_ok, sending = time.monotonic(), 0, []
        opening = False
        try:
            while not self.stop.is_set():
                try:
                    if screen is None:
                        state = port_state(self.settings["com_port"])
                        if state == "busy":
                            raise RuntimeError(f"{self.settings['com_port']} busy - quit miniDisplay first "
                                               "(or another app is using the screen)")
                        if state == "missing":
                            raise RuntimeError(f"{self.settings['com_port']} not found - is the screen plugged in?")
                        if not self.status.frozen:
                            log("Opening screen (reset takes ~5 s)...")
                        opening = True
                        self.open_port = self.settings["com_port"]
                        screen = Screen(self.settings)
                        screen.open()
                        opening = False
                        self.renderer.invalidate()
                        log("Screen ready.")
                        if self.status.ready() == "recovered":
                            log("Screen is back after being frozen.")
                            self.on_frozen(False)
                        last = time.monotonic()
                        opened_at, frames_ok = time.monotonic(), 0

                    start = time.monotonic()
                    with self.lock:
                        pending, self.pending = self.pending, []
                    for kind in pending:
                        self._apply(kind, screen)
                    if self.reconnect:
                        # A different port was picked in the tray: let go of this one, open the new one
                        self.reconnect = False
                        log(f"Switching screen from {self.open_port} to {self.settings['com_port']}.")
                        try:
                            screen.off()
                        except Exception:
                            pass
                        screen.close()
                        screen = None
                        continue
                    if screen.shift_due():
                        self.renderer.set_shift(*screen.offset)
                    if self.backgrounds.due():
                        self.renderer.set_background(self.backgrounds.next())
                        log("Background rotated.")

                    self.scene.step(min(MAX_DT, start - last))
                    last = start
                    parts = self.renderer.frame(self.scene)
                    sending = [f"{im.width}x{im.height}@{x},{y}" for im, x, y in parts]   # diagnostics
                    screen.send(parts)
                    if parts:
                        frames_ok += 1
                # SystemExit too: upstream calls sys.exit() if COM7 can't be reopened after 10 tries
                except (Exception, SystemExit) as e:
                    if self.status.frozen:
                        pass        # already reported; stay quiet until it's replugged
                    elif isinstance(e, RuntimeError):
                        log(f"Screen not available: {e}. Retrying in {RETRY_SECONDS} s.")
                    else:
                        log("Screen error, retrying in a few seconds:")
                        if screen is not None and frames_ok:
                            print(f"  {frames_ok} updates OK over {(time.monotonic() - opened_at) / 60:.1f} min; "
                                  f"failed while sending: {sending}")
                        traceback.print_exc()
                    frames_ok = 0
                    if self.status.error(e, during_open=opening) == "frozen":
                        log("Screen is FROZEN (its chip stopped responding). Unplug it and plug it back in; "
                            "miniPuffer reconnects by itself.")
                        self.on_frozen(True)
                    opening = False
                    if screen is not None:
                        screen.close()
                    screen = None
                    self.stop.wait(RETRY_SECONDS)
                    continue

                self.stop.wait(max(0.0, 1 / self.settings["fps"] - (time.monotonic() - start)))
        finally:
            if screen is not None:
                try:
                    screen.off()
                except Exception:
                    pass
                screen.close()
            print("Stopped.")


def main():
    # Single instance: a second copy would fight over the COM port
    mutex = win32event.CreateMutex(None, False, "Global\\miniPuffer_single_instance")  # noqa: F841 (kept alive)
    if win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS:
        print("miniPuffer is already running. Exiting.")
        return

    app = App()
    worker = threading.Thread(target=app.loop, name="render", daemon=True)
    tray = Tray(app.settings, on_action=app.on_action, on_quit=app.on_quit)
    app.on_frozen = tray.set_frozen
    worker.start()
    print("miniPuffer running. Use the tray icon (right-click) to feed, puff, bubbles, or Quit.")
    tray.run()              # blocks until Quit

    app.stop.set()
    worker.join(timeout=10)


if __name__ == "__main__":
    main()
