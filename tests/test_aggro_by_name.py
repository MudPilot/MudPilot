"""0.8.227.42 report: "after manually attacking a non-hostile, mudpilot starts automatically attacking other mobs by
that name". He cast at one male slave; it punched back, and for 2 minutes every male slave — the other five in that
room, then a lone one two streets away — counted as attacking us. Now: this room only, and the fight's end clears it."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
b.log = lambda m, *a, **k: None
slave = w.monster_names.get("male slave")
check("male slave is in the map data and not hostile", slave is not None and not b.hostile(slave))
quarters, street = (16, 379), (16, 378)
g.candidates = [quarters]
g.view = RoomView("Slaves' Quarters", ["north", "south"]); g.view.monsters = [("male slave", slave)] * 6
b._note_aggro("The male slave throws a punch at you, but you dodge it!")
check("the one swinging at you is fought back", b._attacked_me("male slave"))
b._attack_cmd = None
for ln in ("The male slave gets a peaceful look, then dies.", "You gain 1 experience.", "*Combat Off*"):
    b.note_line(ln)
check(f"fight over: the other slaves aren't 'attacking us' ({getattr(b, '_aggro', {})})", not b._attacked_me("male slave"))
check(f"…so nothing to attack in the quarters ({len(b.attackable())})", not b.attackable())
# a swing in one room doesn't make the same name in the next room an attacker
b._note_aggro("The male slave throws a punch at you, but you dodge it!")
g.candidates = [street]
g.view = RoomView("Forest Street", ["north", "south"]); g.view.monsters = [("male slave", slave)]
check("a lone male slave on another street isn't 'attacking us'", not b._attacked_me("male slave") and not b.attackable())
b._note_aggro("The male slave throws a punch at you, but you dodge it!")
check("…until it swings at you there", b._attacked_me("male slave"))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
