"""Min mobs 3, a room of 3: once the fight starts there, the last two get killed too (Dan, 11-28: it comet-killed one and
walked off from the other two)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.min_mobs = 3
s = Session(st); s._no_log_file = True
b, g = s.bot, s.state
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
A, B = (13, 503), (13, 504)
def mobs(n): return [("ironshell crab", {}) for _ in range(n)]
def rng(n): return st.min_mobs <= n
t = time.time()
g.candidates = [A]
check("room of 2, fresh: walks past", not b._finish_room(mobs(2), rng(2), t))
check("room of 3: fights", b._finish_room(mobs(3), rng(3), t + 1))
check("one dead, 2 left: keeps fighting", b._finish_room(mobs(2), rng(2), t + 5))
check("…1 left: keeps fighting", b._finish_room(mobs(1), rng(1), t + 9))
b._finish_room([], False, t + 12)
check("room clear a while, 2 wander in: back to min mobs", not b._finish_room(mobs(2), rng(2), t + 20))
b._finish_room(mobs(3), True, t + 30)
g.candidates = [B]
check("next room, 2 there: walks past", not b._finish_room(mobs(2), rng(2), t + 31))

# ---- meditating, a lone crab swings and misses: that's being attacked (Dan, 11-28)
from types import SimpleNamespace as NS
b._attacked_at = 0
g.candidates = [A]
g.view = NS(monsters=[("scorpion crab", {})], items=[], t=time.time())
b._note_aggro("The scorpion crab lunges at you, but you dodge out of the way!")
check("a miss counts as being attacked", time.time() - b._attacked_at < 2)
b._attacked_at = 0
b._note_aggro("The scorpion crab smiles at you.")
check("a smile doesn't", b._attacked_at == 0)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
