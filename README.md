<p align="center">
  <img src="docs/images/puffer.png" alt="miniPuffer, the inflated pixel puffer fish" width="240">
</p>

<h1 align="center">miniPuffer</h1>

<p align="center">
  A tiny desk aquarium: a pixel-art puffer fish that slowly swims around a 3.5" USB screen,<br>
  controlled from the Windows system tray.
</p>

<p align="center">
  <img src="docs/images/screenshot.png" alt="miniPuffer on the 480x320 screen" width="480">
</p>

## Features

- 🐡 A slow, calm puffer fish that wanders around the screen with a gentle bob
- 🎈 Puffs up on its own every few minutes, then deflates (Off / Sometimes / Often)
- 🍤 **Feed** — flakes sink from the top and the fish swims over to eat them
- 🫧 **Blow bubbles** — bubbles drift up from the fish's mouth
- 🎨 Fish colours: Gold, Blue, Pink, Green
- 🖼️ Backgrounds: pick one of the samples in `bkgd-images/` (coral, pebbles, sand, stones) or use your own: copy it to `assets/background.jpg` and click **Reload background** (see `bkgd-images/how-to-change-bkgd.txt`)
- 🔄 Burn-in guard for screens that stay on all day: switches to the next background every 2 hours (Off / 1 / 2 / 4 h) and shifts the picture a few pixels every 10 minutes
- 🔆 Brightness control, auto-recovery if the screen is unplugged or stalls

Everything is in the tray menu (right-click the puffer icon):
**Inflate / Deflate · Feed · Blow bubbles · Auto-puff · Color · Brightness · Rotate backgrounds · Next background · Reload background · Quit**

## Hardware

- **Screen:** 3.5" USB-C IPS mini display, 480x320 — [the one I bought on AliExpress](https://www.aliexpress.us/item/3256813179180002.html).
  Sold as "Turmo"; it is a Turing Smart Screen 3.5" (hardware revision A) and shows up in Windows as a USB serial device (e.g. `COM7`).
- The screen can't run anything by itself: the PC draws every frame and sends it over USB.
  A full-screen update takes ~1.4 s, so miniPuffer only sends the small patches that changed (~33 ms for a fish-sized patch), 5 times per second by default.
- **Known issue:** every so often (minutes to hours) the screen's own controller locks up and stops taking data. Only unplugging it fixes that (restarting the app or the USB device in Windows doesn't). miniPuffer shows a tray notification when it happens and reconnects by itself after you replug.

## Requirements

- Windows 11, Python 3.10+ (developed on 3.14)
- [turing-smart-screen-python](https://github.com/mathoudebine/turing-smart-screen-python) cloned next to this project (used unmodified for the Rev A display driver)
- Python packages in `requirements.txt`: pyserial, Pillow, pystray, pywin32
- No admin rights needed

Expected folder layout:

```
miniDisplay\
├── .venv\                          Python virtual environment
├── turing-smart-screen-python\     upstream driver (git clone)
└── minipuffer\
    └── minipuffer\                 this repo
```

## Setup

```powershell
# from the miniDisplay folder
git clone https://github.com/mathoudebine/turing-smart-screen-python
python -m venv .venv
mkdir minipuffer
cd minipuffer
git clone https://github.com/QunioSoyez/minipuffer
cd minipuffer
..\..\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run

```powershell
cd minipuffer\minipuffer
..\..\.venv\Scripts\python.exe run.py
```

Or create a desktop shortcut once (runs with no console window):

```powershell
powershell -ExecutionPolicy Bypass -File tools\install_shortcut.ps1
```

Only one program can use the screen's COM port at a time, so close any other screen app first.
If the port is busy, miniPuffer logs it and keeps retrying every 5 seconds.

Quit from the tray menu (the screen turns off).

## Settings

Saved to `settings.json` when you change something in the tray:

| Setting | Default | Notes |
|---|---|---|
| `com_port` | `COM7` | the screen's COM port |
| `brightness` | `25` | 10 / 25 / 50 % (max 50: these screens get hot) |
| `auto_puff` | `sometimes` | `off`, `sometimes` (every 3–8 min), `often` (every 1–3 min) |
| `color` | `gold` | `gold`, `blue`, `pink`, `green` |
| `pixel_shift_minutes` | `10` | burn-in guard: move the picture ±6 px this often, `0` = off |
| `fps` | `5` | screen updates per second (1–10). Fewer = less data to the screen |
| `rotate_hours` | `2` | burn-in guard: next background this often (`0`, `1`, `2`, `4`; `0` = off). Cycles through `assets/background.jpg` + `bkgd-images/`, duplicates skipped |

Swim speed, flake and bubble counts and puff timings are constants at the top of `app/scene.py`.

## Preview without the screen

```powershell
..\..\.venv\Scripts\python.exe tools\preview.py --seconds 30 --color blue
```

Writes an animated GIF to `..\working\`.

## Tests

```powershell
..\..\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## How it works

| File | What it does |
|---|---|
| `app/scene.py` | Moves the fish, flakes and bubbles (no drawing) |
| `app/render.py` | Keeps the full 480x320 picture and works out which rectangles changed |
| `app/status.py` | Decides when the screen counts as frozen (for the tray notification) |
| `app/display.py` | Sends those rectangles to the screen; write timeout + auto-reset if the screen stalls |
| `app/backgrounds.py` | Background rotation list and timer |
| `app/sprites.py` | Loads the fish sprites (`assets/fish_0..3.png`), 2x pixel scaling, colour presets |
| `app/tray.py` | Tray icon and menu |
| `run.py` | Starts the render loop (5 updates/s) and the tray |
| `tools/make_sprites.py` | Cut the sprites out of the original draft art |

The fish sprites are plain PNGs (deflated → inflated, facing right), so they can be edited in any pixel-art tool.

## License

[MIT](LICENSE) — covers the code, the fish sprites and the sample background images in this repo.

The display driver it uses, [turing-smart-screen-python](https://github.com/mathoudebine/turing-smart-screen-python), is a separate project under GPL-3.0 and is not included here.

## Credits

- Display driver: [turing-smart-screen-python](https://github.com/mathoudebine/turing-smart-screen-python) by mathoudebine (GPL-3.0), not included in this repo.
- Sibling project: miniDisplay, a retro dial-gauge PC stats panel for the same screen.
