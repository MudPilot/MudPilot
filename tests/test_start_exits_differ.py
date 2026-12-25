"""A MegaMUD loop recorded where its start room has an exit more than MME's map (report 12-25, Stock board: the shared
'Newhaven Arena' loops have the arena with a down exit, hash ABC50002; Stock MME's 1/2150 is ABC10002). It used to come
out unmatched — 'Stopped: off the loop… isn't matched to MME's map' 6 s after starting it in the arena itself."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
config.DATA_DIR = tempfile.mkdtemp()
from mudpilot.worlddb import WorldDB
from mudpilot.megamud_files import MPath, Step, resolve_path
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
w = WorldDB(os.path.join(here, "mudpilot", "bundled", "Stock.db"))
ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)
H = lambda k: w.room(k).mega_hash
ARENA = (1, 2150)
check(f"Stock's arena hash isn't the recorded one ({H(ARENA)})", H(ARENA) != "ABC50002" and H(ARENA)[:3] == "ABC")
check("no room has the recorded hash", not w.by_hash.get("ABC50002"))

def loop(moves):
    steps = [Step("ABC50002", 0, moves[0]), Step(H(w.neighbor(ARENA, moves[0])), 0, moves[1])]
    return MPath("Newhaven Arena-1 2150", "test", "ABC50002", "ABC50002", steps=steps)

for mv in (("U", "D"), ("N", "S")):
    mp = loop(mv)
    r = resolve_path(w, mp)
    check(f"{'/'.join(mv)} loop matched, starting in the arena ({mp.resolve_note})",
          r and mp.steps[0].room == ARENA and mp.steps[1].dest == ARENA)

# a start that matches only by name part, with no MME exit for the first move: not matched
mp = MPath("bogus", "test", "ABC50002", "ABC50002", steps=[Step("ABC50002", 0, "W"), Step("38B40051", 0, "E")])
check(f"a near start that can't take step 1's move isn't guessed ({mp.resolve_note})", not resolve_path(w, mp))
# exact matches are unchanged
mp = MPath("exact", "test", H((1, 2146)), H((1, 2146)),
           steps=[Step(H((1, 2146)), 0, "D"), Step(H(ARENA), 0, "U")])
check(f"an exactly-recorded loop still matches with no note ({mp.resolve_note})",
      resolve_path(w, mp) and "differ" not in mp.resolve_note and mp.steps[0].room == (1, 2146))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
