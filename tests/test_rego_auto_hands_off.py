"""Log review 12-13: a follower back from a restart sends @rego by itself; on the leader that lifted Hands off (set by
hand minutes before, at 6% HP) and walked a 118-step comeback through lairs. The automatic one is '@rego auto' and
leaves Hands off alone; a person's @rego still lifts it."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import MPath
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
s.send = lambda *a, **k: None
b = s.bot
b.resume = {"path": MPath(name="Loop", author="", start_hash="a", end_hash="a"), "loop": True, "after": None}
b.rego = lambda: True
st.hands_off = True
r = s.remote.c_rego("Tommy", "auto")
check(f"automatic @rego: Hands off stays on ({r})", st.hands_off and "hands off" in r.lower())
r = s.remote.c_rego("Tommy", "")
check(f"a person's @rego still lifts it ({r})", not st.hands_off)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
