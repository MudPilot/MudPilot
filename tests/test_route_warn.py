"""Dan, 12-13: "warn if a route is deemed unsafe for any member of the party. Typical ten second cancel otherwise it
proceeds." A Go to whose way has lairs too much for the weakest member holds the walk on a warning; Cancel stops it,
Go now / no answer walks on. Measured on the weakest member's HP, not only yours."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from types import SimpleNamespace as NS
from mudpilot import config
from mudpilot.session import Session

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
g.max_hp = 500
logs = []; b.log = lambda m: logs.append(m)
risky = {(17, 10): (30, 2, "ghoul"), (17, 11): (80, 3, "wight")}     # % of a 500-HP character
def room_risk(k, hp=None):
    r = risky.get(tuple(k))
    return (r[0] * 500 // (hp or 500), r[1], r[2]) if r else None
b.room_risk = room_risk
b._weakest_hp = lambda read_only=False: weak["hp"]
b._weakest_name = lambda read_only=False: "Lowbie" if weak["hp"] < 500 else None
weak = {"hp": 500}
mp = lambda: NS(title="Go to 17/12", steps=[NS(room=(17, 9)), NS(room=(17, 10)), NS(room=(17, 11)), NS(room=(17, 12))])
shown = []
s.on_route_warn = lambda msg, secs: shown.append((msg, secs))

b._risk_heads_up(mp())
check(f"dangerous for you: warned, walk held ({shown})", shown and "route warning" in b.holds and "wight" in shown[-1][0]
      and "ghoul" not in shown[-1][0] and shown[-1][1] == 10)
b.route_warn_answer(True)
check("Go now: hold released, still walking", "route warning" not in b.holds)

# same Go to re-planned: not warned again
shown.clear(); b._risk_heads_up(mp())
check("re-plan of the same Go to: no second warning", not shown and "route warning" not in b.holds)

# a weaker member: the ghoul lair (fine for you) is dangerous for them, and named
b._route_warned = None; shown.clear(); weak["hp"] = 200
b._risk_heads_up(mp())
check(f"weakest member's HP counts ({shown[-1][0] if shown else None})", shown and "ghoul" in shown[-1][0]
      and "Lowbie" in shown[-1][0])
stopped = []
real_stop = b.stop
b.stop = lambda why="Stopped": stopped.append(why) or real_stop(why)
b.route_warn_answer(False)
check(f"Cancel: Go to stopped ({stopped})", stopped and "cancelled" in stopped[0] and "route warning" not in b.holds)

# nobody answers: tick's timer lets it walk on
b._route_warned = None; shown.clear(); stopped.clear()
b._risk_heads_up(mp())
b._route_warn_until = time.time() - 1
b.walking = True; b.path = mp(); b.idx = 0
try:
    b.walk([], False)
except Exception as e:
    print("walk:", repr(e))
check("no answer in 10 s: walks on (hold released, not stopped)", "route warning" not in b.holds and not stopped)

# nothing dangerous: no warning, no hold
b._route_warned = None; shown.clear(); weak["hp"] = 500; risky.pop((17, 11))
b._risk_heads_up(mp())
check("safe route: no warning", not shown and "route warning" not in getattr(b, "holds", {}))

# no window (a headless run): logged only, never held
risky[(17, 11)] = (80, 3, "wight"); b._route_warned = None; s.on_route_warn = None
b._risk_heads_up(mp())
check("no window: heads-up logged, walk not held", "route warning" not in b.holds and any("wight" in m for m in logs))

print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
