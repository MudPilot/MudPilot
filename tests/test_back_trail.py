"""Grimor 12-07 (0.8.227.41): "multiple back buttons just going in a circle instead of walking further back path
taken". Six Backs after a Stop went w, e, w, e, w, e: the room history holds the Back moves too, so the 'room you came
from' after one Back was the room you'd just left. Now each Back carries on down the way you came."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Grimor"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
b.log = lambda m, *a, **k: None
sent = []
b.send = lambda c, *a, **k: sent.append(c)

# a walk of 5 rooms, each a plain exit from the one before (no room twice)
start = (1, 1)
walk = [start]
while len(walk) < 5:
    r = w.room(walk[-1])
    nxt = next((tuple(e.to) for e in r.exits.values() if e.kind == "normal" and tuple(e.to) not in walk
                and any(tuple(x.to) == walk[-1] for x in (w.room(tuple(e.to)).exits.values() if w.room(tuple(e.to)) else ())
                        if x.kind == "normal")), None)
    assert nxt, walk
    walk.append(nxt)
g.history.clear()
g.history.extend(walk)
g.candidates = [walk[-1]]

def arrive(room):
    g.history.append(room)
    g.candidates = [room]

went = []
for i in range(4):
    sent.clear()
    okb = b.backstep()
    cur = g.candidates[0]
    ex = next((e for e in w.room(cur).exits.values() if sent and e.dir.lower() == sent[-1]), None)
    to = tuple(ex.to) if ex else None
    went.append(to)
    if to:
        arrive(to)
check(f"four Backs walk the way back, not to and fro ({went})", went == walk[-2::-1])
sent.clear()
check("a fifth Back: that's as far back as it knows (nothing sent)", not b.backstep() and not sent)

# walking somewhere else in between starts a fresh trail
g.history.clear(); g.history.extend(walk[:3]); g.candidates = [walk[2]]
b._back_trail = {"trail": walk, "pos": 1, "expect": (9, 9), "t": __import__("time").time()}
sent.clear()
b.backstep()
ex = next((e for e in w.room(walk[2]).exits.values() if sent and e.dir.lower() == sent[-1]), None)
check("moved elsewhere since: a new trail from the history", ex is not None and tuple(ex.to) == walk[1])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
