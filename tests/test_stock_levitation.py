"""Dan, 12-13: on another BBS (the plain game's map) Go to the Necromancer said "No walkable route… MME's map has no
way into that area": the levitation step up from Mossy Cave, Waterfall (3/1 U → 9/1009) was only added on Paradigm.
It's the plain game's way in, so it's added on any map that has those rooms by those names."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
for db, board, host in (("Stock.db", "Stock", "omniversebbs.com"), ("Paradigm.db", "Paradigm", "paramud.mudinfo.net")):
    st = config.Settings(); st.save = lambda: None; st.board, st.host = board, host
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", db)); s._no_log_file = True
    w = s.world
    e = w.rooms[(3, 1)].exits.get("U")
    check(f"{board}: Mossy Cave, Waterfall has the levitation step up", e is not None and e.to == (9, 1009)
          and w.carry_exits.get(id(e)) == 992)
    r = w.route((9, 1423), (9, 1430), have={992, 983, 996})
    check(f"{board}: Go to the Necromancer's catacombs plans with potion, fork and rod ({len(r) if r else None})", r)
    check(f"{board}: …and not without them", w.route((9, 1423), (9, 1430)) is None)
# a map where 3/1 is some other room: not added
st = config.Settings(); st.save = lambda: None; st.board, st.host = "Stock", "example.com"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
from mudpilot import board_fixes
s.world.rooms[(3, 1)].name = "Somewhere Else"; s.world.rooms[(3, 1)].exits.pop("U", None)
board_fixes.apply(s.world, "stock")
check("a map whose 3/1 is another room: no step added", "U" not in s.world.rooms[(3, 1)].exits)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
