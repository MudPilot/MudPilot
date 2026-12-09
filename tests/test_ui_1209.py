"""UI bug hunt 11-29/30 follow-ups (DECISIONS_1130 items 8, 9, 15):
- settings that dialogs write straight (Item rules, How? 'Not safe', bless / event dialogs) are logged 'You: set …',
  a list as what was added / changed / removed;
- Record Path / Loop refuses a blank name (spaces only);
- the Paths tab search waits for a pause in typing (~250 ms), Enter runs a waiting search at once;
- App.bg_work works things out on another thread and hands the answer back on the window's thread (How?,
  Bosses → Go to spawn, Build a loop);
- the boss hunt ranks due bosses by the plain map route and works out a Go to's real route only down the list until
  one can be gone for."""
import os, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
import tkinter as tk
from mudpilot import config, uilog
from mudpilot import app as A
from mudpilot.routerec import RouteRecorder
from mudpilot.bosshunt import BossHunt
ok = True


def check(n, c):
    global ok; ok &= bool(c); print((("PASS " if c else "FAIL ") + n).encode("ascii", "replace").decode())


got = []


class Sess:
    def log(self, m): got.append(m)


uilog._session = Sess()

# --- dialog settings logged
cfg = config.Settings(); cfg.save = lambda: None
cfg.item_rules = ["rope and grapple: max 1"]
before = uilog.snap(cfg, "item_rules")
cfg.item_rules.append("silver dagger: get, max 3")          # (in place: the snapshot is a copy)
uilog.log_changes(cfg, before)
check(f"item rule added is logged ({got})", got == ["You: set item_rules: added 'silver dagger: get, max 3'"])
got.clear(); uilog._last.update(msg=None, t=0)
cfg.buffs = [{"name": "bless", "cast": "bles", "enabled": True}, {"name": "flux", "cast": "flux", "enabled": True}]
before = uilog.snap(cfg, "buffs", "avoid_rooms")
cfg.buffs[0]["enabled"] = False
del cfg.buffs[1]
cfg.avoid_rooms = list(cfg.avoid_rooms or []) + ["12/34"]
uilog.log_changes(cfg, before)
check(f"bless toggled + removed: one line naming both ({got})",
      any("set buffs: changed 'bless'; removed 'flux'" in x for x in got))
check(f"How? not safe room logged ({got})", any("set avoid_rooms: added '12/34'" in x for x in got))
got.clear(); uilog._last.update(msg=None, t=0)
before = uilog.snap(cfg, "item_rules")
uilog.log_changes(cfg, before)
check("nothing changed: nothing logged", got == [])

# --- Record Path: blank name refused
rr = RouteRecorder(object())
mp, err = rr.build("   ")
check(f"blank name refused ({err})", mp is None and "name" in err)

# --- Paths tab search debounce
root = tk.Tk(); root.withdraw()
a = A.App.__new__(A.App)
a.root = root
a.paths_q = tk.StringVar()
runs = []
a._paths_filter = lambda: runs.append(a.paths_q.get())
a.paths_q.trace_add("write", lambda *x: a._paths_typed())
for ch in "dark al":
    a.paths_q.set(a.paths_q.get() + ch)
root.update()
check(f"typing: no search on each key ({runs})", runs == [])
time.sleep(0.35); root.update()
check(f"…one search after the pause ({runs})", runs == ["dark al"])
runs.clear()
a.paths_q.set("dark alley")
a._paths_flush()
check(f"Enter runs the waiting search now ({runs})", runs == ["dark alley"])
time.sleep(0.35); root.update()
check(f"…and not again after the pause ({runs})", runs == ["dark alley"])
runs.clear()
a.paths_q.set("")
check(f"cleared box: list at once ({runs})", runs == [""])

# --- bg_work: off the window's thread, answer back on it
class Bot:
    _planning = False
class S2:
    pass
a.s = S2(); a.s.bot = Bot()
where, done_on = [], []
main = threading.current_thread()
a.bg_work(lambda: where.append(threading.current_thread()) or 42,
          lambda res, err: done_on.append((res, err, threading.current_thread())))
t0 = time.time()
while not done_on and time.time() - t0 < 5:
    root.update(); time.sleep(0.02)
check(f"work ran on another thread ({where})", where and where[0] is not main)
check(f"answer came back on the window's thread ({done_on})",
      done_on and done_on[0][0] == 42 and done_on[0][1] is None and done_on[0][2] is main)
check("planner flag cleared", a.s.bot._planning is False)
# a plan already running: waits its turn (not run right here on the window's thread)
a.s.bot._planning = True
done_on.clear(); where.clear()
a.bg_work(lambda: where.append(threading.current_thread()) or 7, lambda res, err: done_on.append(res))
root.update()
check("busy planner: not run yet", where == [] and done_on == [])
a.s.bot._planning = False
t0 = time.time()
while not done_on and time.time() - t0 < 5:
    root.update(); time.sleep(0.02)
check(f"…runs once it's free, off the window's thread ({where}, {done_on})",
      done_on == [7] and where and where[0] is not main)
root.destroy()

# --- boss hunt ranking: plain route order, real route only until one can be gone for
class W:
    def route(self, here, room, level=None):
        return [None] * {"A": 30, "B": 5, "C": 10}[room]
class S3:
    pass
s3 = S3(); s3.world = W(); s3.settings = config.Settings(); s3.settings.boss_hunt_max_steps = 80
s3.state = type("St", (), {"level": 50})()
bh = BossHunt.__new__(BossHunt); bh.s = s3
bh.lairs = lambda mon: [mon["room"]]
planned = []
real = {"B": None, "C": 12, "A": 31}            # B: no way with what you carry → next nearest
bh._route = lambda here, room: planned.append(room) or (None if real[room] is None else [None] * real[room])
due = [({"num": n, "room": n}, {}, n) for n in ("A", "B", "C")]
r = bh._rank(due, (1, 1))
check(f"real routes only down to the first it can go for ({planned})", planned == ["B", "C"])
check(f"…ranked B (no route), C ({[(x[3], x[0]) for x in r]})", [x[3] for x in r] == ["B", "C"] and r[1][0] == 12)
check("no room known: nothing planned", all(x[4] is None for x in bh._rank(due, None)))

uilog._session = None
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
