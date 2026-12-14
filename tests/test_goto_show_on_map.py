"""Dan 12-13: right-click a room in the Go to list → 'Show on map' opens the Map window centred on it (doesn't walk)."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_DATA_DIR"] = tempfile.mkdtemp(prefix="mp_som_"); os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DEFAULT_BOARD", "Main")
from mudpilot import config
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
import tkinter as tk
from mudpilot import app as A, gotodlg
A.App.ask_board_first_run = lambda self: None
A.App.check_updates = lambda self, quiet=True: None
config.Settings.save = lambda self, *a, **k: None
root = tk.Tk(); root.withdraw()
app = A.App(root); root.update()
from mudpilot.worlddb import WorldDB
here_ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if not app.s.world.rooms:                               # (a fresh data folder: give it the bundled map)
    app.s.world = WorldDB(os.path.join(here_, "mudpilot", "bundled", "Paradigm.db"))
w = app.s.world
ks = sorted(w.rooms)
check(f"a map is loaded ({len(ks)} rooms)", len(ks) > 10)
key, key2 = ks[len(ks) // 3], ks[2 * len(ks) // 3]
# the menu item is there for a room row
p = gotodlg.Picker(app, "goto"); root.update()
iid = next((i for i, it in p._items.items() if it and it[0] == "room"), None)
labels = []
real_menu = tk.Menu
class M(real_menu):
    def add_command(self, **kw):
        labels.append(kw.get("label")); return super().add_command(**kw)
    def tk_popup(self, *a): pass
gotodlg.tk.Menu = M
if iid:
    bb = p.tree.bbox(iid)
    if not bb:
        p.tree.see(iid); root.update(); bb = p.tree.bbox(iid)
    ev = type("E", (), {"y": bb[1] + 2 if bb else 0, "x_root": 0, "y_root": 0})()
    p.tree.identify_row = lambda y, _i=iid: _i
    p._menu(ev)
check(f"Go to room right-click has 'Show on map' ({labels})", "Show on map" in labels)
gotodlg.tk.Menu = real_menu
walks = []
app.goto_room = lambda k: walks.append(k)
app.show_on_map(key)
t0 = time.time()
while time.time() - t0 < 1.0:
    root.update(); time.sleep(0.02)
win = app.windows.get("Map")
check("the Map window opened", win is not None and win.winfo_exists())
m = app._map_search.m
check(f"…centred on {key} ({m.scout})", m.scout and tuple(m.scout[0]) == key)
check("…and it didn't walk", not walks)
app.show_on_map(key2)
t0 = time.time()
while time.time() - t0 < 0.6:
    root.update(); time.sleep(0.02)
check(f"again with the window already open: moves to {key2}", tuple(m.scout[0]) == key2)
p.destroy(); root.destroy()
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
