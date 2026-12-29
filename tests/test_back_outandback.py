"""Report 12-29: 'back button not going back'. A Go to into the Green House (15/923) along the Darkwood Forest road,
then a Go to back out the same road: three rooms (se, n, ne), Stop, Back x4 — and Back went n, ne, ne, ne: on up the
road. The Back trail cancelled every step that returned to the room before (meant for Back's own steps), so the whole
walk out-and-back cancelled and 'the way you came' was the road you first came in by. Now only Back's own steps cancel:
Back goes sw, s, nw to the room you just left."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
b.log = lambda m, *a, **k: None
sent = []
b.send = lambda c, *a, **k: sent.append(c)

road = [(1, 1689), (1, 1690), (1, 1691), (1, 1692), (1, 1693), (1, 1694), (1, 1695), (1, 1699), (1, 1700),
        (1, 1701), (1, 1702), (15, 923)]
for a, c in zip(road, road[1:]):
    assert any(tuple(e.to) == c for e in w.room(a).exits.values()), (a, c)
# in along the road to the Green House, then back out three rooms the same way
hist = road + [(1, 1702), (1, 1701), (1, 1700)]
g.history.clear(); g.history.extend(hist); g.candidates = [hist[-1]]


def back():
    sent.clear()
    b.backstep()
    cur = g.candidates[0]
    ex = next((e for e in w.room(cur).exits.values() if sent and e.dir.lower() == sent[-1]), None)
    to = tuple(ex.to) if ex else None
    if to:
        g.history.append(to); g.candidates = [to]
    return to


first = back()
check(f"first Back goes to the room just left, 1/1701 (sent {sent})", first == (1, 1701) and sent == ["sw"])
went = [first, back(), back()]
check(f"…then on back to the Green House ({went})", went == [(1, 1701), (1, 1702), (15, 923)])
check(f"…and on back along the road you came in by ({back()})", g.candidates[0] == (1, 1702))
# Back's own steps still cancel out when the remembered trail is lost (12-25 look-alike case)
b._back_trail = None
check(f"trail rebuilt after Backs: still goes on back ({back()})", g.candidates[0] == (1, 1701))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
