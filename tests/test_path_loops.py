"""path_loops (2026-11-29 walk sweep): 1/2738 → 7/1174 Black Fortress and 1/1641 → 7/1136 walked the sure 275-room
way on Nov 23; now they farmed dark cultists for the black star key (10%) round Dark Cavern. A lair round is kind
'farm' since 0.8.227.10 and Bot._item_cost only priced the extra kills for kind 'monster', so the key cost just
its detour. Dan (2026-10-28): a sure way beats a 10% cultist drop. Also (newplayer hunt D2): an errand that turned
combat on to get its item turns it back off when it ends."""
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
st.auto_get_items = True; st.check_needed_items = True
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g, w, er = s.bot, s.state, s.world, s.bot.errands
g.level = 47

# ---- the price of a rare drop, farm or single monster room
real = er.source_for
def fake(kind, pct, dist):
    src = {"num": 1, "kind": kind, "room": (1, 1), "dist": dist}
    if kind == "farm":
        src.update(what="hunt dark cultist round 12 of its rooms for the black star key",
                   drop=f"drop: dark cultist {pct}% (its lair)")
    else:
        src["what"] = f"drop: dark cultist {pct}%"
    er.source_for = lambda n, toward=None, **k: dict(src)
for kind in ("farm", "monster"):
    fake(kind, 10, 268)
    c = b._item_cost(1, (7, 1174))
    check(f"{kind}, 10% drop, 268-room detour: costs more than the sure 275-room way ({c})", c and c > 275 * 1.5)
    fake(kind, 50, 19)
    c = b._item_cost(1, (1, 9462))
    check(f"{kind}, 50% drop (the shovel), 19 rooms: still cheap ({c})", c is not None and c < 80)
fake("shop", 0, 40)
check("a shop item: just the detour", b._item_cost(1, (1, 1)) == 40)
er.source_for = real

# ---- the real map: from 1/2738 (was: the 275-room way beats farming the black star key — Dan, 12-21: "always get a
# black star key and go through black house door"; the Slum's cultist lairs by the door are nearest by the walk now)
star = w.item_names["black star key"]["num"]
g.candidates = [(1, 2738)]
src = er.source_for(star, toward=(7, 1174))
check(f"black star key from 1/2738: a farm round ({src and (src['kind'], src.get('dist'), src.get('drop'))})",
      src and src["kind"] == "farm" and "10%" in (src.get("drop") or ""))
# (12-21: a farm round 2+ lairs is priced by its laps — the lairs' cultists a lap, the lap's walk — not 25 rooms a
#  kill; still dearer than the walk alone, never dearer than the old price)
c_ = b._item_cost(star, (7, 1174)) or 0
check(f"…priced with its kills ({c_}, {len(src['rooms'])} lairs by the Black House door)", src["dist"] < c_ <= src["dist"] + 225
      and (1, 1224) in src["rooms"])
lvl = b.route_level()
avoid = (frozenset(b.avoid_set()) | b._dry_keep((7, 1174))) or None
keyed = w.route((1, 2738), (7, 1174), level=lvl, have={star}, avoid=avoid)
plain = w.route((1, 2738), (7, 1174), level=lvl, have=set(), avoid=avoid)
check(f"there's a key way ({keyed and len(keyed)}) and a keyless way ({plain and len(plain)})", keyed and plain)
if keyed and plain:
    g.picklocks, g.strength = 0, 40                  # (can't pick or bash the key door: the key is a must)
    b.__dict__.pop("_way_memo", None)
    need = b._route_items((1, 2738), keyed, set())
    check(f"the key way needs the black star key ({need})", star in need)
    best = b._cheapest_way((1, 2738), (7, 1174), keyed)
    check(f"_cheapest_way takes the key way ({len(best)} rooms, key way {len(keyed)}, keyless {len(plain)})",
          star in b._route_items((1, 2738), best, set()))

# ---- (12-11) 1/297 → 7/1406: the way round crosses ~27 lairs that would maul the party, the key way ~1 — farm the
# key (Dan: "THis is kinda the standard route i'd prefer it just farm a key")
g.candidates = [(1, 297)]
keyed = w.route((1, 297), (7, 1406), level=lvl, have={star}, avoid=avoid)
plain = w.route((1, 297), (7, 1406), level=lvl, have=set(), avoid=avoid)
if keyed and plain and star in b._route_items((1, 297), keyed, set()) and \
        not b._route_items((1, 297), plain, set()):
    on_key = {tuple(ex.to) for ex in keyed}
    bad = set([tuple(ex.to) for ex in plain if tuple(ex.to) not in on_key and tuple(ex.to) != (7, 1406)][:27])
    saved_fn, saved_dr = getattr(w, "danger_fn", None), b.danger_room
    w.danger_fn = lambda *a, **k: False
    b.danger_room = lambda rm: tuple(rm) in bad
    b.__dict__.pop("_way_memo", None)
    best = b._cheapest_way((1, 297), (7, 1406), keyed)
    check(f"{len(bad)} dangerous lairs on the {len(plain)}-room way: farms the key for the {len(keyed)}-room way "
          f"({len(best)})", star in b._route_items((1, 297), best, set()))
    b.danger_room = lambda rm: False
    b.__dict__.pop("_way_memo", None)
    best = b._cheapest_way((1, 297), (7, 1406), keyed)
    # (Dan, 12-21: "I would prefer that mudpilot always get a black star key and go through black house door" — the
    #  125-room key way beats the 167-room way round even with no danger on it now; was: the sure way wins)
    check(f"…with no danger on it the key way still wins ({len(best)})", star in b._route_items((1, 297), best, set()))
    w.danger_fn, b.danger_room = saved_fn, saved_dr
else:
    check(f"1/297 → 7/1406 has a key way and a keyless way ({keyed and len(keyed)}, {plain and len(plain)})", False)

# ---- combat back off when the errand that turned it on ends
gone = []
b.goto_bg = lambda room, done=None, **k: gone.append(room)
b.send = lambda c, late_ok=False: None
b._cool = {}
def start_farm():
    g.candidates = [(1, 311)]
    s_ = er.source_for(star)
    er.active = {"todo": [dict(s_)], "then": (type("MP", (), {"title": "Go to 7/1174", "steps": []})(), False),
                 "at": None, "tries": 0, "target": (7, 1174), "after": None}
    g.candidates = [s_["rooms"][0]]
    g.view = RoomView("Dark Cavern", ["north", "south"]); g.view.monsters = []
    b.walking = False
    er.tick()
st.auto_combat = False
start_farm()
check("farming turns combat on", st.auto_combat)
er.cancel("Stopped by you")
check("…and back off when the errand stops", not st.auto_combat)
st.auto_combat = True
start_farm()
er.cancel("Stopped by you")
check("combat that was on stays on", st.auto_combat)
st.auto_combat = False
start_farm()
er.active["todo"] = []                               # got it: 'Have everything — on to …'
er.tick()
check("…and off again when the item's in hand", not st.auto_combat and er.active is None)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
