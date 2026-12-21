"""Review 12-20 (review_e, of 1220_update): remote._auto_hold's lair-room clock for following another MudPilot's update
(_lair_hold) was only reset by a call that reached the lair check from a plain room. A follow cancelled by 'Not now'
(or held by a Go to — those holds return before the lair check) left the old clock behind, so the NEXT follow while
parked in a lair room went at once instead of after 10 minutes. The clock now starts again when the lair check
hasn't been reached for 15 minutes (updatesync asks every 30 s while it holds)."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot import remote as remote_mod
from types import SimpleNamespace
ok = True
skew = [0.0]
remote_mod.time = SimpleNamespace(**{k: getattr(time, k) for k in dir(time) if not k.startswith("_")})
remote_mod.time.time = lambda: time.time() + skew[0]


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n)


st = config.Settings()
st.save = lambda: None
st.my_name = "Evolution"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db"))
s._no_log_file = True
s.log = lambda m, *a, **k: None
r, b = s.remote, s.bot
b.walking, b.path = False, None
lair = next((k for k, rm in s.world.rooms.items() if getattr(rm, "lair", None)), None)
check(f"found a lair room ({lair})", lair)
s.state.candidates = [lair]
# a follow held while parked in a lair room, then cancelled ('Not now' on another character) after 5 minutes
check("follow 1: held in the lair room", r._auto_hold() == "we're out of this lair room")
skew[0] = 300
check("…still held 5 minutes in", r._auto_hold() == "we're out of this lair room")
# hours later, still parked in a lair room, another character updates: a fresh 10 minutes
skew[0] = 3 * 3600
check("follow 2 hours later: held again (not let go on the old clock)", r._auto_hold() == "we're out of this lair room")
skew[0] += 300
check("…still held 5 minutes into follow 2", r._auto_hold() == "we're out of this lair room")
n = 0
for n in range(1, 30):             # updatesync asks every 30 s
    skew[0] += 30
    why = r._auto_hold()
    if not why:
        break
check(f"…and let go 10 minutes into follow 2 ({n * 30 + 300} s)", why == "" and 600 <= n * 30 + 300 < 660)
# a Go to holds first (returns before the lair check), then ends in a lair room: a fresh 10 minutes there
s.state.candidates = [lair]
r._lair_hold = {}
r._auto_hold()                     # clock starts
skew[0] += 40 * 60                 # (a 40-minute Go to: its holds never reach the lair check)
check("after a long hold for something else: the lair clock starts again", r._auto_hold() == "we're out of this lair room")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
