# MiniPuffer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A tray-controlled aquarium app that animates a pixel puffer fish on the Turmo 480x320 USB screen.

**Architecture:** Pure-Python simulation (`scene`) steps fish/flakes/bubbles; `render` composes a 480x320 canvas and returns only changed rectangles; `display` (copied from miniDisplay, stall guard kept) sends them over COM7. Tray on the main thread, render loop in a worker thread that owns the port.

**Tech Stack:** Python 3.14, Pillow, pyserial, pystray, pywin32, upstream turing-smart-screen-python (Rev A driver), stdlib `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-01-minipuffer-design.md`

## Global Constraints
- Code folder: `C:\01apps\miniDisplay\minipuffer\minipuffer\` (repo root). Venv: `C:\01apps\miniDisplay\.venv` (= `..\..\.venv` from the code folder). Upstream: `..\..\turing-smart-screen-python`, never modified.
- miniDisplay is never modified.
- Screen 480x320 landscape, Rev A, default `COM7`. Brightness choices 10/25/50, max 50, default 25.
- No admin needed. No new pip packages beyond what miniDisplay's venv has.
- Michael commits/pushes. "Commit" steps = Claude suggests a commit message only.
- Tests: `..\..\.venv\Scripts\python.exe -m unittest discover -s tests -v` from the code folder (no pytest).
- Sprites scaled 2x nearest-neighbor. Target 10 fps. Full frame if changed area > 40 % of screen.
- Settings in `settings.json` (git-ignored), log in `logs\minipuffer.log`.

## Review Focus
1. Odd background files (1920x1080 JPG, PNG with alpha, corrupt/empty file) -> resized/converted, or fallback gradient, never a crash. (Task 4)
2. Feed / Blow bubbles clicked many times fast -> capped (max 30 flakes, 40 bubbles), frame rate holds. (Task 3)
3. Inflating while near an edge -> fish position clamped so the bigger sprite stays fully on screen. (Task 3)
4. COM7 held by miniDisplay or screen unplugged -> clear log line, retry every 5 s, tray stays usable. (Task 6)
5. Hand-edited `settings.json` with bad values (`"color": "purple"`, brightness 900, broken JSON) -> defaults, no crash. (Task 1)

## File Structure
| File | Responsibility |
|---|---|
| `app/config.py` | defaults, load/save/validate `settings.json` |
| `app/sprites.py` | load fish PNGs, 2x scale, palette recolor, flip; `FishSprites` |
| `app/scene.py` | simulation only (no Pillow drawing): `Fish`, `Flake`, `Bubble`, `Scene` |
| `app/render.py` | background load/fallback, canvas compose, dirty rects |
| `app/display.py` | screen wrapper copied from miniDisplay + `send(rects)` |
| `app/tray.py` | tray menu |
| `run.py`, `launch.pyw` | entry point (worker loop + tray), windowless launcher |
| `tools/make_sprites.py` | one-off: cut sprites from `..\minipuffer-draft1.jpg` |
| `tools/preview.py` | render N seconds to `..\working\preview.gif` without the screen |
| `assets/` | `fish_0.png`..`fish_3.png` (0 = deflated, 3 = inflated), `minipuffer.ico`, optional `background.jpg` |
| `tests/` | `test_config.py`, `test_sprites.py`, `test_scene.py`, `test_render.py` |
| `minipuffer.md` (project folder `C:\01apps\miniDisplay\minipuffer\`), `requirements.txt`, `.gitignore`, `.github/dependabot.yml` | docs / repo hygiene |

---

### Task 1: Settings

**Files:** Create `app/__init__.py`, `app/config.py`, `tests/__init__.py`, `tests/test_config.py`, `.gitignore` (`settings.json`, `logs/`, `__pycache__/`, `working/`).

**Interfaces:**
- Produces: `DEFAULTS: dict`, `COLORS = ("gold", "blue", "pink", "green")`, `AUTO_PUFF = {"off": None, "sometimes": (180, 480), "often": (60, 180)}` (seconds between puffs), `load(path=SETTINGS_FILE) -> dict`, `save(settings, path=SETTINGS_FILE) -> None`.
- DEFAULTS: `com_port "COM7"`, `brightness 25`, `auto_puff "sometimes"`, `color "gold"`, `pixel_shift_minutes 10`.

- [ ] **Step 1: Write failing tests** in `tests/test_config.py`:
  `test_missing_file_gives_defaults`, `test_roundtrip_save_load`, `test_bad_values_fall_back` (color "purple" -> "gold", auto_puff "always" -> "sometimes", brightness 900 -> 50, brightness "x" -> 25, pixel_shift -5 -> 0), `test_broken_json_gives_defaults`, `test_unknown_keys_ignored`. Use a temp dir path.
- [ ] **Step 2: Run, expect FAIL** (`ModuleNotFoundError: app.config`).
- [ ] **Step 3: Implement `app/config.py`** following miniDisplay's `_merge`/`_validate` pattern; `load` catches `OSError`/`json.JSONDecodeError` and returns defaults.
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Suggest commit:** `feat: settings load/save with validation`

### Task 2: Fish sprites

**Files:** Create `tools/make_sprites.py`, `assets/fish_0.png`..`fish_3.png`, `app/sprites.py`, `tests/test_sprites.py`.

**Interfaces:**
- Produces: `FishSprites(assets_dir: Path, color: str)` with `.frame(level: int, facing_left: bool) -> PIL.Image (RGBA, 2x scale)`, `.size(level) -> (w, h)`, `.mouth(level, facing_left) -> (x, y)` offset of the mouth inside the frame. `LEVELS = 4`.
- `PALETTES: dict[str, dict[tuple, tuple]]` mapping the gold sprite's body/fin/belly RGB to each preset's RGB. Black outline, eye white/black untouched.

- [ ] **Step 1: Build sprites (art step, checked by eye).** `make_sprites.py` crops both fish from the draft, detects the ~8 px pixel grid, samples one color per cell, snaps to a small palette (<= 10 colors), makes the white background transparent, saves native-size `fish_0.png` (deflated, ~52x18) and `fish_3.png` (inflated, ~63x55). Fish faces RIGHT in the files. Hand-draw `fish_1.png` / `fish_2.png` (~1/3 and ~2/3 round) from those two. Stage a 4x contact sheet and look at it; fix stray pixels.
- [ ] **Step 2: Write failing tests:** `test_four_frames_load_and_scale_2x` (size == 2 * native), `test_transparent_background` (corner pixel alpha 0), `test_flip_mirrors` (left frame == ImageOps.mirror(right)), `test_recolor_changes_body_keeps_outline` (blue: some pixel differs from gold; every pure-black pixel unchanged), `test_unknown_color_uses_gold`, `test_mouth_inside_frame` for every level/facing.
- [ ] **Step 3: Run, expect FAIL.**
- [ ] **Step 4: Implement `app/sprites.py`.** Recolor by exact RGB lookup in `PALETTES[color]`; cache all 8 frames at init.
- [ ] **Step 5: Run, expect PASS.**
- [ ] **Step 6: Suggest commit:** `feat: puffer sprites from draft, recolor presets`

### Task 3: Scene simulation

**Files:** Create `app/scene.py`, `tests/test_scene.py`.

**Interfaces:**
- Consumes: sprite sizes via a `sizes: list[(w, h)]` per level (Scene doesn't import Pillow), mouth offsets via `mouth_fn(level, facing_left)`.
- Produces: `Scene(width=480, height=320, sizes, mouth_fn, auto_puff=(180, 480) | None, rng=random.Random())`.
  Methods: `step(dt: float) -> None`, `toggle_puff()`, `feed()`, `blow_bubbles()`, `set_auto_puff(range | None)`.
  State read by render: `scene.fish` (`x, y` top-left floats, `level: int 0..3`, `facing_left: bool`, `puffed: bool`), `scene.flakes: list[Flake(x, y)]` (3x3 px), `scene.bubbles: list[Bubble(x, y, r)]` (r 2..5).
- Values: swim speed ~20 px/s deflated, ~8 px/s puffed; bob +/-3 px over ~3 s; pause 1-4 s at each target; puff transition 0.15 s per level; auto-puff stays puffed 10-20 s; flakes 5-8 per feed, sink ~12 px/s with +/-4 px drift, max 30; bubbles 4-6 per blow, rise ~30 px/s, max 40, removed at y < 0; fish eats a flake when the flake is within 6 px of its mouth.

- [ ] **Step 1: Write failing tests** (seeded rng, step in 0.1 s ticks):
  `test_fish_stays_on_screen_10_minutes` (every tick, full sprite box inside 480x320, all levels),
  `test_fish_moves_slowly` (no tick moves > 3 px),
  `test_toggle_puff_reaches_level_3_then_back_to_0`,
  `test_inflate_at_edge_clamped` (fish at x=470-w0, inflate, box still inside),
  `test_auto_puff_happens_and_ends` (range (5, 5): puffed by t≈6 s, deflated by t≈27 s),
  `test_auto_puff_off_never_puffs` (10 min),
  `test_feed_adds_5_to_8_flakes_at_top`, `test_flakes_capped_at_30` (feed x10),
  `test_fish_eats_all_flakes` (feed, run 120 s, flakes empty),
  `test_feed_while_puffed_deflates_first`,
  `test_flake_rests_on_bottom` (fish far away / paused: flake y stops at height-3),
  `test_bubbles_start_at_mouth_rise_and_vanish`, `test_bubbles_capped_at_40`,
  `test_flip_when_target_on_other_side`.
- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement `app/scene.py`.** Fish behavior is a small state machine: `wander` (pick random target in bounds, ease toward it) -> `pause` -> `wander`; `hungry` overrides wander whenever flakes exist (target = nearest flake to mouth). Clamp after every move and after every level change (grow around the fish center).
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Suggest commit:** `feat: fish, flakes and bubbles simulation`

### Task 4: Rendering + preview

**Files:** Create `app/render.py`, `tools/preview.py`, `tests/test_render.py`.

**Interfaces:**
- Consumes: `Scene`, `FishSprites`.
- Produces: `load_background(assets_dir, size=(480, 320)) -> PIL.Image RGB` (tries `background.jpg`, then `background.png`; any error -> `default_background()`), `default_background(size) -> Image` (blue gradient, sandy bottom ~24 px),
  `Renderer(bg: Image, sprites: FishSprites)` with `.frame(scene) -> list[(Image, x, y)]` — first call / after `invalidate()` returns one full frame at (0, 0); afterwards only changed rects. `.invalidate()`, `.set_background(img)`, `.set_sprites(sprites)`.
  `merge_rects(rects: list[(x0, y0, x1, y1)]) -> list` merges overlapping/touching boxes, clipped to the screen.
- Drawing: bubbles = 1 px light-blue outline circle + white highlight pixel; flakes = 3x3 orange/tan.

- [ ] **Step 1: Write failing tests:** `test_missing_background_uses_default`, `test_big_jpg_resized_to_480x320`, `test_png_with_alpha_ok` (RGB out), `test_corrupt_file_uses_default` (write junk bytes to background.jpg), `test_first_frame_is_full`, `test_idle_frame_after_no_change_is_empty`, `test_moved_fish_rect_covers_old_and_new`, `test_merge_rects_overlap_and_clip`, `test_big_change_sends_full_frame` (invalidate-free scene with > 40 % change -> one 480x320 image).
- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement `app/render.py`.** Keep last frame's boxes per object; dirty = old boxes ∪ new boxes; recompose the canvas once per frame (bg copy + paste), crop merged rects from it.
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Implement `tools/preview.py`** (`--seconds 30 --color gold --feed-at 5 --bubbles-at 12 --puff-at 18`) writing `..\working\preview.gif` at 10 fps.
- [ ] **Step 6: Visual check:** run preview, stage the GIF/frames, look at them: calm movement, clean sprite edges, flakes eaten, bubbles from the mouth, puff pop reads well, all 4 colors. Show Michael the GIF before Task 5.
- [ ] **Step 7: Suggest commit:** `feat: renderer with dirty rects, preview GIF tool`

### Task 5: Screen wrapper

**Files:** Create `app/display.py` (copy of miniDisplay `app/display.py`; adjust `CODE_DIR`/`UPSTREAM` to `..\..\turing-smart-screen-python`; drop gauge code).

**Interfaces:**
- Produces: `Screen(settings)` with `.open()`, `.send(parts: list[(Image, x, y)])`, `.set_brightness(level)`, `.off()`, `.close()`, `.offset -> (dx, dy)` and `.shift_due() -> bool` (pixel-shift: when True, run.py calls `renderer.invalidate()` with the shifted background). `ScreenStalled` kept as-is. `WRITE_TIMEOUT = 5`.

- [ ] **Step 1: Implement** (no unit test: hardware). Self-test `python -m app.display`: opens COM7, draws the default background, slides fish_0 across the screen for 15 s, prints fps.
- [ ] **Step 2: Michael runs the self-test** (miniDisplay quit first) and reports fps + how it looks.
- [ ] **Step 3: Suggest commit:** `feat: screen wrapper with stall guard`

### Task 6: Run loop

**Files:** Create `run.py`.

**Interfaces:**
- Consumes: everything above; tray from Task 7 via `on_action(kind)` with kinds `"puff" | "feed" | "bubbles" | "color" | "auto_puff" | "brightness" | "background"`, `on_quit()`.
- Loop: fixed 0.1 s tick; `scene.step(actual_dt capped at 0.5)`; apply pending actions; `screen.send(renderer.frame(scene))`; sleep the remainder. On any `Exception`/`SystemExit`: if it's `serial.SerialException` with "Access is denied"/"PermissionError" in the message, print `COM7 busy - quit miniDisplay first`; else print traceback. Close, wait 5 s, reopen, `renderer.invalidate()`.
- Single-instance mutex `Global\\minipuffer_single_instance`. Windowless start -> stdout/stderr to `logs\minipuffer.log` (same as miniDisplay). `os.chdir(logs)` for upstream's `log.log`.

- [ ] **Step 1: Implement.** Temporary `--no-tray` flag runs the loop on the main thread with a scripted feed at 5 s, bubbles at 10 s, puff at 15 s.
- [ ] **Step 2: Michael runs `run.py --no-tray`**; then runs it again while miniDisplay is running to confirm the "COM7 busy" log line and retry; then unplugs/replugs the screen to confirm recovery.
- [ ] **Step 3: Suggest commit:** `feat: render loop with retry and busy-port message`

### Task 7: Tray + launcher

**Files:** Create `app/tray.py`, `launch.pyw`, `assets/minipuffer.ico` (generated from `fish_3.png`); modify `run.py` (wire tray, drop `--no-tray` script).

**Interfaces:**
- Produces: `Tray(settings, on_action, on_quit)`, `.run()`, `.stop()`.
- Menu (exact labels): `Inflate` / `Deflate` (one item, label from `scene.fish.puffed` via a callable), `Feed`, `Blow bubbles`, separator, `Auto-puff` > `Off` `Sometimes` `Often` (radio), `Color` > `Gold` `Blue` `Pink` `Green` (radio), `Brightness` > `10%` `25%` `50%` (radio), `Reload background`, separator, `Quit`. Settings changes saved to `settings.json` right away.
- `launch.pyw`: starts `..\..\.venv\Scripts\pythonw.exe run.py` with cwd = code folder, `CREATE_NO_WINDOW`; message box on failure.

- [ ] **Step 1: Implement**; self-test `python -m app.tray` prints each action.
- [ ] **Step 2: Michael runs `run.py`**, tries every menu item, swaps in a `background.jpg` + Reload background, Quit turns the screen off.
- [ ] **Step 3: Suggest commit:** `feat: tray menu and windowless launcher`

### Task 8: Docs + repo hygiene

**Files:** Create `C:\01apps\miniDisplay\minipuffer\minipuffer.md` (starter-prompt style, same sections as miniDisplay's doc: What it is, Hardware, Locations, How to use, Requirements, How it works, Files, Settings, Decisions/findings, Status, Rules), `requirements.txt` (pyserial, Pillow, pystray, pywin32 pinned to miniDisplay's versions), `.github/dependabot.yml` (pip, monthly, minor/patch grouped).

- [ ] **Step 1: Write the files.** Doc records measured fps from Tasks 5-6.
- [ ] **Step 2: Run full test suite, expect all PASS.**
- [ ] **Step 3: Suggest commit + first push** to https://github.com/QunioSoyez/minipuffer (`git init`, `git remote add origin`, branch `main`).
