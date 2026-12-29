"""12-25 report: 'back button going in circles after a few rooms' (Slum Street: look-alike rooms). Backs went
n, n, then turned round s, s, s, s, s, s: once the room after a Back wasn't the one expected, the trail was rebuilt
from a room history holding the Back moves, and the next Back went to the room just left. Now steps that return to
the room before cancel out, so a rebuilt trail still leads the way you came."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Mayhem"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
b.log = lambda m, *a, **k: None
sent = []
b.send = lambda c, *a, **k: sent.append(c)

start = (1, 1)
walk = [start]
while len(walk) < 7:
    r = w.room(walk[-1])
    nxt = next((tuple(e.to) for e in r.exits.values() if e.kind == "normal" and tuple(e.to) not in walk
                and any(tuple(x.to) == walk[-1] for x in (w.room(tuple(e.to)).exits.values() if w.room(tuple(e.to)) else ())
                        if x.kind == "normal")), None)
    assert nxt, walk
    walk.append(nxt)
g.history.clear(); g.history.extend(walk); g.candidates = [walk[-1]]


def back():
    sent.clear()
    b.backstep()
    cur = g.candidates[0]
    ex = next((e for e in w.room(cur).exits.values() if sent and e.dir.lower() == sent[-1]), None)
    to = tuple(ex.to) if ex else None
    if to:
        g.history.append(to); g.candidates = [to]
    return to


went = [back(), back()]
check(f"two Backs go back ({went})", went == [walk[-2], walk[-3]])
# the room check disagreed after the 2nd Back (a look-alike): the remembered trail no longer applies
b._back_trail["expect"] = (99, 99)
went += [back(), back()]
check(f"…the trail rebuilt from the history still goes on back, not round again ({went})", went == walk[-2:-6:-1])
b._back_trail = None
check(f"…and again with no remembered trail at all", back() == walk[1])
# a walk that stepped into a side room and out again: Back skips the detour
g.history.clear(); g.history.extend([walk[0], walk[1], walk[2], walk[1], walk[2], walk[3]]); g.candidates = [walk[3]]
b._back_trail = None
b._back_moves = []
# (report 12-29: only Back's own steps cancel out — your own to-and-fro is the way you came, step by step)
check("a to-and-fro of your own: Back retraces it", [back() for _ in range(5)] == [walk[2], walk[1], walk[2], walk[1], walk[0]])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
