"""Paths recorded before the board renamed rooms (bug hunt 2026-12-20, megamud_import). Paradigm renamed whole
stretches — 'Shrouded Mesa' rooms, the Dragon's Fang tunnels, 'Marshland' → 'Overgrown Path', 'Misty Swamp Path' →
'Misty Bog' — so the room-name part of MegaMUD's hash (first 3 digits) differs while the exits part (last 5) and every
move still line up. Each such step counted as a slip; after two the path was "steps don't line up": 20 library paths
(SMLGLOOP, DTE4LOOP, STONLOO2, BLMOLOOP…) were never matched, so they couldn't be walked to or re-anchored.
Fixtures: two of Winterhawk's loops whose labels name their MME room."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot.worlddb import WorldDB
from mudpilot import megamud_files as M
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

w = WorldDB(os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); w.load()
fx = os.path.join(here, "tests", "fixtures", "mp")
for fn, room in (("SMLGLOOP.mp", (16, 10763)), ("DTE4LOOP.mp", (5, 2885))):
    mp = M.read_mp(os.path.join(fx, fn))
    res = M.resolve_path(w, mp)
    check(f"{fn} matches ({mp.resolve_note})", res)
    if not res:
        continue
    check(f"{fn} starts and ends in {room[0]}/{room[1]}, the room its label names "
          f"({mp.steps[0].room} → {mp.steps[-1].dest})", mp.steps[0].room == room and mp.steps[-1].dest == room)
    check(f"{fn}: no guessed moves", not mp.bridges)
    renamed = [i for i, s in enumerate(mp.steps) if w.room(s.room).mega_hash[:3] != s.hash[:3]]
    check(f"{fn}: renamed steps keep their exits part ({len(renamed)} of {len(mp.steps)})",
          renamed and all(w.room(mp.steps[i].room).mega_hash[3:] == mp.steps[i].hash[3:] for i in renamed))
    # knocked off mid-loop in a renamed room: it can be re-anchored there
    j = renamed[len(renamed) // 2]
    want = [(s.room, s.dest) for s in mp.steps]
    for s in mp.steps:
        s.room = s.dest = None
    check(f"{fn}: anchor_path from step {j} in renamed room {want[j][0]}", M.anchor_path(w, mp, j, want[j][0])
          and [(s.room, s.dest) for s in mp.steps] == want)

# still strict: a different room whose exits part also differs is a slip as before
mp = M.read_mp(os.path.join(fx, "SMLGLOOP.mp"))
for s in mp.steps[3:10]:
    s.hash = "ABC" + ("00000" if s.hash[3:] != "00000" else "00001")
check("unrelated hashes (name and exits both differ) still don't match", not M.resolve_path(w, mp))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
