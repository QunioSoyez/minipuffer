# MiniPuffer - design

Date: 2026-12-01. Status: draft, waiting for Michael's approval.

## Intent
A desk-toy aquarium for the Turmo 3.5" USB screen (480x320, Turing Smart Screen Rev A, COM7):
one pixel-art puffer fish (look from `minipuffer-draft1.jpg`) swims slowly over a background image.
Controlled from a Windows tray icon, like miniDisplay. Sibling app, not part of miniDisplay.

## Goals
- Fish swims around the screen slowly.
- Fish inflates on its own now and then, stays puffed a while, then deflates.
- Tray menu: Inflate/Deflate, Feed (flakes fall, fish swims over and eats them), Blow bubbles.
- Background from `assets\background.jpg` (replace the file to change it).
- Nice to have: fish color presets from the tray.

## Non-goals
- Running at the same time as miniDisplay (only one app can own COM7; Michael quits one before starting the other).
- Smooth 30/60 fps animation (serial link can't do it, see Constraints).
- Multiple fish, sound, touch input, starting with Windows.

## Anti-goals (fails even if it "works")
- A frantic or jittery fish. It should feel calm.
- The screen freezing after hours (same dock stall seen in miniDisplay).
- Changing miniDisplay or the upstream clone in any way.

## Constraints
- Full-screen send is ~1.4 s (~220 KB/s). Animation must only re-send small changed rectangles.
  Estimated ~8-12 fps deflated, fewer when inflated. Fish moves ~1-2 px per frame.
- Windows 11, Python 3.14. Reuse the existing `C:\01apps\miniDisplay\.venv` (already has pyserial, Pillow, pystray, pywin32).
- Upstream driver from `C:\01apps\miniDisplay\turing-smart-screen-python` (read-only, never modified).
- No admin rights needed (no sensors).
- Brightness max 50 % (Rev A screens get hot).

## Approaches considered (fish art)
1. **Cut sprites from the draft image (CHOSEN by Michael).** Two pixel PNGs traced from the draft, shown at 2x
   (deflated ~104x36 px, inflated ~126x110 px on screen). Looks like the draft; PNGs editable by hand; recolor by
   palette swap. Trade-off: inflate is a 3-4 frame "pop", little/no tail wag.
2. Draw the fish in code with a puffiness dial. Smooth inflate, tail wag, any color; only looks like the draft in spirit.
3. Hybrid (draft end-states + code in-betweens + tail layer). Most polished, ~2x the art work, style seams.

## How it works (decided)
- Separate app in `C:\01apps\miniDisplay\minipuffer\minipuffer\`, repo https://github.com/QunioSoyez/minipuffer (public).
- Screen code copied from miniDisplay `app/display.py` (Rev A driver, landscape, 5 s write timeout + `ScreenStalled`,
  reset-and-redraw on error, retry every 5 s if unplugged, catch upstream `SystemExit`).
- Single-instance mutex (own name, so it doesn't block miniDisplay's mutex).
- Tray on main thread, render loop in a background thread that owns COM7 (same split as miniDisplay).

## Builder's calls (Claude's proposals, Michael can change)
- **Rendering:** keep a full 480x320 canvas in memory (background + bubbles + flakes + fish). Each frame, collect the
  old+new bounding boxes of everything that moved, merge overlapping boxes, crop them from the canvas and send.
  If changed area is more than ~40 % of the screen, send one full frame instead.
- **Frame rate:** target 10 fps, fish speed tuned for calm swimming. If a frame runs long, skip ahead (no backlog).
- **Swimming:** fish picks a random spot, glides there with ease-in/out, gentle up/down bob, pauses 1-4 s, repeat.
  Sprite flips to face its direction. Stays fully on screen.
- **Auto puff:** random every 3-8 min; stays puffed 10-20 s; slows down while puffed. Tray: Auto-puff Off / Sometimes / Often.
- **Inflate/Deflate menu item:** one toggle item; label shows the opposite of the current state.
- **Feed:** 5-8 flakes drop from random spots at the top, sink slowly with a little side-to-side drift. Fish swims to
  the nearest flake, short "gulp", flake gone. Flakes that reach the bottom rest there and are eaten too.
  Feeding while puffed: fish deflates first.
- **Bubbles:** 4-6 small round bubbles from the fish's mouth, rise with a wobble, pop at the top.
- **Sprites:** `assets/fish_deflated.png`, `assets/fish_inflated.png`, plus 2 in-between frames Claude draws
  from those two. Native pixel size, scaled 2x nearest-neighbor at load. Transparent background.
- **Colors (nice to have):** palette swap of the fish's body colors. Presets: Gold (original), Blue, Pink, Green.
  Tray: Color submenu (radio).
- **Background:** `assets/background.jpg` (also accepts `background.png`), resized to 480x320 if needed.
  If missing, a built-in blue water gradient with a sandy bottom. Tray: "Reload background" (no restart needed).
- **Tray menu:** Inflate/Deflate, Feed, Blow bubbles, -, Auto-puff >, Color >, Brightness > (10/25/50 %),
  Reload background, -, Quit (turns screen off). Same icon style as miniDisplay, but a little puffer.
- **Settings:** `settings.json` next to `run.py` (com_port, brightness, auto_puff, color, pixel_shift_minutes),
  defaults + validation like miniDisplay. Kept out of git.
- **Burn-in guard:** background stays still for hours, so keep miniDisplay's pixel shift (every 10 min, +/-2 px).
- **COM7 busy (miniDisplay still running):** log a clear "COM7 busy - quit miniDisplay first" and keep retrying every 5 s.
- **Start:** `..\..\.venv\Scripts\python.exe run.py` from the code folder, plus a `launch.pyw` desktop-shortcut
  launcher (pythonw, no window). No scheduled task needed since no admin.
- **Log:** `logs\minipuffer.log`.
- **Repo files:** README-style doc in starter-prompt style (`minipuffer.md` in the project folder, for Wiki.js),
  `requirements.txt`, `.gitignore`, `.github/dependabot.yml` (match miniDisplay AppSec).
- **Self-tests:** `python -m app.<module>` per module like miniDisplay; a preview mode that renders frames to
  `..\working\preview_*.png` / a GIF without the screen, so the look can be checked before touching COM7.

## Left to the builder
- Exact speeds, timings, bob height, flake/bubble counts within the ranges above (tune by eye).
- Exact palette values for the color presets.
