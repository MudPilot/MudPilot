"""Freeze hunt 2026-12-01 (ui_freeze.log, all six characters, 11-17 → 12-01): two things still planned routes on the
window's thread outside a Go to.
- Boss hunt (Evolution): bosshunt.tick worked out a Go to's route to every due boss, then goto() planned it again —
  2-8 s frozen each time (~80 s in two weeks, twice 'stuck 15 s in the game'). Now the ranking runs on the route
  planner's thread (bgplan) and the walk there goes through goto_bg.
- Comeback (party Miserable / PVE / Revolution's PVE): every @where answer worked out the whole route just to see if it
  pays a toll — ~2 s frozen each (13 stalls). Now that check runs on the planner's thread too.
Headless (no window: tk_after None) both work out everything right there, as before (test_bosshunt / test_comeback_toll)."""
import os, sys, time, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, bosses
from mudpilot.session import Session
bosses.BOSS_FILE_OVERRIDE = os.path.join(config.DATA_DIR, "test-freeze-1201.json")
try: os.remove(bosses.BOSS_FILE_OVERRIDE)
except OSError: pass
st = config.Settings(); st.save = lambda: None; st.boss_farm_on = True; st.my_name = "Evolution"
s = Session(st); s._no_log_file = True
s.bosses.load(); s.bosses.save = lambda: None
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): pass
s.telnet = Tel(); s._entered = True
logs, sent = [], []
s.log = lambda m, *a, **k: logs.append(m)
s.send = lambda x, from_bot=False, **k: sent.append(x)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b, w, g, bh = s.bot, s.world, s.state, s.bosshunt
main = threading.current_thread().name

# a window: Tk's after, run when due on this (the window's) thread
q = []
s.tk_after = lambda ms, f: q.append((time.time() + ms / 1000, f))
def pump(secs=5, until=None):
    t0 = time.time()
    while time.time() - t0 < secs:
        now = time.time()
        due = [x for x in q if x[0] <= now]
        for x in due:
            q.remove(x); x[1]()
        if until and until():
            return True
        time.sleep(0.005)
    return bool(until and until())

SLOW = 0.6                                       # a slow plan (the mini PC: 2-8 s)
plans, gotos = [], []
def plan_route(a, c, ask=None):
    plans.append(threading.current_thread().name); time.sleep(SLOW)
    return [1] * 10
def goto(room, then=None, ask=None, **k):
    gotos.append((room, threading.current_thread().name)); time.sleep(SLOW)
    return True
b.plan_route, b.goto = plan_route, goto

mon = next(m for m in w.monsters.values() if m.get("boss") and m.get("regen_h") and m.get("spawn_rooms")
           and (m.get("exp") or 0) > 100 and len(bh.lairs(m)) <= 1)
room = tuple(mon["spawn_rooms"][0])
g.candidates = [next(iter(w.rooms))]; g.max_hp = g.hp = 500
b.walking, b.loop, b.path, b.status = False, False, None, "Arrived"
rec = s.bosses.rec(mon); rec["hunt"] = True
rec["dead_since"] = time.time() - mon["regen_h"] * 3600 - 60
rec["kills"] = [{"t": rec["dead_since"], "by": "you", "room": list(room)}]

# 1: the boss hunt's ranking is off the window's thread
t0 = time.time(); bh.tick(); dt = time.time() - t0
check(f"boss due: tick hands the routes to the planner, the window isn't held ({dt:.2f} s)", dt < SLOW / 2)
pump(3, until=lambda: not getattr(bh, "_ranking", False))
check(f"…the route was worked out on the planner's thread ({plans})", plans == ["route-plan"])
check("…nothing started yet, nothing marked tried", bh.active is None and rec.get("hunt_tried") is None)
# in a fight by the next tick: waits — and uses the ranking already worked out once it's over
g.in_combat = True
bh.tick()
check("in a fight when it's ready: not going yet", bh.active is None and not gotos)
g.in_combat = False
t0 = time.time(); bh.tick(); dt = time.time() - t0
check(f"fight over: off it goes, from the ranking already worked out (plans {len(plans)}, {dt:.2f} s)",
      bh.active and bh.active["room"] == room and len(plans) == 1 and dt < SLOW / 2)
check("…marked tried for this spawn", rec.get("hunt_tried") == rec["dead_since"])
pump(3, until=lambda: gotos and not getattr(b, "_planning", False))
check(f"…the Go to there is worked out on the planner's thread too ({gotos})", gotos == [(room, "route-plan")])
check("…and the hunt is still on", bh.active is not None)

# 2: no way there (goto says no) → the hunt is dropped, said once
bh.active = None; gotos.clear(); plans.clear(); logs.clear()
rec["hunt_tried"] = None; rec.pop("check_at", None)
b.goto = lambda room, then=None, ask=None, **k: gotos.append(room) or False
bh.tick(); pump(3, until=lambda: not getattr(bh, "_ranking", False))
bh.tick(); pump(3, until=lambda: gotos and not getattr(b, "_planning", False))
check(f"goto finds no way: hunt dropped and said ({[l for l in logs if 'start the walk' in l]})",
      bh.active is None and any("couldn't start the walk" in l for l in logs))
