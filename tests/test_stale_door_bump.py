"""Qzyphus, 2026-12-07 (0.8.227.42): "attempted to pick lock on standard exit to north". He typed 'n' into the closed
door north of Forest Street (16/411) by hand, got "The door is closed!", picked and opened it himself. That bump stayed
in GameState.door_closed_dir; ~40 min later the next Go to (Bank, 16/320) started in Small Path 16/340 and its first
walk tick took the old bump for this room: 'pick north' at a plain exit ("Your command had no effect.").
A door bump now only counts in the room it happened in, and for 2 minutes."""
import os, sys, tempfile, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_stale_door_bump"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Line, Style
from mudpilot.gamestate import RoomView

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"; st.char_level = 45
st.bash_doors_first = True; st.pick_locks = True
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.log = lambda m, *a, **k: None
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
g, b, w = s.state, s.bot, s.world
b.log = lambda m, *a, **k: None
g.level, g.picklocks, g.strength, g.max_hp, g.hp = 45, 182, 60, 473, 473

def L(text):
    ln = Line([(text, Style())]); ln.fresh = True
    return ln

def bump(room, d):
    g.candidates = [room]
    g.pending.append(("move", d, [room]))
    g.feed_line(L("The door is closed!"))

def run(room, target, ticks=6):
    g.candidates = [room]
    rr = w.room(room)
    g.view = RoomView(rr.name, set(rr.exits), [], [], [], time.time())
    sent.clear(); b._cool.clear()
    check(f"Go to {target}", b.goto(target))
    for _ in range(ticks):
        b._door_wait_until = 0
        try:
            b.walk([], True)
        except Exception as e:
            print("walk:", e)
        if not b.walking:
            break

# the bump north at the Forest Street door, then walked away by hand
bump((16, 411), "N")
check(f"the bump is noted with its room ({g.door_closed_dir}, {g.door_closed_at})",
      g.door_closed_dir == "N" and g.door_closed_at and g.door_closed_at[0] == (16, 411))
run((16, 340), (16, 320))
doorish = [c for c in sent if c.lower().split()[0] in ("pick", "bash", "open")]
check(f"Small Path: no pick/bash/open at the plain north exit ({sent})", not doorish)
check(f"…the walk heads east, the route's first step ({sent[:3]})", any(c.lower() in ("e", "east") for c in sent))
b.stop("test")

# the same bump, too long ago, in the same room: also forgotten
bump((16, 337), "N")
g.door_closed_at = (g.door_closed_at[0], time.time() - 600)
run((16, 337), (16, 339))
check(f"a 10-minute-old bump isn't acted on ({sent})", not any(c.lower().startswith(("pick", "bash")) for c in sent))
b.stop("test")

# a fresh bump in this room still gets the door treatment (Barracks 16/337, locked door north)
bump((16, 337), "N")
run((16, 337), (16, 339), ticks=2)
check(f"a fresh bump here: pick/bash the door north ({sent})",
      any(c.lower().startswith(("pick n", "bash n")) for c in sent))
b.stop("test")

print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
