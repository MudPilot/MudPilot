"""Is this MudPilot the window you're using? (Dan, 12-23: the mini PC runs seven of them and "most of mine dont
minimize they just sit behind the other windows most of the time".) A window in the background still updates its
screen, just less often — the bot itself reads and acts at full speed either way, and route planning isn't touched.

foreground(root) → True when the window in front belongs to this MudPilot (the main window or any of its own:
Settings, a Map window…). Checked at most every CHECK_SECS; anything unexpected counts as in front (never slower
than before by mistake)."""
from __future__ import annotations

import os
import time

CHECK_SECS = 0.5

_cache = {"t": 0.0, "fg": True}


def _win_foreground_pid() -> int | None:
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    h = u.GetForegroundWindow()
    if not h:
        return None                                  # (a lock screen / nothing in front: can't tell)
    pid = wintypes.DWORD()
    u.GetWindowThreadProcessId(h, ctypes.byref(pid))
    return int(pid.value)


def foreground(root, now: float | None = None) -> bool:
    now = time.monotonic() if now is None else now
    if now - _cache["t"] < CHECK_SECS:
        return _cache["fg"]
    _cache["t"] = now
    fg = True
    try:
        if os.name == "nt":
            pid = _win_foreground_pid()
            fg = pid is None or pid == os.getpid()
        else:
            fg = root.focus_displayof() is not None
    except Exception:
        fg = True
    _cache["fg"] = fg
    return fg


def reset():
    """(tests) forget the last answer."""
    _cache.update(t=0.0, fg=True)
