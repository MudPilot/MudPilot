"""Soak hunt (2026-12-01): things that only ever grew over a long run (characters run 16-44 h between restarts).
- the Log pane (and the docked Conversations pane) kept every line: now the last LOG_PANE_KEEP lines, trimmed in
  chunks; not while you're scrolled back (up to 3x)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

import tkinter as tk
from mudpilot.app import trim_lines, LOG_PANE_KEEP
try:
    root = tk.Tk(); root.withdraw()
except tk.TclError as ex:
    root = None
    print(f"(no display: {ex}) — Tk part skipped")
if root is not None:
    t = tk.Text(root)
    n_lines = lambda: int(t.index("end-1c").split(".")[0]) - 1
    keep = 100
    for i in range(119):
        t.insert("end", f"line {i}\n")
        check("under keep+20%: nothing dropped", trim_lines(t, keep) == 0) if i == 118 else trim_lines(t, keep)
    for i in range(119, 400):
        t.insert("end", f"line {i}\n")
        trim_lines(t, keep)
    check(f"following: stays within keep..keep+20% ({n_lines()})", keep - 1 <= n_lines() <= keep + keep // 5)
    check("newest line kept", t.get("end-2l", "end-1c").strip() == "line 399")
    check("oldest lines gone", "line 0\n" not in t.get("1.0", "end"))
    for i in range(400, 550):
        t.insert("end", f"line {i}\n")
        trim_lines(t, keep, follow=False)
    check(f"scrolled back: not trimmed under you yet ({n_lines()})", n_lines() > keep * 2)
    for i in range(550, 1200):
        t.insert("end", f"line {i}\n")
        trim_lines(t, keep, follow=False)
    check(f"scrolled back: still capped at 3x ({n_lines()})", n_lines() <= keep * 3 + 1)
    check("the real cap is generous (a day of the busiest log)", LOG_PANE_KEEP >= 10000)
    root.destroy()
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
