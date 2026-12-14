"""Dan, 12-13: nanati shadows cast globe of darkness — the White Corridor is lit on the map, so a dark room there has
monsters you can't see, and walking on ran the party past them into piles. A room that's lit on the map but dark now
holds the walk (looks again, waits up to dark_hold_secs); rooms dark on the map (pyramid level 2) walk on."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
T = [time.time()]
time.time = lambda: T[0]
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent, logs = [], []
s.send = lambda c, *a, **k: sent.append(c)
b, g, w = s.bot, s.state, s.world
b.send = lambda c, *a, **k: sent.append(c)
b.log = lambda m, *a, **k: logs.append(m)
lit = next(k for k, r in w.rooms.items() if int(r.light or 0) == 0 and k[0] == 15)
dark = next(k for k, r in w.rooms.items() if int(r.light or 0) < 0)
g.candidates = [lit]
g.view = RoomView("(dark)", None, t=T[0])
check(f"lit room ({lit}) gone dark: walk held", b._dark_hold([]))
check(f"…said why ({logs[-1][:60] if logs else ''})", logs and "gone dark" in logs[-1])
T[0] += 5; sent.clear()
check("…still held 5 s on", b._dark_hold([]))
check(f"…and it looked again ({sent})", "" in sent)
T[0] += 60
check("after dark_hold_secs: walks on", not b._dark_hold([]))
check("…and doesn't hold again in that room", not b._dark_hold([]))
g.view = RoomView("White Corridor", [], t=T[0])
check("can see again: no hold", not b._dark_hold([]))
g.candidates = [dark]; g.view = RoomView("(dark)", None, t=T[0])
check(f"room dark on the map ({dark}, light {w.room(dark).light}): walks on", not b._dark_hold([]))
g.candidates = [lit]; g.view = RoomView("(dark)", None, t=T[0])
st.dark_hold = False
check("setting off: walks on", not b._dark_hold([]))
st.dark_hold = True
b.hurrying = lambda: True
check("timed pyramid: walks on", not b._dark_hold([]))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
