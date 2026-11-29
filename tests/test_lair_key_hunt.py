"""0.8.227.10 (Dan: "why is miserable pvp stopped walking... it just needs to hunt for a key.... this thing stops
walking way too often with no reason given"). Go to Balthazar needs the black serpent key — dark monk 20%, and MME
has no spawn room for dark monks, only lairs. The errand walked to one lair (2/323), killed the one monk there, and
stood 'Idle' waiting for that lair to fill. It goes round all the lairs now, fighting the monks (Eco or not)."""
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
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g, w, er = s.bot, s.state, s.world, s.bot.errands
g.level = 52
g.candidates = [(1, 311)]
key = w.item_names["black serpent key"]["num"]
src = er.source_for(key, toward=(2, 2577))
check(f"the key's source is a farm round the dark monk lairs ({src and (src['kind'], src['what'])})",
      src and src["kind"] == "farm" and len(src.get("rooms") or []) > 1)
check(f"…its rooms are the lairs ({src and src.get('rooms')})", src and all(w.room(k) for k in src["rooms"]))
check("…and it knows the dark monk", src and (src.get("mon") or {}).get("name") == "dark monk")
# in a lair with nobody there: on to the next one (not stand Idle)
gone = []
b.goto_bg = lambda room, done=None, **k: gone.append(room)
er.active = {"todo": [dict(src)], "then": (type("MP", (), {"title": "Go to 2/2577", "steps": []})(), False),
             "at": None, "tries": 0, "target": (2, 2577), "after": None}
g.candidates = [src["rooms"][0]]
g.view = RoomView("Dragon's Teeth Hills", ["north", "south"]); g.view.monsters = []
b.walking = False
b._cool = {}
sent = []
b.send = lambda c, late_ok=False: sent.append(c)
er.tick()
check(f"empty lair: walks on to the next lair ({gone})", gone and gone[0] in src["rooms"][1:])
check(f"…status says why ({b.status})", "black serpent key" in b.status)
check("…and the dark monk is a hunt target (fought even under Eco)", (b.hunt_target or {}).get("name") == "dark monk")
# Dan: "across the board for anything it needs to farm — black serpent key, black star key etc."
g.candidates = [(1, 311)]
er.active = None
star = er.source_for(w.item_names["black star key"]["num"])
check(f"the black star key: a loop too ({star and (star['kind'], len(star.get('rooms') or []))})",
      star and star["kind"] == "farm" and len(star["rooms"]) > 1)
tank = er.source_for(w.item_names["pewter tankard"]["num"])
check(f"a monster with spawn rooms (the barmaid's tankard): loops them too ({tank and (tank['kind'], tank.get('rooms'))})",
      tank and tank["kind"] == "farm" and len(tank["rooms"]) > 1)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
