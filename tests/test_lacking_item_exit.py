"""An exit gone round for want of the item that opens it (pathing_stock 12-20, Stock sim): an errand leg to the raft
shop went down Sandbar 16/287's hidden 'dig sand' exit (opened with the king crab claw) before the claw was in hand.
'No exit d' twice → walled and failed for 30 min; the errand then killed the crab and got the claw, and the Go to on
from 16/287 said "No walkable route from 16/287 to 16/1522". Not a wall: once the claw is in hand it's a way again."""
import os, sys, time, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
config.DATA_DIR = tempfile.mkdtemp()
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.char_level = 30; st.board = "Stock"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
sent, logs = [], []
s.send = lambda c, from_bot=False: sent.append(c)
b.log = lambda m, *a, **k: logs.append(m)
ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n)


SAND, DEST = (16, 287), (16, 1522)
claw = int((w.item_names.get("king crab claw") or {}).get("num") or 0)
ex = w.room(SAND).exits.get("D")
check(f"set-up: 16/287 D is hidden and opened with the king crab claw ({claw})",
      ex is not None and ex.kind == "hidden" and claw in ex.action_items())
g.carrying, g.keys = "rope and grapple, golden idol", ""
g.inv_seq += 1
g.candidates = [SAND]
g.view = RoomView("Sandbar", {"S"}, [], [], [], time.time()); g.view_seq += 1
b.walking = True
b.path = type("P", (), {"title": "Go to 1/1813 Pier", "steps": [], "is_loop": False})()
calls = []
real_ra = b.route_around
b.route_around = lambda room, d, why: calls.append((room, d, why)) or w.fail_edge(room, d) or True
for i in range(2):
    b._resends = ((SAND, "d"), i)
    b.note_line("d"); b.note_line("There is no exit in that direction!")
check(f"no claw: gone round ({[c[:2] for c in calls]})", calls and calls[0][:2] == (SAND, "D"))
check("…but not walled for good (the claw opens it)", (SAND, "D") not in (getattr(w, "walls", {}) or {}))
b.route_around = real_ra
b.walking, b.path = False, None
g.carrying = "rope and grapple, golden idol, king crab claw"
g.inv_seq += 1
getattr(b, "_unfail_lacking", lambda: None)()        # (what the next Go to does first)
check("claw in hand: the exit is usable again", (SAND, "D") not in (getattr(w, "failed_edges", {}) or {})
      and (SAND, "D") not in (getattr(w, "walls", {}) or {}))
r = w.route(SAND, DEST, level=30, have=set(b.held_items() or ()))
check(f"a Go to on from 16/287 finds the way down ({len(r) if r else r} steps)", r and r[0].dir == "D")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
