"""Player report, 12-13: Preview route… did nothing on an imported MegaMUD loop (its rooms not on the MME map).
A loop now previews the way to its first room; when its start isn't a map room, a box says why and how to get there."""
import os, sys, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tkinter as tk
from tkinter import messagebox
from mudpilot import config, gotodlg, routepreview
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
w = s.world
h, rooms = next((h, r) for h, r in w.by_hash.items() if len(r) == 1)
root = tk.Tk(); root.withdraw()
opened, boxes = [], []
routepreview.open_preview = lambda a, t, label="", outside=False: opened.append(tuple(t))
messagebox.showinfo = lambda *a, **k: boxes.append(a)


def run(mp):
    opened.clear(); boxes.clear()
    d = types.SimpleNamespace()
    d.tree = types.SimpleNamespace(selection=lambda: ("r1",), item=lambda i, what: "My loop")
    d._items, d.s, d.app = {"r1": ("loop", mp)}, s, None
    d.note = types.SimpleNamespace(configure=lambda **k: None)
    d.destroy, d._first = (lambda: None), (lambda: None)
    d._loop_start = lambda m: gotodlg.Picker._loop_start(d, m)
    gotodlg.Picker.preview(d)


step = types.SimpleNamespace(room=(1, 1), hash="X")
run(types.SimpleNamespace(resolved=True, steps=[step], title="Res", start_label="", start_hash=""))
check(f"resolved loop: previews its first room ({opened})", opened == [(1, 1)] and not boxes)
step = types.SimpleNamespace(room=None, hash=h)
run(types.SimpleNamespace(resolved=False, steps=[step], title="Hash", start_label="", start_hash=h))
check(f"unresolved, start code matches one room: previews it ({opened})", opened == [tuple(rooms[0])])
step = types.SimpleNamespace(room=None, hash="NOPE0000")
run(types.SimpleNamespace(resolved=False, steps=[step], title="Imported", start_label="", start_hash="NOPE0000"))
check(f"start not on the map: a box says why ({boxes and boxes[0][1][:60]})",
      not opened and boxes and "Record Loop" in boxes[0][1])
root.destroy()
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
