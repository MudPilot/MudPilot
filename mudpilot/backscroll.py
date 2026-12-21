"""The game screen's back-scroll kept across restarts, updates and reboots (Dan, 2026-12-10: "Can we have back scroll
persist across reboots and updates").

Every game line that goes on the screen is kept here too (text + colour tag), up to the Back-scroll setting, and
written to data\\backscroll.json when MudPilot closes and every 30 s while new lines come in (a power cut or a crash
loses at most that much). On start-up the saved lines go back on the screen, above a divider, before
anything new. Your password never goes into the file — a line holding it is left out.
"""
from __future__ import annotations

import json
import os
import sys
import time

from . import config

SAVE_EVERY = 30
MAX_KEEP = 20000        # a 1,000,000-line back-scroll setting doesn't make a 100 MB file


def path() -> str:
    return os.path.join(config.DATA_DIR, "backscroll.json")


class BackScroll:
    def __init__(self, secrets=lambda: ()):
        self.lines: list = []            # [[text, tag], ...] per line
        self.keep = 5000
        self.dirty = False
        self.saved_at = time.time()
        self.secrets = secrets           # () -> strings never to write (the password)

    def add(self, segs, keep):
        self.keep = min(max(int(keep or 5000), 500), MAX_KEEP)
        # (ram 12-20) a line is a tuple of (text, tag) tuples with the tag interned: ~half the memory of
        # [[text, tag], ...] lists at 20,000+ lines; json writes tuples as the same lists
        self.lines.append(tuple((t, sys.intern(st.tag)) for t, st in segs if t))
        if len(self.lines) > self.keep + self.keep // 5:
            del self.lines[:len(self.lines) - self.keep]
        self.dirty = True
        if time.time() - self.saved_at >= SAVE_EVERY:
            self.save()

    def _clean(self):
        bad = [s.lower() for s in (self.secrets() or ()) if s and len(s) >= 3]
        out = []
        for ln in self.lines[-self.keep:]:
            low = "".join(t for t, _g in ln).lower()
            if bad and any(b in low for b in bad):
                continue
            out.append(ln)
        return out

    def save(self):
        self.saved_at = time.time()
        if not self.dirty:
            return
        p = path()
        try:
            with open(p + ".tmp", "w", encoding="utf-8") as f:
                json.dump({"t": time.time(), "lines": self._clean()}, f, separators=(",", ":"))
            os.replace(p + ".tmp", p)
            self.dirty = False
        except OSError:
            pass

    @staticmethod
    def pack(lines) -> list:
        """Loaded [[text, tag], ...] lines in the compact in-memory form add() keeps."""
        out = []
        for ln in lines:
            out.append(tuple((str(seg[0]), sys.intern(str(seg[1]))) for seg in ln
                             if isinstance(seg, (list, tuple)) and len(seg) == 2))
        return out

    @staticmethod
    def load():
        """(saved time, [[ [text, tag], ...], ...]) or (0, [])."""
        try:
            with open(path(), encoding="utf-8") as f:
                d = json.load(f)
            lines = d.get("lines") if isinstance(d, dict) else None
            if isinstance(lines, list):
                return float(d.get("t") or 0), [ln for ln in lines if isinstance(ln, list)]
        except (OSError, ValueError, TypeError):
            pass
        return 0, []
