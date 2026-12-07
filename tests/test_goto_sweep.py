"""goto_sweep (2026-12-06 offline Go to sweep on the bundled Paradigm.db):
1. Looking for the nearest bank (deposit / toll / item trips) planned a whole Go to to every bank on the map — 8 on
   Paradigm, 2-5 s here and 12-20 s cold — even for banks hundreds of rooms away, at every lap end while a deposit was
   due, on the window's thread. Banks further than the trip limit by any exit at all aren't planned now.
2. Pricing an opener errand (fetch the keys for the normal way in, or go through the avoided area?) kept adding up
   after the answer was already 'too far — ask': 12 s for a 14-room Go to from the Pillaged Museum vortex into the
   Negative Power Plane. It stops once it's over the limit; same answer."""
import os, sys, time, queue
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.char_level = 60
st.char_class = "Mage"; st.char_race = "Human"; st.char_alignment = "Good"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
class T:
    connected = True
    events = queue.Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = T(); s._entered = True
s.on_no_route = lambda m: None
s.on_alert = lambda m: None
b, w, g, tr = s.bot, s.world, s.state, s.trips
s._board_fixes()
b._ask_gate_abilities = lambda *a, **k: False
b._reread_flags = lambda *a, **k: False
g.inv_at = float("inf")
orig_gate = w.gate_ok
def gate_ok(ex):
    # quest gates ('Ability: 134 w/value 2 to 999'): a quest we don't know counts as done (tests/sweep_routes.py)
    m = w.ABIL_GATE_RE.search(ex.etype or "")
    if m and g.abil_value(int(m.group(1)), "total") is None:
        return True
    return orig_gate(ex)
w.gate_ok = gate_ok
g.level = 60; g.carrying = "dagger"; g.keys = ""; g.inv_seq += 1
g.picklocks, g.strength = 0, 40
g.max_hp = g.hp = 500; g.max_hp_read = True
g.wealth = 5000000

# 1. nearest bank
plans = []
real_plan = b.plan_route
def counting(*a, **k):
    plans.append(a[1] if len(a) > 1 else None)
    return real_plan(*a, **k)
b.plan_route = counting
g.candidates = [(13, 503)]                       # Tidepool: no bank within 120 rooms
t0 = time.time()
got = tr._nearest(tr.banks(), 120)
check(f"Tidepool 13/503: no bank within 120 rooms ({got})", got == (None, None))
check(f"…and only the banks that could be that close were planned ({len(plans)} of {len(tr.banks())}: {plans})",
      len(plans) <= 2)
plans.clear()
g.candidates = [(1, 1)]
got = tr._nearest(tr.banks(), 120)
check(f"Silvermere Town Gates: the Bank of Godfrey, 12 rooms ({got})", got == ((1, 297), 12))
check(f"…planning only the banks within reach ({len(plans)})", 1 <= len(plans) <= 3)
b.plan_route = real_plan

# 2. the opener's price stops counting once it's over the limit
calls = []
real_src = b.errands.source_for
def src(*a, **k):
    calls.append(a[0] if a else None)
    return real_src(*a, **k)
b.errands.source_for = src
asked = []
def ask(*a):
    asked.append(a)
    return True
g.candidates = [(3, 614)]                        # the Pillaged Museum vortex, Black Wasteland
b._goto_by_next = "app.goto_dialog"
t0 = time.time()
r = b.goto((8, 1184), ask=ask)
dt = time.time() - t0
check(f"Go to 8/1184 (Negative Power Plane) walks, 14 steps ({r}, {len(b.path.steps) if b.path else None})",
      r and b.walking and b.path and len(b.path.steps) == 14)
check(f"the opener errand still comes out too far — asked ({[a[:3] for a in asked]})", asked)
check(f"…with far fewer item-source searches ({len(calls)}; it was 74)", len(calls) <= 30)
print(f"(Go to took {dt:.1f} s)")

# 3. short of the tolls (and no bank run): the Go to says it didn't go, like any other refusal here
b.errands.source_for = real_src
b.stop("Stopped by you")
from mudpilot.megamud_files import path_from_route
start, tgt = (1, 1), (1, 1382)                   # Town Gates → past the 5-copper toll at 1/1381 E
g.candidates = [start]
route = w.route(start, tgt, level=60, have=set())
check(f"the way to 1/1382 crosses a toll ({[e.kind for e in route or ()]})", route and any(e.kind == "toll" for e in route))
g.wealth = 2
st.toll_bank_run = False
popups = []
s.on_no_route = lambda m: popups.append(m)
b._goto_by_user = (tgt, time.time())
b._goto_target = tgt
b.after_goto = None
mp = path_from_route(w, start, route, name=f"Go to {tgt[0]}/{tgt[1]} x")
t0 = time.time() - 0.01
b.start_path(mp, loop=False)
went = b._started_after(t0, tgt)
check(f"not walking ({b.walking}): {b.no_route_msg}", not b.walking and "tolls on it come to" in (b.no_route_msg or ""))
check(f"goto's answer: didn't go ({went})", went is False)
check(f"your own Go to gets the popup ({popups})", popups and "tolls" in popups[0])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
