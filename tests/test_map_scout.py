"""Mini map right-click scouting (Dan, 11-27): a missed square keeps the view; ⌖ Current room / your room / moving
brings it back."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
import tkinter as tk
from types import SimpleNamespace as NS
from mudpilot import config
from mudpilot.session import Session
from mudpilot.mapview import MapView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None
s = Session(st); s._no_log_file = True
check("world loaded", s.world.loaded)
here = next(r for r, room in s.world.rooms.items() if len(room.exits) >= 3)
s.state.candidates = [here]
root = tk.Tk(); root.geometry("600x500")
m = MapView(root, s); m.pack(fill="both", expand=True)
root.update(); m.redraw(); root.update()
far = next(r for r in m._pos if r != here)
W, H = m.winfo_width(), m.winfo_height()
def xy(room):
    gx, gy = m._pos[room]; return W / 2 + gx * m.CELL, H / 2 + gy * m.CELL
x, y = xy(far)
m._scout(NS(x=x, y=y)); root.update()
check("right-click a room scouts there", m.scout and m.scout[0] == far)
m._scout(NS(x=3, y=H / 2)); root.update()          # empty edge: no room
check("missed square keeps the scouted view", m.scout and m.scout[0] == far)
check("Current room button drawn", m.find_withtag("mebtn"))
m.back_to_me(); root.update()
check("Current room button goes back", m.scout is None and not m.find_withtag("mebtn"))
m._scout(NS(x=x, y=y)); s.state.candidates = [far]; m.redraw()
check("moving brings it back to you", m.scout is None)
root.destroy()
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
