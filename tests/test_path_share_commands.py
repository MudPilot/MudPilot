"""Sending a path / loop to another MudPilot (pathshare) when it has steps done where you stand or party moves (bug
hunt 2026-12-20, megamud_import). Encoded over all 4,463 library paths that match: 288 couldn't be rebuilt on the other
side — "my map has no ''" (a stay step: the Tomb Loop's 'pull lever', a dig loop), "my map has no 'hide 500 gold'" /
'st' / 'pro' / 'rest' / 'i', and "my map has no '@party go portal'" (the exit is 'go portal'). Now 41 (moves the
receiver's map hasn't got at all)."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot.worlddb import WorldDB
from mudpilot import megamud_files as M
from mudpilot.pathshare import encode, decode
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

w = WorldDB(os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); w.load()

# 1. a loop out and back with commands done where you stand in the middle
out = w.route((1, 1), (1, 16)); back = w.route((1, 16), (1, 1))
mp = M.path_from_route(w, (1, 1), out + back, name="Town loop")
mid = len(out)
r16 = w.room((1, 16)).mega_hash
mp.steps[mid:mid] = [M.Step(r16, 0, "hide 500 gold", [], (1, 16), (1, 16)),
                     M.Step(r16, 0, "", ["pull lever"], (1, 16), (1, 16))]
mp2, why = decode(w, encode(mp))
check(f"loop with stay steps rebuilt ({why or 'ok'})", mp2 is not None)
if mp2:
    check("same rooms walked", [s.dest for s in mp2.steps] == [s.dest for s in mp.steps if s.room != s.dest])
    j = next((i for i, s in enumerate(mp2.steps) if s.room == (1, 16)), None)
    check(f"the commands go before the move out of 1/16 ({mp2.steps[j].pre if j is not None else None})",
          j is not None and mp2.steps[j].pre[:2] == ["hide 500 gold", "pull lever"])
    check("still a loop", mp2.is_loop)

# 2. a dig loop: commands only, one room
r = w.room((1, 1))
dig = M.MPath("Dig", "MudPilot", r.mega_hash, r.mega_hash, steps=[M.Step(r.mega_hash, 0, "", ["dig", "dig"], (1, 1), (1, 1))])
d2, why = decode(w, encode(dig))
check(f"commands-only loop rebuilt ({why or 'ok'})", d2 is not None and d2.steps[0].pre == ["dig", "dig"]
      and d2.steps[0].room == (1, 1))

# 3. a real NPP portal path ('@party go portal')
p = M.read_mp(os.path.join(here, "tests", "fixtures", "mp", "MPNPNPPV.mp"))
check("MPNPNPPV matches", M.resolve_path(w, p))
p2, why = decode(w, encode(p))
check(f"'@party go portal' path rebuilt ({why or 'ok'})", p2 is not None)
if p2:
    check("same end room", p2.steps[-1].dest == p.steps[-1].dest)
    check("the party move is kept as written", any(s.move.lower() == "@party go portal" for s in p2.steps))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
