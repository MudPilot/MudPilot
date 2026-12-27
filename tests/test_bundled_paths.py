"""Dan 12-27: "ship the books loop pre-installed for paradigm". Paths in mudpilot/bundled/paths/paradigm/ are copied
into a Paradigm board's paths folder once (a deleted one isn't put back, one of yours with the same name is kept); the
Hidden Study bookshelf loop ('pull book', one step) works on all ten shelves — both the west-door and east-door kind —
without walking off to the shelf it was matched to."""
import os, sys, time, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import read_mp, resolve_path
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
logs = []
s.log = lambda m, *a, **k: logs.append(m)
tmp = tempfile.mkdtemp()
type(s).paths_dir = property(lambda self: tmp)
s.world.paradigm = True
s._install_bundled_paths()
f = os.path.join(tmp, "HSBOOKS.mp")
check("Paradigm: the books loop is installed", os.path.exists(f))
check(f"…and said so ({logs})", any("HSBOOKS.mp" in l for l in logs))
os.remove(f)
s._install_bundled_paths()
check("deleted by you: not put back", not os.path.exists(f))
tmp2 = tempfile.mkdtemp()
type(s).paths_dir = property(lambda self: tmp2)
with open(os.path.join(tmp2, "HSBOOKS.mp"), "w") as fh:
    fh.write("mine")
s._install_bundled_paths()
check("one of yours with that name is kept", open(os.path.join(tmp2, "HSBOOKS.mp")).read() == "mine")
tmp3 = tempfile.mkdtemp()
type(s).paths_dir = property(lambda self: tmp3)
s.world.paradigm = False
s._install_bundled_paths()
check("not a Paradigm board: nothing added", not os.listdir(tmp3))
s.world.paradigm = True

# the loop itself
mp = read_mp(os.path.join(here, "mudpilot", "bundled", "paths", "paradigm", "HSBOOKS.mp"))
check(f"it's a loop called '{mp.name}'", mp.is_loop and "book" in mp.name.lower())
check("it matches the map", resolve_path(s.world, mp))
check(f"one step, done in place ({mp.steps[0].pre}, move '{mp.steps[0].move}')",
      len(mp.steps) == 1 and mp.steps[0].pre == ["pull book"] and not mp.steps[0].move)
b, g = s.bot, s.state
for shelf in ((17, 9795), (17, 9790)):                     # an east-door shelf (other hash), and another west-door one
    sent.clear()
    b.stop("test") if b.walking else None
    g.candidates = [shelf]
    b.path = None
    b.start_path(mp, loop=True)
    b.walking = True
    for _ in range(5):
        g.last_prompt = time.time()
        b._stay_sent = (mp.steps[0], time.time() - 3) if getattr(b, "_stay_sent", None) else None
        b.walk([], [])
    moves = [c for c in sent if c.lower() in ("n", "s", "e", "w", "ne", "nw", "se", "sw", "u", "d")]
    check(f"{shelf}: pulls books where it stands ({sent.count('pull book')}), no walking ({moves})",
          sent.count("pull book") >= 2 and not moves)
g.candidates = [(17, 9784)]                                  # the study's corridor: not a shelf — walk to one
check("in the corridor (not a shelf): not 'here'", not b._stationary_here(mp, mp.steps[0]))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
