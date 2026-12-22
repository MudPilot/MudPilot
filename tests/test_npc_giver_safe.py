"""(Dan 12-21) Omni killed the sleazy shopkeeper (8/486): MME calls him evil, but he trades the glowing key for the
opal brooch ('ask shopkeeper brooch') and is worth 0 exp. An item-giving 0-exp NPC is never started on."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.worlddb import WorldDB
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.auto_combat = True
s = Session(st); s._no_log_file = True
s.world = WorldDB(os.path.join(HERE, "mudpilot", "bundled", "Stock.db"))
b, gs, w = s.bot, s.state, s.world
gs.set_room((8, 486))
shop = w.monsters[348]
check("MME: evil, 0 exp, gives the glowing key", shop["align"] == 2 and shop["exp"] == 0 and 348 in b._giver_npcs())
gs.view = RoomView("Musty Store", {"E"}, [("sleazy shopkeeper", shop)], [], [], 0.0)
mobs = b.attackable()
check(f"not attacked ({mobs})", not any(r and r.get("num") == 348 for _s, r in mobs))
st.monster_attitude = {"sleazy shopkeeper": "enemy"}
mobs = b.attackable()
check(f"marked Enemy: attacked ({mobs})", any(r and r.get("num") == 348 for _s, r in mobs))
st.monster_attitude = {}
cap = w.monsters[346]
gs.set_room((8, 530))
gs.view = RoomView("x", {"N"}, [("captain of the guard", cap)], [], [], 0.0)
check("captain of the guard (100k exp) still fought", any(r and r.get("num") == 346 for _s, r in b.attackable()))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
