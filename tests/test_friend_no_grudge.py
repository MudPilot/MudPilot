"""Grimor 12-23 (0.8.310): emerald guardians set to Friend slashed Dimebag; a minute later Grimor walked back into
their room alone and MudPilot opened with 'aa emerald guardian' and died. A Friend is fought back only while it's on
you, or a few seconds after it went for a party member."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DEFAULT_BOARD", "Main")
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda *a, **k: None; st.my_name = "Grimor"
s = Session(st); s._no_log_file = True
b, g = s.bot, s.state
b._learn_aggressive = lambda *a, **k: None
rec = {"name": "emerald guardian", "align": 2, "exp": 1, "hp": 350, "num": 519}
g.candidates = [(15, 926)]
g.view = RoomView("Normal Green House Room", {"E"}, [("emerald guardian", rec)], [], [], time.time())
g.party = {"Grimor": {}, "Dimebag": {}}
check("Friend by default: not attacked", not b.attackable())
b._note_aggro("The emerald guardian slashes Dimebag for 25 damage!")
check("it went for a party member just now: fought back", b.attackable())
b._aggro["emerald guardian"] -= 60
check("a minute later, walking back in: left alone", not b.attackable())
b._note_aggro("The emerald guardian slashes you for 14 damage!")
check("it swings at you: fought back", b.attackable())
st.monster_attitude = {"emerald guardian": "enemy"}
b._aggro = {}
check("set to Enemy: attacked as before", b.attackable())
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
