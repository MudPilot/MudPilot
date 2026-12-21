"""Dan, 2026-12-07: a Run button — pick a room like Goto and run there (MegaMUD's Run): Combat on Run for the trip,
back the way it was after. Also the Goto picker's Go / Run buttons."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.app import App
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

class Bot: walking = False; _planning = False
class St: room = None
class S: pass
class Root:
    def __init__(self): self.q = []
    def after(self, ms, fn): self.q.append(fn)
class Fake:
    def __init__(self, mode):
        self.mode, self.log, self.gone = mode, [], []
        self.root = Root(); self.s = S(); self.s.bot = Bot(); self.s.state = St()
    def combat_mode(self): return self.mode
    def set_combat_mode(self, m, why=""): self.log.append((m, why)); self.mode = m
    def goto_room(self, key): self.gone.append(key); self.s.bot.walking = True
for name in ("run_to_room", "_run_trip_watch"):
    setattr(Fake, name, getattr(App, name))

a = Fake("fight")
a.run_to_room((16, 417))
check(f"Run: Combat set to Run, Go to started ({a.log}, {a.gone})", a.mode == "run" and a.gone == [(16, 417)])
a._run_trip["t"] -= 10
a.root.q.pop(0)()
check("still walking: stays on Run", a.mode == "run" and a.root.q)
a.s.bot.walking = False; a.s.state.room = (16, 417)
a.root.q.pop(0)()
check(f"arrived: back to Fight ({a.log[-1]})", a.mode == "fight" and "arrived" in a.log[-1][1] and not a._run_trip)

a = Fake("sneak")
a.run_to_room((1, 1)); a._run_trip["t"] -= 10
a.mode = "fight"                       # you switched Combat yourself on the way
a.root.q.pop(0)()
check("you changed Combat on the way: yours stands", a.mode == "fight" and not a._run_trip)

a = Fake("run")
a.run_to_room((1, 1)); a._run_trip["t"] -= 10; a.s.bot.walking = False
a.root.q.pop(0)()
check(f"already on Run: nothing to put back ({a.log})", a.mode == "run" and not a.log)

a = Fake("sneak")
a.run_to_room((1, 1)); a.s.bot.walking = False      # refused / stopped at once
a._run_trip["t"] -= 10
a.root.q.pop(0)()
check(f"couldn't go / stopped: back to Sneak by ({a.log[-1]})", a.mode == "sneak" and "trip over" in a.log[-1][1])

a = Fake("fight")
a.run_to_room((2, 2), "sneak"); a._run_trip["t"] -= 10
check(f"Sneak: Combat on Sneak by for the trip ({a.mode})", a.mode == "sneak")
a.s.bot.walking = False; a.s.state.room = (2, 2)
a.root.q.pop(0)()
check(f"Sneak arrived: back to Fight ({a.log[-1]})", a.mode == "fight" and a.log[-1][1] == "Sneak arrived")

# a player's report 12-21: Run to a room, then a Loop picked on the way — the loop's long Go to kept the Run trip
# 'going', Combat stayed off and the party stood being hit. Another Go to of yours ends the Run trip
a = Fake("fight")
a.run_to_room((1, 2327)); a._run_trip["t"] -= 10
a.root.q.pop(0)()
check("Run trip walking: still on Run", a.mode == "run")
a.s.bot._goto_by_user = ((1, 1450), time.time())    # you picked a Loop: its Go to to the loop's start
a.root.q.pop(0)()
check(f"your next Go to ends the Run trip: Combat back to Fight ({a.log[-1]})", a.mode == "fight" and not a._run_trip)
a = Fake("fight")
a.run_to_room((1, 2327)); a._run_trip["t"] -= 10
a.s.bot._goto_by_user = ((1, 2327), time.time())    # the Run's own Go to
a.root.q.pop(0)()
check("the Run's own Go to doesn't end it", a.mode == "run" and a._run_trip)

# the picker: both modes build, Run mode's first button is Run
import tkinter as tk
from tkinter import ttk
from mudpilot.session import Session
from mudpilot import gotodlg
st = config.Settings(); st.save = lambda: None
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
root = tk.Tk(); root.withdraw()
class AppStub: pass
ap = AppStub(); ap.root = root; ap.s = s
picked = []
ap.goto_room = lambda k: picked.append(("go", k)); ap.run_to_room = lambda k, how="run": picked.append((how, k))
def buttons(w):
    out = []
    for c in w.winfo_children():
        if isinstance(c, ttk.Button): out.append(c.cget("text"))
        out += buttons(c)
    return out
# (Dan 12-14: one Goto button — the picker has Walk / Run / Sneak by; it remembers the last one)
for mode, how in (("goto", "walk"), ("run", "run"), ("sneak", "sneak")):
    p = gotodlg.Picker(ap, mode)
    bs = buttons(p)
    check(f"{mode} picker: one Go button ({bs[:2]})", bs[:1] == ["Go"] and "Run" not in bs and "Sneak" not in bs)
    check(f"{mode} picker title: {p.title()}", p.title().startswith("Goto"))
    check(f"{mode}: How starts on {how} ({p._how.get()})", p._how.get() == how)
    p._items = {"x": ("room", (16, 417))}
    p.tree.insert("", "end", iid="x", text="Market Street")
    p.tree.selection_set("x")
    picked.clear(); p.go(run=p._how_now())
    check(f"{mode} picker sends it the right way ({picked})", picked == [("go" if mode == "goto" else mode, (16, 417))])
    p.destroy()
ap._goto_how = False
p = gotodlg.Picker(ap, "goto"); p._how.set("sneak"); p._how_now(); p.destroy()
p = gotodlg.Picker(ap, "goto")
check(f"the next Goto remembers Sneak by ({p._how.get()})", p._how.get() == "sneak")
p.destroy()
root.destroy()
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
