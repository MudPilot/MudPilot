"""Freeze hunt 2026-12-01 (ui_freeze.log, all six characters): Go to planning that still ran on the window's thread.
- pilot._replan (the Go to walker re-planning from an unexpected room / no step): 108 s of stalls (Buddy, PVE, Evolution).
  Now the plan is worked out on the route planner's thread (bgplan); the walk waits for it, a Stop or another walk
  meanwhile throws it away, a room change meanwhile plans again from there.
- Rego (app button, @rego, the reconnect's carry-on), @loop / @rego's loop start, Comeback's search walks: goto() on the
  window's thread (~40 s). Now goto_bg.
- A Go to started while the walker's re-plan is being worked out waits for it (not "no route").
Headless (no window: tk_after None) it's all right there, as before (test_pilot / test_rego / test_comeback)."""
import os, sys, time, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import path_from_route
here_ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
st.auto_spells = st.auto_bless = st.auto_rest = st.auto_heal = False
st.check_needed_items = False; st.stop_before_boss = False; st.danger_check = False
s = Session(st, world_path=os.path.join(here_, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
from mudpilot.automation import Automation as _A
_A.DEFAULT_PROMPT_AREAS = (); _A.DEFAULT_PROMPT_MAP_AREAS = ()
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
b, w, g, P = s.bot, s.world, s.state, s.bot.pilot
main = threading.current_thread().name

q = []
def tk_after(ms, f):
    q.append((time.time() + ms / 1000, f))
def pump(secs=5, until=None):
    t0 = time.time()
    while time.time() - t0 < secs:
        now = time.time()
        for x in [x for x in q if x[0] <= now]:
            q.remove(x); x[1]()
        if until and until():
            return True
        time.sleep(0.005)
    return bool(until and until())
idle = lambda: not getattr(b, "_planning", False) and not q

SLOW = 0.6
START, TGT = (1, 3), (1, 16)
route = w.route(START, TGT)
OFF = next(e.to for e in w.room(START).exits.values() if e.to and e.to not in [x.to for x in route])

def walking_goto():
    """A Go to START → TGT, walked by the pilot, worked out headless (as the tests always did)."""
    s.tk_after = None
    g.candidates = [START]
    b.goto(TGT)
    assert P.on(), "pilot not driving"
    s.tk_after = tk_after

builds = []
real_build = P._build
def slow_build(here):
    builds.append(threading.current_thread().name); time.sleep(SLOW)
    return real_build(here)
P._build = slow_build

def knock_off():
    """The walk's last move landed in OFF, not where it should have: the pilot re-plans from there."""
    P.need_plan = False
    P.last = {"frm": START, "dest": route[0].to, "plain": True, "step": None, "t": time.time()}
    P.trusted = None
    g.candidates = [OFF]

# 1: an unexpected room → re-plan on the planner's thread, the walk waits, then the plan from OFF is used
walking_goto(); knock_off(); builds.clear()
t0 = time.time(); r = P.prepare(); dt = time.time() - t0
check(f"unexpected room: re-plan handed to the planner, the window isn't held ({dt:.2f} s)", r is True and dt < SLOW / 2)
check("…'Calculating route' meanwhile", b._planning and "Calculating" in b.status)
t0 = time.time(); b.walk([], False); dt = time.time() - t0
check(f"…walk() sits out while it's worked out ({dt:.2f} s)", dt < 0.1 and b.walking)
pump(4, until=idle)
check(f"…planned on the planner's thread ({builds})", builds == ["route-plan"])
check(f"…the new plan starts here ({b.path.steps[0].room if b.path.steps else None})",
      b.walking and b.path.steps and b.path.steps[0].room == OFF and b.idx == 0 and P.given == 0)
check("…and it's the walk's next step", P.prepare() is False and b.path.steps[b.idx].room == OFF)

# 2: Stop while it's worked out → the plan is thrown away
walking_goto(); knock_off(); builds.clear()
P.prepare()
b.stop("Stopped by you")
pump(4, until=idle)
check("Stop meanwhile: the plan isn't used", not b.walking and builds == ["route-plan"])

# 3: moved on meanwhile (fled) → plan again from the new room next tick
walking_goto(); knock_off()
P.prepare()
g.candidates = [START]
pump(4, until=idle)
check("moved meanwhile: plans again from there next tick", b.walking and P.need_plan and P.given is None)

# 3b: look-alikes (Dan, 2026-12-09, Dimebag in a Sewer Tunnel): the plan made from the likeliest one is used while the
# tracker is still unsure between them — the step is what tells them apart (it used to throw it away, forever)
walking_goto(); knock_off()
g.candidates = [OFF, START]
check("look-alikes: the tracker isn't sure", g.room is None)
P.need_plan = False
P._replan_bg(OFF, frozenset(), tk_after)
pump(4, until=idle)
check(f"…the plan from the guess is used ({b.path.steps[0].room if b.path and b.path.steps else None}, need_plan "
      f"{P.need_plan})", b.walking and not P.need_plan and b.path.steps and b.path.steps[0].room == OFF)
walking_goto(); knock_off()
g.candidates = [OFF, START]
P.need_plan = False
P._replan_bg(OFF, frozenset(), tk_after)
g.candidates = [(1, 999)]
pump(4, until=idle)
check("…but walked somewhere else meanwhile: plans again", P.need_plan)

# 4: the planner raises → said and stopped (not a re-plan every tick)
walking_goto(); knock_off(); logs.clear()
def boom(here):
    raise RuntimeError("map gone")
P._build = boom
P.prepare(); pump(4, until=idle)
check(f"a failing re-plan: said and stopped ({[l for l in logs if 'failed' in l]})",
      not b.walking and any("working out the route failed" in l for l in logs))
P._build = slow_build

# 5: no way on → goto()'s fallback, on the planner's thread too; it fails → stopped, said why
walking_goto(); knock_off(); logs.clear()
P._fallback_at = 0
P._build = lambda here: builds.append(threading.current_thread().name) or None
gotos = []
real_goto = b.goto
def slow_goto(target, then=None, ask=None, **k):
    gotos.append((tuple(target), threading.current_thread().name)); time.sleep(SLOW)
    return False
b.goto = slow_goto
t0 = time.time(); P.prepare(); pump(4, until=idle);
check(f"no way on: goto()'s fallback on the planner's thread ({gotos})", gotos == [(TGT, "route-plan")])
check(f"…no way at all: stopped with the reason ({b.status})",
      not b.walking and any("Stopped: no route from" in l for l in logs))
P._build = slow_build

# 6: a Go to started while the walk's re-plan is worked out waits for it — not "no route"
b.goto = real_goto
walking_goto(); knock_off(); gotos.clear()
P.prepare()
dn = []
b.goto = lambda target, then=None, ask=None, **k: gotos.append((tuple(target), threading.current_thread().name)) or True
r = b.goto_bg((1, 1), done=lambda ok_: dn.append(ok_))
check("Go to during the walk's re-plan: not refused", r is None and not gotos and not dn)
pump(4, until=lambda: dn and idle())
check(f"…goes once the re-plan is done ({gotos}, {dn})", gotos == [((1, 1), "route-plan")] and dn == [True])
b.goto = real_goto

# 7: Rego plans off the window's thread; stays armed till the walk sets off
b.stop("Stopped by you")
walking_goto(); b.stop("Stopped by you")
r0 = b.resume
check("stopped: Rego remembered", r0 and r0.get("target") == TGT)
gotos.clear()
def goto_yes(target, then=None, ask=None, **k):
    gotos.append((tuple(target), threading.current_thread().name)); time.sleep(SLOW)
    return real_goto(target, then=then, ask=ask, **k)
b.goto = goto_yes
t0 = time.time(); r = b.rego(); dt = time.time() - t0
check(f"Rego: the window isn't held ({dt:.2f} s)", r is True and dt < SLOW / 2 and b.resume is r0)
pump(4, until=idle)
check(f"…planned on the planner's thread and walking ({gotos})",
      gotos == [(TGT, "route-plan")] and b.walking and b.resume is None)
b.stop("Stopped by you"); r0 = b.resume; gotos.clear()
b.goto = slow_goto
b.rego(); pump(4, until=idle)
check(f"Rego with no way: Rego still carries on later ({gotos})", gotos == [(TGT, "route-plan")] and b.resume is r0
      and not b.walking)
b.goto = real_goto

# 8: @loop / @rego's walk to the loop's start
lp = path_from_route(w, (1, 3), w.route((1, 3), (1, 16)) + w.route((1, 16), (1, 3)), name="Loop A")
b.stop("Stopped by you"); gotos.clear()
g.candidates = [OFF2] if (OFF2 := next((k for k in w.rooms if k[0] == 1 and k not in [x.room for x in lp.steps]), None)) else []
b.goto = lambda target, then=None, ask=None, **k: gotos.append((tuple(target), threading.current_thread().name)) or True
t0 = time.time(); ans = s.remote._loop_from_here(lp); dt = time.time() - t0
pump(4, until=idle)
check(f"@loop off the loop: the walk to its start is planned off the window's thread ({gotos}, {ans})",
      gotos == [((1, 3), "route-plan")] and "start" in ans)

# 9: Comeback's search walk (no @where answer)
c = s.comeback
gotos.clear(); logs.clear()
b.goto = lambda target, then=None, ask=None, **k: gotos.append((tuple(target), threading.current_thread().name)) or False
g.candidates = [START]; b.walking = False
c._search_from = lambda name: TGT
c._trail_back = lambda room: []
c.fetch = {"name": "Revolution", "phase": "asked", "t": time.time() - 11, "room": None, "back": None}
t0 = time.time(); c.tick(); dt = time.time() - t0
pump(4, until=idle)
check(f"Comeback search: planned off the window's thread; no way - carries on ({gotos})",
      gotos == [(TGT, "route-plan")] and c.fetch is None and any("no route back" in l for l in logs))
b.goto = real_goto

# 10: headless — the re-plan is right here, as before
s.tk_after = None
g.candidates = [START]; b.goto(TGT); builds.clear()
knock_off()
r = P.prepare()
check(f"headless: re-plan right here ({builds})", builds == [main] and r is False and b.path.steps[0].room == OFF)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
