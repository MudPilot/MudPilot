"""Bug hunt 2026-12-20 (danger_flee): the boss stop / boss wall / boss prep weigh the boss in the NEXT room, but
danger.fight_estimate read what you'd taken in the lair you're standing in. Standing in a lair that never hurt much
(a loop lair next to a boss), every boss looked 'under 40% of your HP: walking straight in' - and a lair that once
mauled you made every minor boss a stop."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.danger import fight_estimate
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_level = 20; st.char_class = "Mage"
st.stop_before_boss = True; st.boss_stop_pct = 40
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
g, b, w = s.state, s.bot, s.world
g.level, g.max_hp, g.hp, g.ac, g.dr = 20, 200, 200, 20, 2
g.known_spells = ["mmis", "magm"]
d = s.danger
real_obs = d.observed
d.observed = lambda room: None                           # (pick the bosses on MME's numbers alone)

# a boss that would maul a level 20 (no fights seen in its room)
byr = w.bosses_by_room()
boss_room, boss = None, None
for k, recs in byr.items():
    r = w.room(k)
    recs = [x for x in recs if x.get("exp", 0) > 0 and b.hostile(x)]
    if r and recs and not r.lair and fight_estimate(d, recs) > g.max_hp * 2:
        boss_room, boss = k, recs
        break
check(f"a hard boss found ({boss and boss[0]['name']} at {boss_room})", boss_room is not None)
lair = next(k for k, r in w.rooms.items() if r.lair and k != boss_room)
g.candidates = [lair]                                    # standing in a lair…
d.observed = lambda room: 1 if tuple(room) == tuple(lair) else None   # …that has only ever scratched us
check(f"standing in {lair}: st.room is the lair", tuple(g.room or ()) == tuple(lair))
check("the boss in the next room is still a stop (not the lair's 1 damage)", bool(b._boss_stops(boss_room)))
check("and a wall for routes", bool(b._boss_avoids(boss_room, set())) if hasattr(b, "_boss_avoids") else True)
try:
    check("fight_estimate with room= reads that room", fight_estimate(d, boss, room=boss_room) > g.max_hp * 2)
except TypeError:
    check("fight_estimate takes room=", False)
check("fight_estimate without room= still reads where you stand", fight_estimate(d, boss) < 2)

d.observed = lambda room: None
# the other way round: a lair that mauled us doesn't make a weak boss a stop
weak_room, weak = None, None
for k, recs in byr.items():
    r = w.room(k)
    recs = [x for x in recs if x.get("exp", 0) > 0 and b.hostile(x)]
    if r and recs and not r.lair and 0 < fight_estimate(d, recs) < g.max_hp * 0.2:
        weak_room, weak = k, recs
        break
if weak_room:
    d.observed = lambda room: 5000 if tuple(room) == tuple(lair) else None
    check(f"a weak boss ({weak[0]['name']}) isn't a stop because the lair you stand in hurt", not b._boss_stops(weak_room))
else:
    print("PASS (no weak boss on this map to check the other way)")
d.observed = real_obs
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
