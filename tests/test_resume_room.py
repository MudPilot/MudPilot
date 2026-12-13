"""0.8.227.117: a restart remembers the room (resume.json 'room') and the first room shown after logging back in is
that one when it matches — the Catacombs (many rooms alike, no 'pro' on a stock board) came back "current room unknown".
"""
import os, sys, time, json, tempfile, types
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from mudpilot.worlddb import WorldDB
from mudpilot.ansi import Style
from mudpilot import gamestate as gs

FAILS = []


def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        FAILS.append(name)


here = os.path.dirname(os.path.abspath(__file__))
w = WorldDB(os.path.join(here, "..", "mudpilot", "bundled", "Stock.db"))
KEY = (9, 1131)
r = w.room(KEY)
check("stock map has 9/1131 Catacombs", r is not None and r.name == "Catacombs")
alike = [k for k in w.candidates(r.name, None) or []] if r else []
exits = ", ".join({"N": "north", "S": "south", "E": "east", "W": "west", "NE": "northeast", "NW": "northwest",
                   "SE": "southeast", "SW": "southwest", "U": "up", "D": "down"}.get(d, d.lower())
                  for d in r.exits if not getattr(r.exits[d], "hidden", False)) if r else ""


def show(g):
    for t in ["Catacombs", "Obvious exits: " + (exits or "none")]:
        g.feed_line([(t, Style())])
        g.feed_line  # noqa


# without the saved room: many look-alikes, not placed
g = gs.GameState(w)
show(g)
check("without the saved room it isn't sure (look-alikes)", g.room != KEY)

# with it (as control.load_resume sets it)
g = gs.GameState(w)
g._resume_room = (KEY, time.time())
show(g)
check("with the saved room it's 9/1131", g.room == KEY)
check("saved room used once", getattr(g, "_resume_room", None) is None)

# a different room shown: the saved one doesn't count
g = gs.GameState(w)
g._resume_room = (KEY, time.time())
for t in ["Town Square", "Obvious exits: north, south, east, west"]:
    g.feed_line([(t, Style())])
check("a room that doesn't match isn't taken for it", g.room != KEY)

# stale (over 15 min) is ignored
g = gs.GameState(w)
g._resume_room = (KEY, time.time() - 2000)
show(g)
check("a stale saved room is ignored", g.room != KEY)

# control.py: written and read back
from mudpilot import control
d = tempfile.mkdtemp()
st = types.SimpleNamespace(room=KEY)
fake = types.SimpleNamespace(state=st)
c = control.ControlBox.__new__(control.ControlBox)
c.dir, c.s = d, fake
with open(os.path.join(d, "resume.json"), "w") as fh:
    json.dump({"t": time.time(), "room": [9, 1131]}, fh)
st2 = types.SimpleNamespace()
c.s = types.SimpleNamespace(state=st2, paths=[], settings=types.SimpleNamespace(comeback_wait_mins=5), log=lambda *a: None,
                            safety=types.SimpleNamespace(hung_up_until=0))
try:
    c.load_resume()
except Exception as e:  # the rest of load_resume needs a full session; the room is read before that
    print("  (load_resume stopped early:", type(e).__name__, e, ")")
check("load_resume hands the room to the tracker", getattr(st2, "_resume_room", (None,))[0] == KEY)
src = open(os.path.join(here, "..", "mudpilot", "control.py"), encoding="utf-8").read()
check("write_resume saves the room", 'r["room"]' in src)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAIL")
sys.exit(1 if FAILS else 0)
