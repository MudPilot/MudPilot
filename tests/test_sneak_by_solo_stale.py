"""(report 12-13) Sneak by, solo after the party broke: a member seen walking in while still partied mustn't keep
"X isn't sneaking — the party can't sneak by" going once you're on your own (it backstabbed a small shade)."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Rogue"; st.auto_combat = True
s = Session(st); s._no_log_file = True
b, g = s.bot, s.state
b.log = lambda m, *a, **k: None
b._held_now = lambda: False
b._bs_pending = lambda *a: False
shade = ("small shade", {"name": "small shade", "abils": {}, "exp": 100, "hp": 50})
g.max_hp = g.hp = 600
st.sneak_by = True; b.walking = True; g.sneaking = True; g.candidates = [(1, 1)]
g.member_loud = {"revolution": [time.time() - 60, time.time() - 30, time.time() - 5]}
g.party = {"Rogue": {}, "Revolution": {}}
g.view_seq = 1
check("partied with a loud member: fights", b._sneak_by_filter([shade], False) == [shade])
g.party = {}
g.view_seq = 2
check("solo now (party empty): sneaks past", b._sneak_by_filter([shade], False) == [])
g.party = {"Rogue": {}, "Miserable": {}}
g.view_seq = 3
check("a new party without them: sneaks past", b._sneak_by_filter([shade], False) == [])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
