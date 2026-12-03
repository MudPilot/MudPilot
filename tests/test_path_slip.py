"""A MegaMUD loop with one step's room hash recorded wrong (Grimor, 12-02: Graveyard (small loop) wrote the Tomb
Entrance's hash on the step out of the room east of it) still matches MME's map, so Rego finds its way back to it.
Short paths and a wrong first step still don't."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
config.DATA_DIR = tempfile.mkdtemp()
from mudpilot.worlddb import WorldDB
from mudpilot.megamud_files import read_mp, resolve_path
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
w = WorldDB(os.path.join(here, "mudpilot", "bundled", "Paradigm.db"))
ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)

GRAVE = """[Graveyard (small loop)-1v 180][Winterhawk]
[GRVB:Graveyard:Graveyard Bridge-1 180]
85204100:85204100:44:-1:0:::
85204100:0000:ne
33004091:0000:e
D5E00051:0000:e
D5E00051:0000:n
EAA00056:0000:e
EAA00056:0000:e
2B000055:0000:e
28A00045:0000:n
28A00045:0000:n
28A00045:0000:n
28A00045:0000:n
28A00045:0000:n
28A00045:0000:n
28A00045:0000:n
28A00045:0000:n
28A00045:0000:n
28A00045:0000:n
28A00044:0000:w
2B000055:0000:n
28A00045:0000:n
28A00045:0000:n
AC900044:0000:w
CF800054:0000:w
11700055:0000:w
CF800054:0000:s
2B000055:0000:s
2B000055:0000:e
2B000055:0000:s
2B000055:0000:w
2B000055:0000:w
2B000055:0000:w
39600015:0000:s
39600015:0000:s
39600015:0000:s
39600015:0000:s
39600015:0000:e
2B000055:0000:s
2B000055:0000:s
2B000055:0000:s
2B000055:0000:s
2B000055:0000:s
2B000055:0000:s
2B000055:0000:s
33004091:0000:sw
"""
d = tempfile.mkdtemp()
LF, NL = chr(10), chr(13) + chr(10)
def load(text, name="T.mp"):
    p = os.path.join(d, name)
    open(p, "w", encoding="latin-1", newline=NL).write(text + LF)
    return read_mp(p)

mp = load(GRAVE)
check("Graveyard small loop (one slipped hash) matches the map", resolve_path(w, mp))
check("  starts on the Bridge 1/180", mp.steps[0].room == (1, 180))
check("  the slipped step is 1/836 east to 1/822", (mp.steps[5].room, mp.steps[5].dest) == ((1, 836), (1, 822)))
check("  laps back to 1/180", mp.steps[-1].dest == (1, 180))

lines = GRAVE.strip(LF).split(LF)
head, steps = lines[:3], lines[3:]
short = LF.join(head + steps[:8])          # 8 steps, the slip at step 5: too short to forgive
check("an 8-step path with the same slip still doesn't match", not resolve_path(w, load(short, "S.mp")))
bad = list(steps)
for i in (9, 19, 29):                         # three slips: more than a recording glitch
    bad[i] = "D5E00051" + bad[i][8:]
check("three slipped hashes don't match", not resolve_path(w, load(LF.join(head + bad), "B.mp")))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
