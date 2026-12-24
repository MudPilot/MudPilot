"""Dan, 12-24 (idea from mudengine): at the run line, heal once first; run only if the heal didn't lift HP over it."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
st.auto_combat = st.auto_heal = True; st.run_pct = 40
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
b, g = s.bot, s.state
g.max_hp = 100; g.hp = 30
heals, flees = [], []
b.heal_tick = lambda: heals.append(time.time()) or True
b.flee = lambda *a, **k: flees.append(time.time())
check("default on", st.heal_before_run)
now = time.time()
check("under the line: the heal goes first", b._heal_before_run(now) and len(heals) == 1)
check("…and the log says so", any("healing first" in l for l in logs))
check("…its answer is waited for (no run yet)", b._heal_before_run(now + 1) and len(heals) == 1)
check("still under after it: run (no second heal)", not b._heal_before_run(now + 3) and len(heals) == 1)
check("a later stretch under the line heals first again", b._heal_before_run(now + 30) and len(heals) == 2)
b._heal_run = None
g.hp = 15
check("under half the line: no heal, straight to the run", not b._heal_before_run(time.time()) and len(heals) == 2)
g.hp = 30
b.heal_tick = lambda: False
check("no heal to give: run", not b._heal_before_run(time.time()))
st.heal_before_run = False
b.heal_tick = lambda: heals.append(1) or True
check("box off: run as before", not b._heal_before_run(time.time()) and len(heals) == 2)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
