"""Player report, 2026-12-13 (0.8.227.121): "preview route button not responding". Goto's '↳ outside <boss>'s room'
rows weren't taken by Preview route… (only plain room rows were): it just set a small note and stayed put. Now it
previews the way to the room next door, and 'Go this way' walks there."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tkinter as tk
from mudpilot import config
from mudpilot.session import Session
from mudpilot import gotodlg, routepreview
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_level = 60
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, w = s.bot, s.world
start, boss = (1, 1), (17, 2435)
s.state.candidates = [start]
out = b.outside_of(boss)
check(f"the room outside {boss} is known ({out})", out and out != boss)

root = tk.Tk(); root.withdraw()
went = []
class App:
    pass
app = App(); app.root, app.s = root, s
app.goto_room = lambda k: went.append(tuple(k))

# the Goto dialog's Preview button on an 'outside' row opens the preview (it used to stop at a note)
opened, notes, closed = [], [], []
class Tree:
    def selection(self): return ("r1",)
    def item(self, iid, what): return "      ↳ outside the banker's room (stop next door)"
class Dlg:
    pass
d = Dlg(); d.tree, d._items, d.app = Tree(), {"r1": ("outside", boss)}, app
d.note = type("N", (), {"configure": lambda self, **k: notes.append(k)})()
d.destroy = lambda: closed.append(1)
d._first = lambda: None
real = routepreview.open_preview
routepreview.open_preview = lambda a, t, label="", outside=False: opened.append((t, label, outside))
gotodlg.Picker.preview(d)
routepreview.open_preview = real
check(f"Preview on an 'outside' row opens the preview ({opened}, notes {notes})",
      opened and opened[0][0] == boss and opened[0][2] is True and not notes and closed)
check("…labelled without the arrow", opened and not opened[0][1].startswith("↳"))

# the preview itself plans to the room next door, and Go this way walks there
p = routepreview.open_preview(app, boss, "outside the banker's room", outside=True)
t0 = time.time()
while time.time() - t0 < 60 and p.route is None and "Couldn't" not in str(p.note.cget("text")):
    root.update(); time.sleep(0.02)
check(f"route worked out ({p.route and len(p.route)} rooms; note: {p.note.cget('text')[:80]})", p.route)
check(f"…to the room outside ({p.target} == {out})", p.target == out)
check("…ending there, not in the boss's room", p.route and tuple(p.route[-1].to) == out)
p.go()
check(f"Go this way walks to the room outside ({went})", went == [out])
# a plain room row is unchanged
p2 = routepreview.open_preview(app, boss, "the banker's room")
t0 = time.time()
while time.time() - t0 < 60 and p2.route is None and "Couldn't" not in str(p2.note.cget("text")):
    root.update(); time.sleep(0.02)
check("a plain room still previews to that room", p2.route and tuple(p2.route[-1].to) == boss and p2.target == boss)
root.destroy()
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
