"""0.8.227.10 (Dan, 2026-11-27): the Wooden Hut (17/2586) has two Enigma Lords — the hostile one (#921, 2M exp) and a
friendly one (#755, 3 HP) that turns into another hostile one at the first point of damage. "The hostile one
automatically gets attacked first." The friendly one is never attacked (even after his twin hit us under the same
name) nor caught in an area spell, so you can talk to him yourself ("I'd rather just ask him what I need to ask him
manually")."""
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
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
st.auto_combat = st.auto_nuke = True; st.use_area_min = True; st.multi_min_mobs = 2; st.aoe_safety = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
ROOM = (17, 2586)
check(f"the Wooden Hut's NPC is the friendly Enigma Lord ({w.rooms[ROOM].npc})", int(w.rooms[ROOM].npc) == 755)
g.candidates = [ROOM]
v = RoomView("Wooden Hut", set()); v.monsters = [("Enigma Lord", None), ("Enigma Lord", None)]
v.monsters = [(sh, w.identify_monster(sh)) for sh, _ in v.monsters]
g._resolve_monsters(v)
nums = [r["num"] for _sh, r in v.monsters]
check(f"two Enigma Lords here: the twin and the NPC, not two NPCs ({nums})", nums == [921, 755])
g.view = v
b.s.state.candidates = [ROOM]
check(f"we're in the Wooden Hut ({g.room})", g.room == ROOM)
b._note_aggro("The Enigma Lord kicks you in the stomach for 40 damage!")
att = [r["num"] for _sh, r in b.attackable()]
check(f"only the hostile one is fought, though 'Enigma Lord' hit us ({att})", att == [921])
check(f"no area spells with the friendly one here ({b.aoe_blocked()})", bool(b.aoe_blocked()) and not b.area_ok(2))
# the hostile one dies: the look shows the friendly one alone
v2 = RoomView("Wooden Hut", set()); v2.monsters = [("Enigma Lord", w.identify_monster("Enigma Lord"))]
g._resolve_monsters(v2); g.view = v2
check(f"…then the one left is the NPC ({v2.monsters[0][1]['num']})", v2.monsters[0][1]["num"] == 755)
check(f"…and isn't attacked, though 'Enigma Lord' hit us a moment ago ({b.attackable()})", not b.attackable())
st.attack_neutral = True; st.skip_zero_exp = False
check("…not even with neutral and 0-exp monsters on", not b.attackable())
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