b.goto = goto

# 3: the ranking fails → said once, not retried every tick
bh.active = None; logs.clear(); rec["hunt_tried"] = None; rec.pop("check_at", None)
def boom(a, c, ask=None):
    plans.append("boom"); raise RuntimeError("map gone")
b.plan_route = boom; plans.clear()
bh.tick(); pump(3, until=lambda: not getattr(bh, "_ranking", False))
for _ in range(5):
    bh.tick(); pump(0.05)
check(f"a failed ranking is said and not retried each tick ({plans}, {[l for l in logs if 'failed' in l]})",
      plans == ["boom"] and sum("working out the routes failed" in l for l in logs) == 1)
b.plan_route = plan_route

# 4: sweep / done legs go through goto_bg as well
bh._rank_failed = 0
bh.active = None; gotos.clear()
P = type("P", (), {"title": "My loop", "resolved": True, "steps": [type("St", (), {"room": (1, 2)})()]})
starts = []
b.start_path = lambda mp, loop=None, checked=False: starts.append(mp.title) or True
bh.active = {"num": mon["num"], "name": mon["name"], "room": room, "dead_since": rec["dead_since"], "back": (P(), True),
             "from": None, "t": time.time(), "arrived": 0, "killed": 0, "sweep": [], "lairs": 0, "trip": 0}
g.candidates = [(9, 9)]
b.walking = False
t0 = time.time(); bh._done("killed"); dt = time.time() - t0
check(f"back to the loop's start: planned off the window's thread ({dt:.2f} s)", dt < SLOW / 2)
pump(3, until=lambda: gotos and not getattr(b, "_planning", False))
check(f"…on the planner's thread ({gotos})", gotos == [((1, 2), "route-plan")] and not starts)

# 5: comeback's @where answer — the toll check is off the window's thread
c = s.comeback
calls = []
real_toll = c.toll_stop
HALL, STOP, FAR = [k for k in w.rooms if k != g.room][10:13]       # (rooms this board has)
def slow_toll(rm):
    calls.append(threading.current_thread().name); time.sleep(SLOW)
    return (STOP, 80000) if tuple(rm) == HALL else None
c.toll_stop = slow_toll
gotos.clear(); sent.clear()
g.candidates = [next(iter(w.rooms))]
c.fetch = {"name": "Miserable", "phase": "asked", "t": time.time(), "room": None, "back": None}
t0 = time.time(); c.answer("Miserable", f"{{Training Hall - map {HALL[0]} room {HALL[1]}; exits: w}}"); dt = time.time() - t0
check(f"@where answer: the window isn't held for the toll check ({dt:.2f} s)", dt < SLOW / 2)
pump(4, until=lambda: gotos and not getattr(b, "_planning", False))
check(f"…checked on the planner's thread ({calls})", calls == ["route-plan"])
check(f"…a big toll: @summon them out and walk to outside it ({sent}, {gotos})",
      f"/Miserable @summon {STOP[0]} {STOP[1]}" in sent and gotos and gotos[0][0] == STOP)
# no toll: straight there
calls.clear(); gotos.clear(); sent.clear()
c.fetch = {"name": "Miserable", "phase": "asked", "t": time.time(), "room": None, "back": None}
c.answer("Miserable", f"{{Somewhere - map {FAR[0]} room {FAR[1]}; exits: n}}")
pump(4, until=lambda: gotos and not getattr(b, "_planning", False))
check(f"no toll: walks straight there ({gotos}, {sent})", gotos and gotos[0][0] == FAR and not sent)
# called off while the check runs (they rejoined): no walk afterwards
calls.clear(); gotos.clear()
c.fetch = {"name": "Miserable", "phase": "asked", "t": time.time(), "room": None, "back": None}
c.answer("Miserable", f"{{Somewhere - map {FAR[0]} room {FAR[1]}; exits: n}}")
c.fetch = None
pump(2, until=lambda: not getattr(b, "_planning", False) and not q)
check(f"called off meanwhile: no walk ({gotos})", not gotos)
c.toll_stop = real_toll

# 6: headless (no window): all right here, as before
s.tk_after = None
calls.clear(); gotos.clear()
c.toll_stop = slow_toll
c.fetch = {"name": "Miserable", "phase": "asked", "t": time.time(), "room": None, "back": None}
c.answer("Miserable", f"{{Somewhere - map {FAR[0]} room {FAR[1]}; exits: n}}")
check(f"headless: toll check and Go to right here ({calls}, {gotos})", calls == [main] and gotos == [(FAR, main)])
try: os.remove(bosses.BOSS_FILE_OVERRIDE)
except OSError: pass
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
