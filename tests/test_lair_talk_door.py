"""Dan, 12-12 (Omniverse): Go to 9/1425 Mystical Chambers stopped at 9/1423 — "the door west is locked" (1000
picklocks/strength). The shadow guards there open it: 'ask guard passage' (morukai / orfeo / phoenix / prophecy) with
PhoenixQuest 4. They're the room's lair, not its NPC, so their talk was never read. A lair monster's talk now opens
doors (not teleports)."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot.worlddb import WorldDB
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
for db in ("Paradigm.db", "Stock.db"):
    w = WorldDB(os.path.join(here, "mudpilot", "bundled", db))
    acts = w.room((9, 1423)).exits["W"].actions
    check(f"{db}: 9/1423 west door opens with 'ask guard …' ({acts})",
          acts and acts[0]["cmds"][0].startswith("ask guard "))
    rt = w.route((9, 1424), (9, 1425))
    check(f"{db}: a route to 9/1425 goes through it ({[e.dir for e in rt or []]})", rt and rt[-1].to == (9, 1425))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
