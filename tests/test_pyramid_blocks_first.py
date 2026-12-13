"""12-13 (Dan, a player's report): the Great Pyramid's levels 1-2 are timed (~4 min). The Go to walked up to each wall a
push block opens, then back to the block, then to the wall again: 206 steps from the entrance (12/1800) to the level 3
key room, and a party 1.6 s a step from the server was thrown out at 12/1907. Push the block on the way, then go
through: 176. Dan: "When we get it dialed it shouldn't get changed by any other behavioral or generalities" — this
test pins it. A change that makes it longer fails here."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.board = "Paradigm"; st.char_level = 50
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


p = s.bot.pilot
p.target = (12, 2005); p.done = {}; p.pending = None
steps = p._build((12, 1800)) or []
rooms = [getattr(x, "dest", None) for x in steps]
pushes = [i for i, x in enumerate(steps) if "push block" in (getattr(x, "pre", None) or [])]
lvl3 = rooms.index((12, 2002)) if (12, 2002) in rooms else None
check(f"entrance → level 3 key room in at most 176 steps ({len(steps)})", 0 < len(steps) <= 176)
check(f"level 3 (12/2002) reached by step 161 ({lvl3})", lvl3 is not None and lvl3 <= 161)
check(f"all five blocks pushed, in order ({pushes})", len(pushes) == 5 and pushes == sorted(pushes))
# every push is followed straight away by the move through the wall it opens — no walking to the wall first
for i in pushes:
    nxt = steps[i]
    check(f"step {i}: push, then through at once ({nxt.pre} {getattr(nxt, 'move', '')})",
          "push block" in nxt.pre and getattr(nxt, "_pilot_action", None) is not None)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
