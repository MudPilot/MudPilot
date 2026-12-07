"""Doors and item errands hunt (2026-12-06). Party Miserable's Go to the guardian golem (1/1797) on 12-05 22:07:
  1. '(Key: 475 [or any picklocks])' (1/1789 E) with picklocks 0 was planned as "will try picking" — 242 rooms on,
     'The door is locked.', then back for the green metal key. 'any picklocks' needs some picklocks.
  2. '(Key: 476)' (1/1794 E, no picklocks/strength at all) with 'Bash key doors' on: "will try picking/bashing",
     20 bashes (-41 HP), then the werewolf run for the large iron key anyway. Its key is fetched first now; with no
     key to be had 'Bash key doors' still walks and tries it.
  3. errands.source_for weighed only the 12 lairs nearest by room NUMBER: from Silvermere the 12 lowest magma golem
     lairs (16/1902-1945) are all behind the magma key's own doors → "can't fetch magma key" with 100+ lairs in reach.
  4. Planned with every item, the way round a boss (the dark-elf archmage) used the amber talisman, which nothing
     gives → "Not walking 'Go to 8/461': … can't fetch amber talisman"."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import Step, path_from_route
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_level = 55
st.auto_get_items = True; st.bash_key_doors = True; st.check_needed_items = True; st.bash_doors_first = True
st.char_class = "Mage"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
s.on_alert = lambda m: None
s.on_no_route = lambda m: None
g, b, w = s.state, s.bot, s.world
g.level, g.picklocks, g.strength, g.max_hp, g.hp = 55, 0, 60, 800, 800
g.max_hp_read = True
g.carrying, g.keys = "astral staff (Weapon Hand)", ""
g.inv_seq += 1
g.inv_at = float("inf")
s.route_char()


def reset():
    try:
        b.stop("Stopped by you")
    except Exception:
        pass
    b.errands.active = None
    b._way_memo = {}
    logs.clear(); sent.clear()


# ---- 1. '[or any picklocks]' with picklocks 0
gm = w.room((1, 1789)).exits["E"]
check(f"1/1789 E is an 'any picklocks' door ({gm.etype})", "any picklocks" in gm.etype)
check("…picklocks 0: you can't pick it yourself", b.door_doable(gm) is False)
g.picklocks = 12
check("…some picklocks: you can", b.door_doable(gm) is True)
g.picklocks, g.strength = 0, 0
check("…stats not read yet: as before (yes)", b.door_doable(gm) is True)
g.picklocks, g.strength = 0, 60
reset()
mp = path_from_route(w, (1, 1789), [gm], name="Go to 1/1790 Stone Passageway")
check(f"path_needs: the green metal key is a must ({b.path_needs(mp)})", (475, False) in b.path_needs(mp))
g.candidates = [(1, 1789)]
b.goto((1, 1790))
todo = [w.item_name(t["num"]) for t in (b.errands.active or {}).get("todo", [])]
check(f"Go to past it: fetches the green metal key first ({todo})", "green metal key" in todo)
check("…no 'will try picking/bashing'", not any("will try picking" in l for l in logs))

# ---- 2. '(Key: 476)': only the key
li = w.room((1, 1794)).exits["E"]
check(f"1/1794 E is key-only ({li.etype})", li.etype.strip() == "(Key: 476)")
reset()
mp = path_from_route(w, (1, 1794), [li], name="Go to 1/1810 Gigantic Cavern")
check(f"path_needs with 'Bash key doors' on: the key is a must ({b.path_needs(mp)})", (476, False) in b.path_needs(mp))
g.candidates = [(1, 1794)]
b.goto((1, 1810))
todo = [w.item_name(t["num"]) for t in (b.errands.active or {}).get("todo", [])]
check(f"Go to past it: fetches the large iron key first ({todo})", "large iron key" in todo)
check("…no 'will try picking/bashing'", not any("will try picking" in l for l in logs))
# no key to be had: 'Bash key doors' still walks and tries it
reset()
real_sf = b.errands.source_for
b.errands.source_for = lambda num, *a, **k: None if num == 476 else real_sf(num, *a, **k)
b.goto((1, 1810))
check(f"no source for the key: walks anyway with 'Bash key doors' on ({logs[-2:]})",
      b.walking and any("walking anyway" in l for l in logs))
reset()
st.bash_key_doors = False
b.goto((1, 1810))
check(f"…and with it off: doesn't go ({logs[-1:]})", not b.walking and any("you need large iron key" in l for l in logs))
st.bash_key_doors = True
b.errands.source_for = real_sf
# at the door (an old path walking into it): the key run before any bash
reset()
b._locked_dir = "E"; b._lock_tries = {"E": 0}; b._unlocked = None; b._lock_room = (1, 1794)
g.candidates = [(1, 1794)]
b.walking, b.path = True, type("P", (), {"steps": [Step("E", 0, "E", [], (1, 1794), (1, 1810))], "title": "old path",
                                         "is_loop": False, "filename": "", "needed_item": "", "resolved": True})()
b.idx = 0
b._door_wait_until = 0
try:
    b.walk([], True)
except Exception as e:
    print("walk:", e)
check(f"at the key-only door: no bash ({sent[:3]})", not any("bash" in c for c in sent))
todo = [w.item_name(t["num"]) for t in (b.errands.active or {}).get("todo", [])]
check(f"…off for the large iron key instead ({todo})", "large iron key" in todo)
b.walking, b.path = False, None
reset()

# ---- 3. a dropper's lairs: the ones you can walk to
g.candidates = [(1, 1)]
src = b.errands.source_for(1265, frm=(1, 1))
check(f"magma key from Silvermere: a source ({(src or {}).get('what')})", src is not None)
check("…in a lair you can walk to", src is not None and tuple(src["room"]) in w.dist_map(
    (1, 1), level=b.route_level(), have=set(b.every_item()) - {1265}, avoid=b.avoid_set() or None))
near = b.errands.source_for(1265, frm=(16, 2083))
check(f"…and still from beside its door ({(near or {}).get('room')})", near is not None)

# ---- 4. round a boss, never on an item nothing gives
reset()
held = set(b.held_items() or ())
g.candidates = [(1, 1)]
r = b.keyed_route((1, 1), (8, 461))
need = {w.item_name(n) for n in b._route_items((1, 1), r or [], held)}
check(f"Go to 8/461 (Black Steel Gate) planned with every key: not on the amber talisman ({sorted(need)})",
      r is not None and "amber talisman" not in need)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
