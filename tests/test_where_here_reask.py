"""Hunt 12-20 (sim_regress): 0.8.300's 'found and left behind again is asked again at once' counted the member's own
@where answer "here with us" as seeing them. Standing in a dark room (or with a member sneaking in silently) the leader
can't see them, so 30 s later it asked @where again, every 30 s instead of every 2 minutes — and each time the fetch
('Go to <our own room>') stopped the Go to. Stock party sim, dark rooms: 'Can't route: current room unknown', the party
stood there for good (0.8.297 waited the dark out and walked on). Seeing them in a room or walking in still re-asks."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.board = "Stock"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
s.notify.send = lambda *a, **k: None
s.on_alert = lambda *a, **k: None
sent = []
s.send = lambda c, from_bot=False, *a, **k: sent.append(c)
g, b, cb = s.state, s.bot, s.comeback
g.party = {"Miserable": {"t": time.time()}, "Revolution": {"t": time.time()}}
b.x._own_party = True
ROOM = (1, 254)
g.candidates = [ROOM]
g.history.append(ROOM)
b.walking = False
b._arrived_at = time.time() - 5; b._arrived_dest = ROOM      # (a Go to just ended: _scattered is on)

# asked @where, they answer: right here with us (we can't see them: dark room)
now = time.time()
cb._scatter_asked = {"revolution": now}
cb.fetch = {"name": "Revolution", "phase": "asked", "t": now, "t0": now, "no_invite": True}
cb.answer("Revolution", "{Silver Street, Western End - map 1 room 254; exits: east, north, south, west}")
check(f"'here with us' ends the trip ({cb.fetch})", cb.fetch is None)
# 35 s later, still can't see them
for r in [(1, 253), (1, 107), (1, 106), (1, 105)]:               # (we walked on in the dark; they followed, unseen)
    g.history.append(r)
g.candidates = [(1, 105)]
for d in (cb._scatter_asked, cb.last_seen, getattr(cb, "_where_here", {})):
    for k in list(d):
        v = d[k]
        d[k] = (v[0], v[1] - 35) if isinstance(v, tuple) else v - 35
sent.clear()
b._arrived_at = time.time() - 5
cb.tick()
check(f"their own 'here with us' answer isn't a new sighting: no @where again inside 2 minutes ({sent})",
      "/Revolution @where" not in sent)

# but seen with us after the ask (room list / walked in) and then left behind: asked again at once, as 0.8.300 does
cb.fetch = None; sent.clear()
cb._scatter_asked = {"revolution": time.time() - 70}
cb.last_seen = {"revolution": (ROOM, time.time() - 35)}      # (4 rooms back)
b._arrived_at = time.time() - 5
cb.tick()
check(f"seen after the ask, then left behind: asked again ({sent})", "/Revolution @where" in sent)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
