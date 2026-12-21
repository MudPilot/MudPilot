"""A MegaMUD loop file whose name line is empty and whose real '[Name][Author]' sits on the next line (bug hunt
2026-12-20, megamud_import: the stock Dhelloop.mp — '[][]' then '[Dhelvanen, Trade Loop][Kitty & Wulfman]' — showed
as 'Loop @ Dhelvanen, Trade Loop][Kitty & Wulfman' with that line as its start room)."""
import os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import megamud_files as M
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

d = tempfile.mkdtemp()
f = os.path.join(d, "Dhelloop.mp")
with open(f, "wb") as fh:
    fh.write(b"[][]\r\n[Dhelvanen, Trade Loop][Kitty & Wulfman]\r\n[FFSB:Black House:Fungus Forest (Stone Bridge)]\r\n"
             b"86605041:86605041:3:-1:0:::FNG1LOOP.MP\r\n86605041:0000:sw\r\n86601140:0000:w\r\n86601141:0000:ne\r\n")
mp = M.read_mp(f)
check(f"name from the second line ({mp.name!r})", mp.name == "Dhelvanen, Trade Loop")
check(f"author ({mp.author!r})", mp.author == "Kitty & Wulfman")
check(f"start room label ({mp.start_code}:{mp.start_group}:{mp.start_label})",
      (mp.start_code, mp.start_group, mp.start_label) == ("FFSB", "Black House", "Fungus Forest (Stone Bridge)"))
check(f"a loop titled by its name ({mp.title!r})", mp.is_loop and mp.title == "Dhelvanen, Trade Loop")
check("3 steps", len(mp.steps) == 3)
# the usual layouts are read as before
g = os.path.join(d, "A.mp")
with open(g, "wb") as fh:
    fh.write(b"[][Winterhawk]\r\n[AFHD:Ancient Fortress:Hedge maze door]\r\n[AFAP:Ancient Fortress:Outer Wall]\r\n"
             b"42C00085:42C00140:1:-1:0:::\r\n42C00085:0000:s\r\n")
mp = M.read_mp(g)
check("a normal path keeps its labels", (mp.name, mp.author, mp.start_label, mp.end_label) ==
      ("", "Winterhawk", "Hedge maze door", "Outer Wall"))
h = os.path.join(d, "B.mp")
with open(h, "wb") as fh:
    fh.write(b"[][]\r\n[DMMI:Dwarven Mines:Mithril Mine (Level 6)]\r\nEE210404:EE210404:1:-1:0:::\r\nEE210404:0000:s\r\n")
mp = M.read_mp(h)
check(f"an unnamed loop keeps its start room ({mp.title!r})", mp.title == "Loop @ Mithril Mine (Level 6)")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
