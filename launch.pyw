"""
miniPuffer - desktop shortcut launcher (no window)

Starts run.py with the venv's pythonw.exe (no console). Messages go to logs\\minipuffer.log.
If miniPuffer is already running, the new copy exits quietly (single instance).
"""

import ctypes
import subprocess
from pathlib import Path

CODE_DIR = Path(__file__).resolve().parent
PYTHONW = CODE_DIR.parents[1] / ".venv" / "Scripts" / "pythonw.exe"   # C:\01apps\miniDisplay\.venv
CREATE_NO_WINDOW = 0x08000000

try:
    subprocess.Popen([str(PYTHONW), str(CODE_DIR / "run.py")], cwd=str(CODE_DIR), creationflags=CREATE_NO_WINDOW)
except OSError as e:
    ctypes.windll.user32.MessageBoxW(None, f"Could not start miniPuffer.\n\n{PYTHONW}\n{e}", "miniPuffer", 0x10)
