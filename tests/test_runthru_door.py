"""Qzyphus 12-30: timing the round through the fallen angel's room (8/1040) — its way out up is a locked door ('pick
up', 'open up', 'u'), the round went off before we were out, 187 damage. A door out of a run-through room gets its own
time in the round wait; no bless / 'st' read while crossing one."""
import os, sys, time, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
s.log = lambda m, *a, **k: None
b = s.bot
b.send = lambda c, *a, **k: sent.append(c)
S = lambda dest, d: types.SimpleNamespace(dest=dest, dir=d, room=None, pre=[])
b.path = types.SimpleNamespace(steps=[S((8, 1040), "N"), S((8, 1041), "U"), S((8, 1042), "D")], title="Go to 8/1041")
b.idx = 0
b.walking = True
rt = {(8, 1040)}
b._round_left = lambda: (2.5, 5.0)
check("2.5 s left, the way out is a locked door: wait for the next round", b._round_wait(b.path.steps[0], rt))
b._rt_hold = None
b.path.steps[1] = S((8, 1069), "S")               # (out by the south door — also a door)
check("…a door south too: still waits", b._round_wait(b.path.steps[0], rt))
b._rt_hold = None
b._round_left = lambda: (4.6, 5.0)
check("a round just went off: in we go", not b._round_wait(b.path.steps[0], rt))

# no blesses / 'st' while crossing
b._boss_passing = ((8, 1040), [], time.time())
check("crossing a boss room: counted as crossing", b._crossing_runthru())
st.buffs = [{"enabled": True, "cast": "pilg", "on_msg": "blessed"}]
st.bless_st_timers = True
sent.clear()
r = b.buffs_tick([], [])
check(f"…buffs_tick sends nothing ({sent})", not r and not sent)
b._boss_passing = None
b.st.candidates = [(1, 1)]
b._runthru_rooms = lambda: set()
check("not crossing anything: free to bless", not b._crossing_runthru())
print("ALL PASS" if ok else "SOME FAILED")
sys.stdout.flush()
os._exit(0 if ok else 1)
