"""The tracker panel right of the game text (Dan, 12-24): only there during a boss sweep or a quest run, lairs ticked
off, quest steps marked; folds to a small button; width kept."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_DATA_DIR"] = tempfile.mkdtemp(prefix="mp_sp_"); os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
import tkinter as tk
from mudpilot import app as A
A.App.ask_board_first_run = lambda self: None
A.App.check_updates = lambda self, quiet=True: None
config.Settings.save = lambda self, *a, **k: None
root = tk.Tk(); root.geometry("1400x800")
app = A.App(root); root.update()
sp = app.side_panel
check("panel built", sp is not None)
sp.refresh(); root.update()
check("nothing going on: not shown", not sp.shown and str(sp.frame) not in [str(x) for x in app.term_pane.panes()])
s = app.s
order = [(3, 586), (3, 588), (3, 611), (3, 590)]
s.bosshunt.active = {"num": 1, "name": "crimson mist", "room": (3, 590), "lairs": 4, "order": order, "sweep": [],
                     "skipped": [(3, 611)], "killed": 0}
sp.refresh(); root.update()
txt = sp.text.get("1.0", "end")
check(f"hunt shown ({txt.splitlines()[:1]})", sp.shown and "HUNTING crimson mist  2/4" in txt)
check("checked lairs ticked, skipped one marked, current one", "✓ 3/586" in txt and "✗ 3/611" in txt and "› 3/590" in txt)
check(f"width from settings ({sp.frame.winfo_width()})", abs(sp.frame.winfo_width() - s.settings.side_panel_width) < 30)
sp.toggle(); sp.refresh(); root.update()
check(f"folded to a strip ({sp.frame.winfo_width()})", sp.frame.winfo_width() < 70 and "2/4" in sp.strip.cget("text"))
sp.toggle(); sp.refresh(); root.update()
check("opened again", sp.frame.winfo_width() > 100)
s.bosshunt.active = None
# a quest run (not connected here: the app's own tick would cancel it)
s.questrun.tick = lambda: None
s.questrun.run = {"ab": 134, "party": False, "phase": "go", "step": None, "who": [], "t": time.time()}
from mudpilot.worlddb import WorldDB
s.world = WorldDB(os.path.join(os.path.dirname(A.__file__), "bundled", "Stock.db"))
st_ = s.questrun.steps(134)
check(f"the world knows the sunstone steps ({len(st_)})", len(st_) >= 10)
s.state.abil_rows[("granted", 134)] = (st_[1]["from"], time.time())
s.questrun.run["step"] = st_[1]
sp.refresh(); root.update()
txt = sp.text.get("1.0", "end")
check(f"quest steps shown ({txt.splitlines()[:1]}, shown={sp.shown}, panes={len(app.term_pane.panes())})", sp.shown and "QUEST" in txt)
check(f"done steps and the current one ({txt.splitlines()[1:3]})", ("✓ " + st_[0]["cmd"]) in txt and ("› " + st_[1]["cmd"]) in txt)
# (Dan 12-25) 'stop here' on a later step: the tracker ends there
late = next(x for x in st_ if x["from"] >= st_[1]["from"] + 3)
s.questrun.run["stop_before"] = (late["from"], late["to"])
sp.refresh(); root.update()
txt = sp.text.get("1.0", "end")
past = [x for x in st_ if x["from"] > late["from"]]
check(f"stop here: the list ends at the stop ({[l for l in txt.splitlines() if 'stops here' in l]})",
      "■ stops here, before: " in txt and not any(("· " + (x.get("cmd") or x["how"])) in txt for x in past
                                                 if (x.get("cmd") or x["how"]) not in [y.get("cmd") or y["how"] for y in st_ if y["from"] < late["from"]]))
s.questrun.run = None
sp.refresh(); root.update()
check("run over: panel gone", not sp.shown)
# a member: the leader's run comes over party sync
s.partysync.command("Miserable", "quest 134 2 3")
sp.refresh(); root.update()
txt = sp.text.get("1.0", "end")
check(f"member: the leader's run shown ({txt.splitlines()[:1]})", sp.shown and "QUEST" in txt and "Miserable's run" in txt
      and ("› " + st_[3]["cmd"]) in txt)
# (12-25) the leader's 'stop here' comes over too: the member's list ends there
s.partysync.command("Miserable", f"quest 134 2 3 stop {late['from']} {late['to']}")
sp.refresh(); root.update()
txt = sp.text.get("1.0", "end")
check(f"member: the list ends at the leader's stop ({[l for l in txt.splitlines() if 'stops here' in l]})",
      "■ stops here, before: " in txt)
s.partysync.command("Miserable", "quest off")
sp.refresh(); root.update()
check("leader's run over: gone here too", not sp.shown)
root.destroy()
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
