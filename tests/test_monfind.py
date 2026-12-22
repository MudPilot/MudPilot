"""@find (Dan 12-21): search the rooms round a monster's home, look into each room before stepping in, stop OUTSIDE
the room it's in, never attack it. Stock map: master assassin #178's home is the Dark Chamber 7/1283."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.worlddb import WorldDB
from mudpilot.gamestate import RoomView
from mudpilot.loopbuild import bfs
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
s.world = WorldDB(os.path.join(HERE, "mudpilot", "bundled", "Stock.db"))
w = s.world
sent, logs = [], []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
s.log = lambda m, *a, **k: logs.append(m)
alerts = []
s.on_alert = lambda m: alerts.append(m)
b, gs, mf = s.bot, s.state, s.monfind
gs.party = {}
home = (7, 1283)
hidden_at = None
entered = []

def goto(dest, *a, **k):            # a Go to of one step lands at once
    entered.append(tuple(dest))
    gs.set_room(tuple(dest))
    gs.view = RoomView("x", set(), [], [], [], 0.0)
    return True
b.goto = goto
import mudpilot.bgplan as bgplan
bgplan.plan = lambda sess, fn, done, after=None: done(fn(None), None)
sends = []
s.send = lambda c, from_bot=False: sends.append(c)

def answer_peek():
    """Answer the last look with the room it looks into: the assassin is in `hidden_at`."""
    r = mf.run
    if not r or not r["peek"]:
        return
    to = r["peek"][1]
    mons = [("master assassin", w.monsters[178])] if to == hidden_at else []
    mf._on_peek(RoomView(w.rooms[to].name, {"N"}, mons, [], [], 0.0))

def drive(n=3000):
    for _ in range(n):
        if not mf.run:
            return
        mf.tick()
        answer_peek()

# start in the area's entrance room south of the Dark Chamber's neighbour
dist = bfs(w, home, 6)
hidden_at = max(dist, key=dist.get)          # dragged to the far edge of the area
gs.set_room((7, 1262))
gs.view = RoomView("x", set(), [], [], [], 0.0)
msg = mf.start("master assassin 6")
check(f"start picks the Dark Chamber one ({msg})", mf.run and mf.run["center"] == home and 178 in mf.run["nums"])
check("assassin left alone while searching", not b.hostile(w.monsters[178]))
drive()
f = mf.found
check(f"found it ({f})", f and f["room"] == hidden_at)
check("never stepped into its room", hidden_at not in entered)
check("stopped outside, next to it", f and gs.room == f["from"] and any(tuple(e.to) == hidden_at for e in w.rooms[gs.room].exits.values()))
check(f"alerted ({alerts[-1:]})", alerts and "Found master assassin" in alerts[-1])
check("still left alone after finding it", not b.hostile(w.monsters[178]))

# not there at all: searches everything, says so
hidden_at = None
entered.clear(); alerts.clear(); sends.clear()
gs.set_room((7, 1262))
mf.start("master assassin 4")
n_area = len(mf.run["area"])
drive()
check(f"not found: stops and says so ({alerts[-1:]})", not mf.run and not mf.found and alerts and "not there" in alerts[-1])
check(f"every room searched, the push panel's tunnels too ({alerts[-1:]})", "couldn't reach" not in alerts[-1])

# look before stepping: replay with a recorder of seen rooms at each step
hidden_at = None
gs.set_room((7, 1262))
mf.start("master assassin 5")
r = mf.run
bad = []
orig = b.goto
def goto2(dest, *a, **k):
    if tuple(dest) in r["area"] and tuple(dest) not in r["seen"] and tuple(dest) not in r["blind"]:
        bad.append(dest)
    return orig(dest)
b.goto = goto2
drive()
check(f"every area room stepped into had been looked into ({bad[:3]})", not bad)

# Stop ends it
gs.set_room((7, 1262))
mf.start("master assassin")
b.stop("Stopped by you")
check("your Stop ends the search", mf.run is None)
# typed '@find off' never reaches the game
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
