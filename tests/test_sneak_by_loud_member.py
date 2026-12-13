"""Dan, 12-12: "if he's dragging a non sneaker sneak by mode should essentially function exactly as combat on would
since the party cant sneak by" — a ranger sneaking by with a cleric that walked in seen 491 times: the monsters saw
the party anyway. A member seen walking in 3 times in 2 minutes isn't sneaking: sneak by fights everything."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Ranger"; st.auto_combat = True
s = Session(st); s._no_log_file = True
b, g = s.bot, s.state
logs = []
b.log = lambda m, *a, **k: logs.append(m)
b._held_now = lambda: False
b._bs_pending = lambda *a: False
orc = ("orc", {"name": "orc", "abils": {}, "exp": 100, "hp": 50})
g.max_hp = g.hp = 300
g.party = {"Ranger": {}, "Cleric": {}}
st.sneak_by = True; b.walking = True; g.sneaking = True; g.candidates = [(1, 1)]
check("sneaking, member not seen: walks past", b._sneak_by_filter([orc], False) == [])

s.state.member_loud = {"cleric": [time.time() - 30]}
g.view_seq = 1
check("seen once (a failed sneak): still walks past", b._sneak_by_filter([orc], False) == [])
s.state.member_loud = {"cleric": [time.time() - 90, time.time() - 50, time.time() - 5]}
g.view_seq = 2
check("seen walking in 3 times in 2 min: fights", b._sneak_by_filter([orc], False) == [orc])
check(f"…and says why ({logs[-1:]})", any("isn't sneaking" in l and "can't sneak by" in l for l in logs))
s.state.member_loud = {"cleric": [time.time() - 400, time.time() - 300, time.time() - 200]}
g.view_seq = 3
check("long ago: walks past again", b._sneak_by_filter([orc], False) == [])
s.state.member_loud = {"ranger": [time.time() - 3] * 3}
g.view_seq = 4
check("me (never 'walks in' for myself) doesn't count", b._sneak_by_filter([orc], False) == [])

# the arrival line itself is noted by gamestate
s.state.member_loud = {}
from mudpilot.ansi import Style
for _ in range(3):
    s._line([("Cleric walks into the room from the east.", Style())])
check(f"gamestate notes 'Cleric walks into the room' ({getattr(g, 'member_loud', None)})",
      len((g.member_loud or {}).get("cleric", [])) == 3)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
