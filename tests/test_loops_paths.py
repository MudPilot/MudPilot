"""Bug hunt 2026-12-06 (loops_paths): a loop restarted mid-way (comeback, regroup, errand back) doesn't count its
last stretch as a lap; the watchdog leaves a voyage alone; anchor_path gets past command steps ('hide 500 gold',
'stat') and moves MME hasn't got, like resolve_path does."""
import os, sys, copy, time, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, loopstats
from mudpilot import megamud_files as mf
from mudpilot.session import Session
from mudpilot.megamud_files import path_from_route, anchor_path, Step
tmp = tempfile.mkdtemp()
loopstats.LoopStats.path = lambda self: os.path.join(tmp, "loop_stats.json")
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
b, w, gs = s.bot, s.world, s.state
logs = []
s.log = lambda m, *a, **k: logs.append(str(m))
b.log = s.log
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): self.connected = False
s.telnet = T()
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

route = w.route((1, 3), (1, 16)) + w.route((1, 16), (1, 3))
lp = path_from_route(w, (1, 3), route, name="Loop A")
lp.filename = "/x/LOOPA.mp"
ls = s.loopstats
# --- 1. on the loop from its first step: a whole lap, counted
gs.candidates = [(1, 3)]
b.start_path(lp, loop=True, checked=True)
b._begin_loop(lp)
check("started at step 0: a whole lap", b.idx == 0 and ls._lap and not ls._lap.get("part"))
ls._lap["t"] -= 180
gs.exp_gained += 90000; gs.kills += 12
b.laps = 1; rec = ls.lap_end(lp)
check("whole lap recorded", rec is not None and rec["secs"] >= 170)
# --- 2. a comeback restarts the same loop mid-way: that stretch isn't a lap
mid = len(lp.steps) // 2
gs.candidates = [lp.steps[mid].room]
b.stop("Stopped: test")
b.start_path(lp, loop=True, checked=True)
check(f"restarted mid-way (step {b.idx + 1}/{len(lp.steps)})", b.idx > 0)
check("that lap is marked part", ls._lap and ls._lap.get("part"))
ls._lap["t"] -= 45
gs.exp_gained += 9000; gs.kills += 2
before = len(ls.data.get("loopa.mp", {}).get("by", {}).get("miserable", []))
logs.clear()
b.laps = 2; rec = ls.lap_end(lp)
after = len(ls.data.get("loopa.mp", {}).get("by", {}).get("miserable", []))
check(f"part lap not recorded / logged ({rec}, {logs})", rec is None and after == before
      and not any(l.startswith("Lap ") for l in logs))
check("the next lap is a whole one", ls._lap and not ls._lap.get("part"))
check(f"lap_secs still the real lap ({ls.lap_secs(lp)})", (ls.lap_secs(lp) or 0) >= 170)
b.stop("Stopped: test")

# --- 3. the watchdog leaves a voyage alone
st.watchdog_on = True; st.watchdog_mins = 5
s._entered = True
wd = s.watchdog
b.walking = True
b.path = lp
b._boat = {"land": (1, 16), "until": time.time() + 400, "secs": 480, "from": (1, 3), "ship": set(),
           "goto": None}
wd.reset_progress(); wd._progress_t -= 6 * 60; wd._mark = wd._moving() and wd._mark
logs.clear()
wd.tick()
check(f"at sea: no watchdog nudge ({[l for l in logs if 'atchdog' in l]})",
      not any("Watchdog" in l for l in logs) and b.walking)
b._boat = None
wd._progress_t -= 6 * 60
wd.tick()
check("ashore and stuck: it still nudges", any("Watchdog" in l for l in logs))
b.walking = False; b.path = None; st.watchdog_on = False

# --- 4. anchor_path past a command step with the room's own hash, and past a bridged move
mp = copy.deepcopy(lp)
mp.resolve_note = "test"
k = 2
r_k = mp.steps[k].room
mp.steps.insert(k, Step(w.room(r_k).mega_hash, 0, "hide 500 gold", [], r_k, r_k))
mp.steps.insert(k + 1, Step(w.room(r_k).mega_hash, 0, "stat", [], r_k, r_k))
j = k + 3
c = copy.deepcopy(mp)
check("anchor_path gets past 'hide 500 gold' / 'stat' (loop wraps round)", anchor_path(w, c, j, mp.steps[j].room))
check("…and keeps the rooms", [(x.room, x.dest) for x in c.steps] == [(x.room, x.dest) for x in mp.steps])
# a move MME hasn't got, bridged by resolve_path: from its own room, anchor follows the bridge
m2 = copy.deepcopy(lp); m2.resolve_note = "test"
q = 3
m2.steps[q] = Step(m2.steps[q].hash, 0, "enter crack", [], m2.steps[q].room, m2.steps[q].dest)
c2 = copy.deepcopy(m2)
check("anchor_path follows a bridged step from its own room", anchor_path(w, c2, 0, m2.steps[0].room))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
