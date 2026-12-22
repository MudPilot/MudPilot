"""Dan, 2026-12-21 (Omni party, Stock board): "I would prefer that mudpilot always get a black star key and go through
black house door rather than go through stone tunnels... it's easy to get a black star key it just needs to kill a few
cultists". 18:15: Go to 7/1008 Luxurious Room from 10/271, No to the Black Wasteland prompt — the party walked 397
steps through the Stone Tunnel ankheg lair (2/2696). The way round an avoided area never weighed a key the party could
fetch (169 rooms through the Black House door, 1/1224 E), and a 7% cultist drop was priced at 25 rooms a kill."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_level = 40
st.auto_get_items = True; st.check_needed_items = True; st.bash_key_doors = True; st.bash_doors_first = True
st.char_class = "Mage"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
s.state.inv_at = float("inf")
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
g, b, w = s.state, s.bot, s.world
logs = []
b.log = lambda m, *a, **k: logs.append(m)
g.level, g.picklocks, g.strength, g.max_hp, g.hp = 40, 0, 80, 322, 322
g.carrying, g.keys = "icehammer (Two handed)", "dragon key, ruby key"
g.inv_seq += 1
g.party = {"Miserable": {}, "Dimebag": {}, "Tank": {}, "Tommy": {}}
info = {"Tommy": {"lvl": 24, "hp": 257, "ac": 20, "kit": [191, 1000]},
        "Tank": {"lvl": 20, "hp": 293, "ac": 59, "dr": 15, "kit": [191, 487]},
        "Dimebag": {"lvl": 26, "hp": 259, "ac": 37, "kit": [191, 214, 831, 1000]}}
s.partysync.members = lambda: ["Dimebag", "Tank", "Tommy"]
s.partysync.info = lambda: info
s.comeback.leading = lambda: True
s.route_char()
start, tgt, door = (10, 271), (7, 1008), (1, 1224)
KEY = w.item_names["black star key"]["num"]
g.candidates = [start]


def through_door(r):
    prev = start
    for ex in r or []:
        if prev == door and ex.to == (1, 1313):
            return True
        prev = tuple(ex.to)
    return False


def show(r):
    return f"{len(r or [])} steps, door {through_door(r)}, 2/2696 {any(ex.to == (2, 2696) for ex in r or [])}"


def fresh():
    for k in ("_way_memo", "_shortcut_no"):
        b.__dict__.pop(k, None)


asked = []
r = b.plan_route(start, tgt, lambda *a: (asked.append(a), False)[1])
check(f"the route prompt was about Black Wasteland ({asked})", asked and asked[0][2] == "Black Wasteland")
check(f"No to Black Wasteland: through the Black House door with the key, not the Stone Tunnels ({show(r)})",
      r and through_door(r) and not any(ex.to == (2, 2696) for ex in r))
check(f"…it needs the black star key ({sorted(b._route_items(start, r, set()))})",
      KEY in b._route_items(start, r, b.held_items() or set()))
check("…no chance jumps (the Building Rooftops)", b._jumps(r, tgt) == 0)
check(f"…and says so ({[m for m in logs if 'black star key' in m][:1]})",
      any("shortcut opens with black star key" in m for m in logs))
fresh()
r2 = b.plan_route(start, tgt, None)           # partyflags' re-plan: nobody to ask, the 'No' remembered
check(f"the re-plan (quest flags) keeps the door way ({show(r2)})", r2 and through_door(r2))
src = b.errands.source_for(KEY, tgt)
check(f"the key's source: a farm round the Slum's cultist lairs ({src and (src['kind'], src.get('rooms'))})",
      src and src["kind"] == "farm" and (1, 1224) in src["rooms"] and len(src["rooms"]) >= 3)
cost = b._item_cost(KEY, tgt)
check(f"…priced by the lap (~{cost:.0f} rooms with the 14 kills a 7% drop takes — not 169 + 13 x 25)",
      cost is not None and cost < 169 + 13 * b.KILL_ROOMS - 100)
# the Go to itself: the key is planned up front — party asked first, then the farm
fresh()
b.goto(tgt)
todo = (b.errands.active or {}).get("todo", [])
kinds = [(t["kind"], w.item_name(t["num"])) for t in todo]
check(f"Go to plans the key up front: a farm round the cultist lairs ({kinds})", ("farm", "black star key") in kinds)
mp = (b.errands.active or {}).get("then", (None,))[0]
rooms = [x.room for x in getattr(mp, "steps", []) or []]
check(f"…then the walk goes through the door ({len(rooms)} steps)",
      any(a_ == door and b_ == (1, 1313) for a_, b_ in zip(rooms, rooms[1:])) and (2, 2696) not in rooms)
sent.clear(); b._cool.clear()
b.errands.tick()
check(f"…asking the party for one first ({[c for c in sent if '@have' in c]})",
      "/Dimebag @have black star key" in sent and "/Tommy @have black star key" in sent)
b.stop() if hasattr(b, "stop") else None
b.errands.active = None
# a member is known to carry one: no detour priced at all, the door way still
info["Tank"]["kit"] = [191, 487, KEY]
fresh()
check("a member's key: costs nothing to get", b._item_cost(KEY, tgt) == 0.0)
r3 = b.plan_route(start, tgt, None)
check(f"…and the way is the door ({show(r3)})", r3 and through_door(r3))
info["Tank"]["kit"] = [191, 487]
# 13:08 the same day: '⟳ Loop' to 7/1367 from the Blue Tower 1/2327 — the farm was the 12 lairs nearest by room NUMBER
# (the Dark Caverns past the Stone Tunnels), not the Slum's four by the door; the way round won
fresh()
g.candidates = [(1, 2327)]
src2 = b.errands.source_for(KEY, (7, 1367))
check(f"from 1/2327 the farm is the Slum's lairs by the door ({src2 and src2.get('rooms')})",
      src2 and (1, 1224) in (src2.get("rooms") or []))
r4 = b.plan_route((1, 2327), (7, 1367), None)
prev, thru = (1, 2327), False
for ex in r4 or []:
    thru |= prev == door and ex.to == (1, 1313)
    prev = tuple(ex.to)
check(f"…and the Go to goes through the Black House door ({len(r4 or [])} steps)", thru)
# other doors untouched: the mammoth rule (a bought mine pass beats a farmed key) is test_black_house_door's
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
