"""12-25 (Dan): Tank's Quest guide, Good quest with the flag not read ('?'), said the next step was "kill the dark
phoenix" — the first step needing a higher level, near the end. An unread flag shows the quest's first step, marked."""
import os, sys
from types import SimpleNamespace
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.environ["MUDPILOT_NO_RECORD"] = "1"
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
import tkinter as tk
from mudpilot.worlddb import WorldDB
from mudpilot import panes2
w = WorldDB(os.path.join(HERE, "mudpilot", "bundled", "Stock.db"))
w.char = {"class": None, "race": None}
def make_state(rows):
    return SimpleNamespace(abil_rows=rows, abil_names={}, level=30, alignment="Good", race="", char_class="")
cfg = SimpleNamespace(known_abils={}, char_level=30)
s = SimpleNamespace(world=w, state=make_state({}), settings=cfg, route_char=lambda: None,
                    questrun=SimpleNamespace(status_text=lambda: "", run=None))
root = tk.Tk(); root.withdraw()
pane = panes2.QuestGuidePane(root, SimpleNamespace(s=s))
pane.hide_done.set(False)
pane.fill()
vals = pane.qt.item("126", "values") if pane.qt.exists("126") else None
print("   ", vals)
check("Good quest listed", vals is not None)
check(f"unread: not the dark phoenix ({vals and vals[3]})", vals and "phoenix" not in vals[3].lower())
check("…the first step, marked as not read", vals and "flag not read yet" in vals[3] and "wounded messenger" in vals[3])
s.state = make_state({("granted", 126): (2, 0)})
pane.fill()
vals = pane.qt.item("126", "values")
check(f"flag read (2): the real next step ({vals[3]})", "flag not read" not in vals[3] and "phoenix" not in vals[3].lower())
root.destroy()
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
