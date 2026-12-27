"""Report 12-27: a one-command loop ('pull book' in the Paradigm library) pulled a book or three, then said the move
didn't go anywhere and stopped. The library has ~200 rooms with the same hash; the loop's match pinned it to the first
(17/1793), and once the tracker put us in a twin the walker tried to walk "back" to 17/1793. A path that never moves
is now done in any room that looks like its own."""
import os, sys, time, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import read_mp, resolve_path
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

d = tempfile.mkdtemp()
p = os.path.join(d, "BOOKLOOP.mp")
with open(p, "w", newline="") as f:
    f.write("[Books][Test]\r\n[BOOK:Library:Library]\r\n[BOOK:Library:Library]\r\n"
            "BEC00000:BEC00000:1:-1:1:::\r\nBEC00000:0000:pull book\r\n")
mp = read_mp(p)
check("loop resolves", resolve_path(s.world, mp) and mp.is_loop)
pinned = mp.steps[0].room
b, g = s.bot, s.state
twin = next(r for r in s.world.by_hash["BEC00000"] if r != pinned)
g.candidates = [twin]
check(f"standing in a twin library room ({twin} vs pinned {pinned})", twin != pinned)
b.path = mp
check("on the loop in the twin (step 0)", b._index_for_current(0) == 0)
b.path = None
b.start_path(mp, loop=True)
b.walking = True
for _ in range(6):
    g.last_prompt = time.time()
    b._stay_sent = (mp.steps[0], time.time() - 3) if getattr(b, "_stay_sent", None) else None
    try:
        b.walk([], [])
    except TypeError:
        b.walk([], set())
moves = [c for c in sent if c.lower() in ("n", "s", "e", "w", "ne", "nw", "se", "sw", "u", "d")]
check(f"pulls books where it stands ({sent.count('pull book')} pulls)", sent.count("pull book") >= 2)
check(f"never walks off to the pinned room ({moves})", not moves)
check(f"still walking ({b.status})", b.walking and "Stopped" not in (b.status or ""))

# a path that does move is unchanged: a stay step in the wrong room still waits to be walked to
from mudpilot.megamud_files import Step
mp.steps.append(Step("BEC00000", 0, "e", [], pinned, pinned))
mp.steps[-1].move = "e"
g.candidates = [twin]
check("a path with a move: the twin isn't 'here'", not b._stationary_here(mp, mp.steps[0]))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
