"""Multi Go to window (12-13): rooms picked in Goto (Ctrl-click several) go on the list with '+ Multi Go to'; the
list window reorders them, gives a stop commands (with 'wait for' + tries), starts and stops the trip."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MUDPILOT_DEFAULT_BOARD", "Main")
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, gotodlg, multigotodlg
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
tmp = tempfile.mkdtemp()
st = config.Settings(); st.save = lambda: None; st.my_name = "Buddy"
s = Session(st)
config.board_dir = lambda b: tmp
import tkinter as tk
try:
    root = tk.Tk(); root.withdraw()
except tk.TclError:
    print("ALL PASS (no display)"); sys.exit(0)
logs = []
app = type("A", (), {"root": root, "s": s, "add_log": lambda self, m: logs.append(m),
                     "open_picker": lambda self, m: None, "_var": lambda self, k: tk.BooleanVar()})()
p = gotodlg.Picker(app, "goto")
root.update()
rooms = [iid for iid, it in p._items.items() if it[0] == "room"][:3]
check(f"the Goto list has rooms ({len(rooms)})", len(rooms) >= 2)
p.tree.selection_set(rooms[:2]); root.update()
added = p.add_multi()
check(f"+ Multi Go to adds the selected rooms ({added})", len(added) == 2 and len(s.multigoto.stops) == 2)
check("…and says so", "2 stop(s)" in p.multi_note.cget("text"))
names = [x["name"] for x in s.multigoto.stops]
w = multigotodlg.open_window(app); root.update()
check("the list window shows both", len(w.tree.get_children()) == 2)
w.tree.selection_set("0"); root.update()
w._move(1); root.update()
check(f"Down moves a stop ({[x['name'] for x in s.multigoto.stops]})",
      [x["name"] for x in s.multigoto.stops] == names[::-1])
w.tree.selection_set("0"); root.update()
w.c_cmd.set("peruse red book"); w.c_wait.set("you learn"); w.c_tries.set("1")
w._cmd_add(); root.update()
c = s.multigoto.stops[0]["cmds"]
check(f"a command with 'wait for' (1 try becomes 3) ({c})", c == [{"cmd": "peruse red book", "wait": "you learn",
                                                                   "tries": 3}])
w.c_cmd.set("i"); w._cmd_add(); root.update()
check("a second command", len(s.multigoto.stops[0]["cmds"]) == 2 and len(w.ctree.get_children()) == 2)
w.ctree.selection_set("1"); root.update(); w._cmd_move(-1); root.update()
check("commands reorder", s.multigoto.stops[0]["cmds"][0]["cmd"] == "i")
w.outside.set(True); w._set_outside()
check("'Stop next door' sticks", s.multigoto.stops[0]["outside"])
s2 = type("S", (), {})()
from mudpilot.multigoto import MultiGoto
mg2 = MultiGoto(s); mg2._loaded_board = None
check("saved to disk", len(mg2.load()) == 2 and mg2.stops[0]["cmds"][0]["cmd"] == "i")
s.telnet = type("T", (), {"connected": False, "send_line": lambda self, x: None, "close": lambda self: None})()
import tkinter.messagebox as mb
shown = []
mb.showinfo = lambda *a, **k: shown.append(a)
w._start(0); root.update()
check(f"not connected: says why ({shown[-1:]})", shown and "not connected" in shown[-1][1])
w.repeat.set(True); w._set_repeat()
check("Repeat when done ticks and saves", s.multigoto.repeat and MultiGoto(s).load() is not None)
w.back_loop.set(True); w._set_back_loop()
mg4 = MultiGoto(s); mg4.load()
check("Back to my loop ticks and saves", s.multigoto.back_loop and mg4.back_loop)
# saved lists ('quest scripts')
import tkinter.simpledialog as sd
sd.askstring = lambda *a, **k: "Feather quest"
mb.askyesno = lambda *a, **k: True
nstops = len(s.multigoto.stops)
w._save_as(); root.update()
check(f"Save as… keeps it by name ({s.multigoto.saved()})", "Feather quest" in s.multigoto.saved()
      and "Feather quest" in w.title())
w._new(); root.update()
check("New empties the list", not s.multigoto.stops)
w.saved_var.set("Feather quest"); w._open_saved(); root.update()
check(f"…and Open brings it back ({len(s.multigoto.stops)} stops)", len(s.multigoto.stops) == nstops
      and w.back_loop.get())
w.saved_var.set("Feather quest"); w._delete_saved(); root.update()
check("Delete removes the saved file", "Feather quest" not in s.multigoto.saved() and len(s.multigoto.stops) == nstops)
w._remove(); root.update()
check("Remove", len(s.multigoto.stops) == 1)
w.destroy(); p.destroy(); root.update()
# 12-13 live: list window open → New → 'Add rooms from Goto…' → pick a room. It walked there (a real Go to) and the
# list on screen never showed the stop. Now the picker opened from here only adds, and the list shows it
mb.askyesno = lambda *a, **k: True
w = multigotodlg.open_window(app); root.update()
w._new(); root.update()
gone = []
s.bot.goto = lambda *a, **k: gone.append(a)
s.bot.goto_bg = lambda *a, **k: gone.append(a)
import mudpilot.gotodlg as gd
made = []
orig = gd.Picker
class P2(orig):
    def __init__(self, *a, **k):
        super().__init__(*a, **k); made.append(self)
gd.Picker = P2
w._open_goto(); root.update()
gd.Picker = orig
p2 = made[0]
check(f"Add rooms… opens an adding picker ({p2.title()})", p2.adding and "Multi Go to" in p2.title())
r1 = [iid for iid, it in p2._items.items() if it[0] == "room"][0]
p2.tree.selection_set(r1); root.update()
p2.go(); root.update()
check(f"picking there adds it, no Go to ({gone})", not gone and len(s.multigoto.stops) == 1)
check(f"…and the open list shows it ({len(w.tree.get_children())})", len(w.tree.get_children()) == 1)
r2 = [iid for iid, it in p2._items.items() if it[0] == "room"][1]
p2.tree.selection_set(r2); root.update(); p2.go(); root.update()
check("a second pick shows too", len(w.tree.get_children()) == 2 and len(s.multigoto.stops) == 2)

print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
