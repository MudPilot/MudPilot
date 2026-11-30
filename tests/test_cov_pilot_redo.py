"""Coverage (bug hunt 2026-11-29): pilot.py's untested corners — redo_remote (shut lever door: go round again, at
most REDO_MAX times, only while piloting), _leg_past_failed (failed exits ignored for one lever leg, then put back;
capped; never through a hopeless door), _crosses, _stops, _predictable."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from types import SimpleNamespace as NS
from mudpilot.pilot import Pilot, REDO_MAX
from mudpilot.worlddb import Exit
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

class W:
    def __init__(self):
        self.failed_edges = {}
        self.forgot = 0
        self.hopeless = False
        self.seen_fe = []
    def forget_routes(self):
        self.forgot += 1
    def route(self, a, b, max_nodes=0, **k):
        self.seen_fe.append(dict(self.failed_edges))
        return None if self.failed_edges else [Exit("N", (1, 2), "(Door)", True, True, "door")]
    def door_hopeless(self, ex):
        return self.hopeless

logs = []
w = W()
mp = NS(title="Go to 1/2", steps=[])
a = NS(s=NS(world=w), st=NS(), cfg=NS(pilot_goto=True), walking=True, path=mp, log=logs.append)
p = Pilot(a)
p.active, p.mp = True, mp

# ---- redo_remote
p.done[((7, 150), "SE")] = 1
p.prog[((7, 150), "SE")] = (1, 1)
check("redo: re-plans", p.redo_remote([7, 150], "SE") and p.need_plan and p.given is None)
check("redo: forgets it was done", ((7, 150), "SE") not in p.done and ((7, 150), "SE") not in p.prog)
for _ in range(REDO_MAX - 1):
    p.redo_remote((7, 150), "SE")
check(f"redo: stops after {REDO_MAX}", not p.redo_remote((7, 150), "SE") and p.redo[((7, 150), "SE")] == REDO_MAX)
check("redo: another door has its own count", p.redo_remote((7, 151), "N"))
a.walking = False
check("redo: not while not walking", not p.redo_remote((7, 152), "N"))
a.walking = True
a.cfg.pilot_goto = False
check("redo: not with the old walker", not p.redo_remote((7, 152), "N"))
a.cfg.pilot_goto = True

# ---- _leg_past_failed
check("no failed exits: nothing to retry", p._leg_past_failed((1, 1), (1, 2)) is None)
w.failed_edges = {((1, 1), "N"): 3}
leg = p._leg_past_failed((1, 1), (1, 2))
check("route found with the failed exits set aside", leg and w.seen_fe[-1] == {})
check("failed exits put back afterwards", w.failed_edges == {((1, 1), "N"): 3} and w.forgot >= 2)
for _ in range(REDO_MAX):
    p._leg_past_failed((1, 1), (1, 3))
check(f"capped at {REDO_MAX} per leg", p._leg_past_failed((1, 1), (1, 3)) is None)
w.hopeless = True
check("never through a door nobody can open", p._leg_past_failed((1, 1), (1, 4)) is None)
check("failed exits still there after that", w.failed_edges == {((1, 1), "N"): 3})

# ---- small helpers
route = [Exit("N", (1, 2), "", True, False, "normal"), Exit("E", (1, 3), "", True, False, "normal")]
check("_crosses: second exit", Pilot._crosses((1, 1), route, ((1, 2), "E")))
check("_crosses: not this one", not Pilot._crosses((1, 1), route, ((1, 1), "E")))
gx = Exit("N", (1, 9), "", False, False, "hidden",
          [{"n": 2, "cmds": ["pull sword"], "at": [1, 5]}, {"n": 1, "cmds": ["twist hand"], "at": [1, 4]},
           {"n": 3, "cmds": []}])
check(f"_stops in order, own room when no 'at' ({Pilot._stops((1, 1), gx)})",
      Pilot._stops((1, 1), gx) == [((1, 4), "twist hand"), ((1, 5), "pull sword"), ((1, 1), "pull lever")])
check("_predictable: plain / text yes", Pilot._predictable(route[0])
      and Pilot._predictable(Exit("@go path", (1, 2), "(Text: go path)", False, False, "text")))
check("_predictable: teleport no", not Pilot._predictable(Exit("@go vortex", (1, 2), "(Text: go vortex) (Teleport)",
                                                                 False, False, "text")))
v = Exit("@board", (1, 2), "(Text: board)", False, False, "text"); v.req = {"voyage": 1}
check("_predictable: a boat no", not Pilot._predictable(v))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
