"""Report 12-20 (0.8.300): Go to the Necromancer (9/1431) said "MME's map has no way into that area at all" after a
restart. The party had searched 9/1030's hidden west exit 20 times earlier (note_unfindable: a wall for a day, on disk);
route_around dropped the in-memory wall as "the only way", but unfindable.json kept it and every restart put it back.
Now: the only-way case takes it off the disk too, and a Go to whose only way is such a wall tries it again."""
import os, sys, tempfile, shutil
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
dd = os.path.join(tempfile.gettempdir(), "mudpilot_test_unfindable_only_way")
shutil.rmtree(dd, ignore_errors=True)
os.environ["MUDPILOT_DATA_DIR"] = dd
from mudpilot import config, jsonfile
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

STOCK = os.path.join(here, "mudpilot", "bundled", "Stock.db")
INV = ("You are carrying 42 gold crowns, lantern (Readied/170), etched adamant broadsword (Weapon Hand), "
       "potion of levitation, wooden skiff, titanium fork, magical quartz rod, green keyring")
WALL = ((9, 1030), "W")

def session():
    st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.char_level = 29
    st.char_class = "Warrior"; st.board = "Stock"
    s = Session(st, world_path=STOCK); s._no_log_file = True
    s.state.inv_at = float("inf")
    class T:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): pass
        def close(self): self.connected = False
    s.telnet = T(); s._entered = True
    s.logs = []
    s.log = lambda m, *a, **k: s.logs.append(str(m))
    s.on_no_route = lambda m: None; s.on_alert = lambda m: None
    b, g = s.bot, s.state
    b._reread_flags = lambda *a, **k: False
    g.candidates = [(1, 1813)]; g.level = 29
    g.carrying = INV; g.keys = ""; g.inv_seq += 1
    g.max_hp = g.hp = 474; g.max_hp_read = True; g.wealth = 44200
    return s

s = session()
if (9, 1030) not in s.world.rooms:
    print("SKIP (no Stock map)"); sys.exit(0)
check("fresh: Go to the Necromancer plans", s.bot.goto((9, 1431)) and s.bot.path is not None)
s.bot.stop("t")
s.note_unfindable(*WALL)
path = s._unfindable_path()
check("the searched-for-nothing wall is on disk", "9/1030/W" in jsonfile.load(path))

# a restart: the wall comes back from the file — and the Go to still goes (it's the only way)
s2 = session()
check("after a restart the wall is loaded again", WALL in (getattr(s2.world, "walls", None) or {}))
r = s2.bot.goto((9, 1431))
text = " | ".join(s2.logs)
check(f"…Go to still finds the way ({(s2.bot.no_route_msg or text)[-140:]!r})", r and s2.bot.path is not None
      and "no way into that area" not in text)
check("…says it's trying the searched exit again", "searched for nothing earlier" in text)
check("…and the wall is off the disk", "9/1030/W" not in jsonfile.load(path))
s2.bot.stop("t")

# an unfindable wall that isn't on the way stays put
s2.note_unfindable((1, 1814), "S")                   # (not on the Necromancer route from the pier)
s2.world.walls.pop(((1, 1814), "S"), None)
s3 = session()
s3.world.walls[((9, 1030), "W")] = 9e18              # a plain wall too: not an unfindable one, so not dropped
s3.bot.goto((9, 1431))
check("an unrelated unfindable wall stays on disk", "1/1814/S" in jsonfile.load(path))
check("a plain (non-unfindable) wall isn't dropped by this", s3.bot.no_route_msg)

# route_around's 'only way' branch takes it off disk too
s3.world.walls.pop(((9, 1030), "W"), None)
s3.note_unfindable(*WALL)
s3.forget_unfindable(*WALL)
check("forget_unfindable: off the disk and out of memory",
      "9/1030/W" not in jsonfile.load(path) and WALL not in s3.world.walls)
src = open(os.path.join(here, "mudpilot", "automation.py"), encoding="utf-8").read()
check("route_around's only-way branch calls forget_unfindable", "fu_(here, d)" in src)

shutil.rmtree(dd, ignore_errors=True)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
