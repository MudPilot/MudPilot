"""(Dan 12-22) Find walked 341 rooms without a look: the step back 15/477 → 15/478 is a hidden exit the walker didn't
know, so its one-room Go to planned the long way round, through rooms never looked into (maybe the boss's). Find
only ever takes one room at a time: a step whose way is longer isn't walked, and that step is struck off."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.worlddb import WorldDB
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None
s = Session(st); s._no_log_file = True
s.world = WorldDB(os.path.join(HERE, "mudpilot", "bundled", "Stock.db"))
b, gs, w, mf = s.bot, s.state, s.world, s.monfind
logs = []
s.log = lambda m, *a, **k: logs.append(m)
s.tk_after = None
gs.set_room((15, 477))
mf.start("master assassin at 15/416", by="test", num=740)
r = mf.run
gotos = []
b.goto = lambda dest, *a, **k: gotos.append(tuple(dest)) or True
real_route = w.route
w.route = lambda a, z, *x, **k: [None] * 341 if (tuple(a), tuple(z)) == ((15, 477), (15, 478)) else real_route(a, z, *x, **k)
mf._walk((15, 478))
check(f"one-room step whose way is 341 rooms: not walked ({gotos})", not gotos)
check(f"…that step struck off ({r.get('one_way')})", ((15, 477), (15, 478)) in (r.get("one_way") or set()))
check(f"…said why ({[l for l in logs if 'long way' in l]})", any("not going the long way round" in l for l in logs))
w.route = real_route
mf._walk((15, 478))
check(f"a real one-room step still goes ({gotos})", gotos == [(15, 478)])
# the BFS never plans through a struck-off step
r["seen"] |= {(15, 477), (15, 478)}
r["one_way"] = {((15, 477), (15, 478))}
nxt = mf._next_step((15, 477))
check(f"next step isn't the struck-off one ({nxt})", nxt != (15, 478))
mf.stop("test")
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
