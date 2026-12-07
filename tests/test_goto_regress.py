"""goto_regress 2026-12-06: WorldDB.class_bounced works its answer out once per (room spell, map), not once per room —
13,638 Paradigm spell rooms share 190 of them; per room it cost the first big Go to ~3.8 s. Same walls as before."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import mmetext
from mudpilot.worlddb import WorldDB

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = 0


def check(name, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        fails += 1


w = WorldDB(os.path.join(here, "mudpilot", "bundled", "Paradigm.db"))
calls = [0]
real = mmetext.run


def counting(*a, **k):
    if len(a) > 2 and a[2] and str(a[2][0]).startswith("cast "):
        calls[0] += 1                                         # (top-level runs only: it recurses into sub-blocks)
    return real(*a, **k)


mmetext.run = counting
try:
    w.char = {"class": 12, "party_classes": [13]}             # party Miserable (Mage) + Revolution (Druid)
    rooms = [k for k, v in w.room_spells.items() if v]
    walls = {k for k in rooms if w.class_bounced(k)}
    check(f"spell textblocks run once per spell+map, not per room ({calls[0]} runs for {len(rooms)} rooms)",
          0 < calls[0] <= 400 < len(rooms))
    check("Mage/Druid: battle filter 17/2991 is a wall", (17, 2991) in walls)
    check("Mage/Druid: magic filter 17/2995 stays open", (17, 2995) not in walls)
    check("Mage/Druid: 33 walls on Paradigm", len(walls) == 33)
    w.char = {"class": 1}                                     # Warrior
    w.__dict__.pop("_bounce_cls", None)
    n = calls[0]
    check("Warrior: magic filter 17/2995 is a wall", w.class_bounced((17, 2995)))
    check("Warrior: battle filter 17/2991 is open", not w.class_bounced((17, 2991)))
    check("another class reuses the per-spell answers (no new textblock runs)", calls[0] == n)
    w.char = {"class": 12, "gate_any": True}
    check("gate_any: never a wall", not w.class_bounced((17, 2991)))
finally:
    mmetext.run = real

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
