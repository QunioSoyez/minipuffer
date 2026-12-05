"""
miniPuffer - is the screen frozen?

The Rev A screen's own chip sometimes hangs (it drops its CTS/DSR "ready" signals and
ignores everything, even the reset command). Only unplugging it fixes that: restarting
the app or a Windows USB device restart does not (tested 2026-12-02).

A stall while running can be a one-off, so we only call the screen frozen when the
reset that follows a stall also stalls. run.py tells the user (tray notification)
once when it freezes, and once when it comes back after a replug.
"""

from app.display import ScreenStalled


class ScreenStatus:
    def __init__(self):
        self.frozen = False

    def error(self, exc, during_open):
        """Record a screen error. Returns "frozen" the first time the screen is found frozen."""
        if during_open and isinstance(exc, ScreenStalled) and not self.frozen:
            self.frozen = True
            return "frozen"
        return None

    def ready(self):
        """Screen opened fine. Returns "recovered" if it was frozen."""
        if self.frozen:
            self.frozen = False
            return "recovered"
        return None
