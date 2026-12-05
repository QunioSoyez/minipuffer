"""
miniPuffer - system tray icon

Right-click menu: Inflate / Deflate (toggle), Feed, Blow bubbles, Auto-puff, Color, Brightness,
Rotate backgrounds, Next background, Reload background, Quit. Setting changes are saved to settings.json right away.

The tray runs on the main thread and never touches the screen or the scene itself:
it calls on_action(kind) and the render loop (which owns COM7) applies it next frame.
Kinds: "puff", "feed", "bubbles", "auto_puff", "color", "brightness", "rotate_hours",
"next_bg", "background".
"""

import pystray
from PIL import Image

from app import config
from app.config import AUTO_PUFF, BRIGHTNESS_LEVELS, COLORS, ROTATE_CHOICES
from app.sprites import ASSETS


def tray_image():
    """The inflated puffer, square-padded, for the tray icon."""
    fish = Image.open(ASSETS / "fish_3.png").convert("RGBA")
    side = max(fish.size)
    img = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    img.alpha_composite(fish, ((side - fish.width) // 2, (side - fish.height) // 2))
    return img.resize((64, 64), Image.NEAREST)


class Tray:
    def __init__(self, settings, on_action, on_quit):
        """
        settings:  the shared settings dict (modified in place)
        on_action: called with the kind of action (see top of file)
        on_quit:   called when Quit is chosen
        """
        self.settings = settings
        self.on_action = on_action
        self.on_quit = on_quit
        self.icon = pystray.Icon("miniPuffer", tray_image(), "miniPuffer", menu=self._menu())

    def _menu(self):
        auto = pystray.Menu(*[
            pystray.MenuItem(name.title(), self._set("auto_puff", name),
                             checked=lambda item, v=name: self.settings["auto_puff"] == v, radio=True)
            for name in AUTO_PUFF
        ])
        color = pystray.Menu(*[
            pystray.MenuItem(name.title(), self._set("color", name),
                             checked=lambda item, v=name: self.settings["color"] == v, radio=True)
            for name in COLORS
        ])
        brightness = pystray.Menu(*[
            pystray.MenuItem(f"{lvl}%", self._set("brightness", lvl),
                             checked=lambda item, v=lvl: self.settings["brightness"] == v, radio=True)
            for lvl in BRIGHTNESS_LEVELS
        ])
        rotate = pystray.Menu(*[
            pystray.MenuItem("Off" if h == 0 else f"Every {h} h", self._set("rotate_hours", h),
                             checked=lambda item, v=h: self.settings["rotate_hours"] == v, radio=True)
            for h in ROTATE_CHOICES
        ])
        return pystray.Menu(
            pystray.MenuItem("Inflate / Deflate", self._act("puff"), default=True),
            pystray.MenuItem("Feed", self._act("feed")),
            pystray.MenuItem("Blow bubbles", self._act("bubbles")),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Auto-puff", auto),
            pystray.MenuItem("Color", color),
            pystray.MenuItem("Brightness", brightness),
            pystray.MenuItem("Rotate backgrounds", rotate),
            pystray.MenuItem("Next background", self._act("next_bg")),
            pystray.MenuItem("Reload background", self._act("background")),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", self._quit),
        )

    def _act(self, kind):
        def action(icon, item):
            self.on_action(kind)
        return action

    def _set(self, name, value):
        def action(icon, item):
            self.settings[name] = value
            try:
                config.save(self.settings)
            except OSError as e:
                print(f"Could not save settings.json: {e}")
            self.on_action(name)
            self.icon.update_menu()
        return action

    def set_frozen(self, frozen):
        """Show a notification + hover text when the screen freezes, and when it's back."""
        try:
            if frozen:
                self.icon.title = "miniPuffer - screen frozen: unplug and replug it"
                self.icon.notify("The screen froze. Unplug it and plug it back in; "
                                 "miniPuffer reconnects by itself.", "miniPuffer")
            else:
                self.icon.title = "miniPuffer"
                self.icon.notify("Screen is back.", "miniPuffer")
        except Exception as e:      # a notification must never stop the fish
            print(f"Tray notification failed: {e}")

    def _quit(self, icon, item):
        self.on_quit()
        self.icon.stop()

    def run(self):
        """Blocks until Quit (or stop())."""
        self.icon.run()

    def stop(self):
        self.icon.stop()


if __name__ == "__main__":
    # Self-test (no screen): show the tray icon and print each action.
    # Run from the code folder with:  ..\..\.venv\Scripts\python.exe -m app.tray
    s = config.load()
    t = Tray(s, on_action=lambda kind: print(f"action: {kind}  auto_puff={s['auto_puff']} color={s['color']} "
                                             f"brightness={s['brightness']} rotate={s['rotate_hours']} h"),
             on_quit=lambda: print("quit"))
    print("Tray icon is up (check the hidden icons ^ arrow). Use the menu, then Quit.")
    t.run()
