# -*- mode: python ; coding: utf-8 -*-
#
# miniPuffer - PyInstaller build recipe (one-folder, no console window)
#
# Build, from the repo folder (C:\01apps\miniDisplay\minipuffer\minipuffer):
#     ..\..\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean minipuffer.spec
#
# Output: dist\miniPuffer\
#     miniPuffer.exe
#     _internal\          Python + packages (don't touch)
#     assets\             fish sprites, tray icon, background.jpg  (copied next to the .exe on purpose:
#     bkgd-images\        sample backgrounds                        users can swap backgrounds here)
#     LICENSE.txt, THIRD-PARTY-LICENSES\
#
# settings.json and logs\ are NOT shipped: the app creates them next to the .exe on first run.

import shutil
from pathlib import Path

ROOT = Path(SPECPATH)
VENDOR = ROOT / "vendor" / "turing"

a = Analysis(
    [str(ROOT / "run.py")],
    pathex=[str(ROOT), str(VENDOR)],          # VENDOR: so the driver's "library" package is found and bundled
    binaries=[],
    datas=[],
    hiddenimports=[
        "library.lcd.lcd_comm_rev_a",         # imported inside a function in app/display.py, so list it here
        "library.log",
        "pystray._win32",                     # pystray picks its backend at runtime
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "unittest", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="miniPuffer",
    icon=str(ROOT / "assets" / "minipuffer.ico"),
    console=False,                            # tray app: no window (messages go to logs\minipuffer.log)
    upx=False,                                # UPX-packed exes trigger more antivirus false alarms
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="miniPuffer")

# --- files that live next to miniPuffer.exe (not inside _internal) ---
DIST = Path(DISTPATH) / "miniPuffer"
for folder in ("assets", "bkgd-images"):
    shutil.copytree(ROOT / folder, DIST / folder, dirs_exist_ok=True)
shutil.copy2(ROOT / "LICENSE", DIST / "LICENSE.txt")
third = DIST / "THIRD-PARTY-LICENSES"
third.mkdir(exist_ok=True)
shutil.copy2(VENDOR / "LICENSE", third / "turing-smart-screen-python-GPL-3.0.txt")
shutil.copy2(VENDOR / "README.txt", third / "turing-smart-screen-python-SOURCE.txt")
