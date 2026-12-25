"""Revolution's screen (Dan, 2026-11-03): the Bosses tab showed the list and one row of buttons — the rest of the
buttons and the 'Track a boss' box were pushed off the bottom/side. Built small, everything still has to be on show."""
import os, sys, tkinter as tk
from tkinter import ttk
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot import config, app as A
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
root = tk.Tk()
o = A.App.__new__(A.App)
o.root, o.s = root, s
o._vars = {}
for size in ((540, 430), (430, 380), (900, 700)):
    host = ttk.Frame(root, width=size[0], height=size[1])
    host.pack_propagate(False)
    host.place(x=0, y=0, width=size[0], height=size[1])
    root.geometry(f"{size[0]}x{size[1]}")
    tab = o._boss_tab(host)
    tab.pack(fill="both", expand=True)
    root.update()
    def visible(w):
        x, y = w.winfo_rootx() - host.winfo_rootx(), w.winfo_rooty() - host.winfo_rooty()
        return w.winfo_ismapped() and x >= 0 and y >= 0 and x + w.winfo_width() <= size[0] + 1 \
            and y + w.winfo_height() <= size[1] + 1
    btns = []
    def walk(w):
        for c in w.winfo_children():
            if isinstance(c, (ttk.Button, ttk.Entry, ttk.Checkbutton)):
                btns.append(c)
            walk(c)
    walk(tab)
    names = {(b.cget("text") if isinstance(b, (ttk.Button, ttk.Checkbutton)) else "entry") for b in btns}
    # (Dan, 12-21: the settings sit behind 'Boss settings ▸', closed at first — they don't count here)
    btns = [b for b in btns if b.winfo_manager() and b.master.winfo_manager() and
            (b.master.master is None or b.master.master.winfo_manager() or b.master.master is root)]
    btns = [b for b in btns if b.winfo_ismapped() or not isinstance(b, ttk.Checkbutton)]
    hidden = [(b.cget("text") if isinstance(b, (ttk.Button, ttk.Checkbutton)) else "entry") for b in btns if not visible(b)]
    check(f"{size[0]}x{size[1]}: every button and the Track box on show ({len(btns)}; hidden: {hidden})",
          not hidden and {"Hunt now", "Go to spawn", "Killed now", "Seen alive", "⤢ Full view"} <= names)
    tw = sum(o.boss_tree.column(c, "width") for c in ("#0",) + tuple(o.boss_tree["columns"]))
    check(f"{size[0]}x{size[1]}: the simple list's columns fit without dragging ({tw}px in {o.boss_tree.winfo_width()}px)",
          tw <= o.boss_tree.winfo_width() + 2 or size[0] < 500)
    h_closed = o.boss_tree.winfo_height()
    check(f"{size[0]}x{size[1]}: settings closed at first", not any(isinstance(c, ttk.Checkbutton) and c.winfo_ismapped()
                                                                    for c in [x for x in btns]) and
          any(isinstance(c, ttk.Button) and c.cget("text").startswith("Boss settings") for c in btns))
    o._boss_settings_toggle(); root.update()
    cks = []
    def walk2(w):
        for c in w.winfo_children():
            if isinstance(c, ttk.Checkbutton): cks.append(c)
            walk2(c)
    walk2(tab)
    check(f"{size[0]}x{size[1]}: Boss settings ▸ shows them ({sum(c.winfo_ismapped() for c in cks)} boxes), "
          f"list {h_closed}px closed → {o.boss_tree.winfo_height()}px open",
          cks and all(c.winfo_ismapped() for c in cks) and h_closed >= o.boss_tree.winfo_height())
    o._boss_settings_toggle(); root.update()
    check(f"{size[0]}x{size[1]}: …and hides them again", not any(c.winfo_ismapped() for c in cks))
    host.destroy()
# the full view: every column, every editing button and the Add box (Dan 12-24)
host = ttk.Frame(root); host.place(x=0, y=0, width=600, height=400)
o._boss_tab(host).pack(fill="both", expand=True)
o.open_boss_details(); root.update()
fw = []
def walk3(w):
    for c in w.winfo_children():
        if isinstance(c, ttk.Button): fw.append(c.cget("text"))
        walk3(c)
walk3(o._boss_details)
check(f"full view has the editing buttons + Add ({fw})", {"Remove", "Respawn time…", "Set kill time…", "Add"} <= set(fw))
check("full view has every column", len(o.boss_tree_full["columns"]) == 10)
# Dan 12-24: '12-24 6pm', '47h', 'UP', '✓ home' / '✗ gone'
import time as _t
t0 = _t.mktime((2026, 12, 24, 18, 0, 0, 0, 0, -1))
check(f"killed as '12-24 6pm' ({A.App._boss_when(t0)})", A.App._boss_when(t0) == "12-24 6pm")
check(f"up in ({A.App._boss_upin(47 * 3600 - 100, 'dead')}, {A.App._boss_upin(35 * 60, 'dead')}, "
      f"{A.App._boss_upin(-60, 'up')}, {A.App._boss_upin(-4 * 3600, 'up')})",
      A.App._boss_upin(47 * 3600 - 100, "dead") == "47h" and A.App._boss_upin(35 * 60, "dead") == "35m"
      and A.App._boss_upin(-60, "up") == "UP" and A.App._boss_upin(-4 * 3600, "up") == "UP 4h")
mon = next(iter(s.world.monsters.values()))
rec = s.bosses.rec(mon)
rec["last_hunt"] = {"t": _t.time() - 50, "end": _t.time() - 40, "result": "wasn't in any of its 3 lairs (someone got it first?)"}
check(f"went and it wasn't there: '{o._boss_trip(mon['num'])}'", o._boss_trip(mon["num"]) == "✗ gone")
rec["last_kill"] = _t.time() - 10
check(f"killed since: '{o._boss_trip(mon['num'])}'", o._boss_trip(mon["num"]) == "✓ home")
root.destroy()
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
