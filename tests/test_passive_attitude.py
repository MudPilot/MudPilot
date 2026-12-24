"""Dan 12-24: 'Passive' monster attitude — the Rhudaur monks / the pyramid's stronghold guards attack only when
provoked. Kill one at a time (six in the room isn't 'too many'), no area spell (it'd set them all on us), and rest
with the rest of them standing there."""
import os, sys, types
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
b = s.bot
monk = {"name": "monk", "num": 9001, "align": 0, "exp": 500, "hp": 100}
orc = {"name": "orc", "num": 9002, "align": 4, "exp": 100, "hp": 50}
st.monster_attitude = {"monk": "passive"}
check("passive monsters are fair game", b.hostile(monk))
six = [("monk", monk)] * 6
s.state.max_hp, s.state.hp, s.state.max_ma, s.state.ma = 100, 100, 100, 100
st.rest_below_hp, st.rest_below_ma = 60, 0
s.state.resting = False
b._attacked_me = lambda sh: False
check("six monks: one at a time", b._passive_pick(six) == six[:1])
check("an orc here too: the orc first", b._passive_pick(six + [("orc", orc)]) == [("orc", orc)])
s.state.hp = 40
check("under the rest line: none (rest with them here)", b._passive_pick(six) == [])
s.state.hp = 70; s.state.resting = True
check("resting: still none", b._passive_pick(six) == [])
s.state.resting = False; s.state.hp = 100
b._attacked_me = lambda sh: sh == "monk"
check("one's on us: fight it whatever the HP", b._passive_pick(six) == six)
b._attacked_me = lambda sh: False
s.state.view = types.SimpleNamespace(monsters=six, exits=["N"], t=0, items=[], players=[])
check("no area spell with passive monsters here", "monk" in b._aoe_friendly())
st.monster_attitude = {"monk": "enemy"}
check("set Enemy: all six as usual", b._passive_pick(six) == six and "monk" not in b._aoe_friendly())
st.monster_attitude = {}
r = s.remote.c_passive("Dan", "stronghold guard")
check(f"@passive stronghold guard ({r})", st.monster_attitude.get("stronghold guard") == "passive")
s.remote.c_passive("Dan", "off stronghold guard")
check("@passive off stronghold guard", "stronghold guard" not in st.monster_attitude)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
