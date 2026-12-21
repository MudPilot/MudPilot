"""Hunt 12-20 (pathing3), sim walk 15/478 → 7/8: the locked door south of Dungeon Cell 8/899 wouldn't bash open →
"the door south won't open — going round it" → the re-plan saw S in the room's exits line ("closed door south") →
"The south exit of 8/899 shows open now — planning with it again" → back to the same door, 544 times in 3 minutes
without a single move. A door still shown *closed* isn't open: it stays gone round. One shown open (or a plain exit
that appeared) is still planned with again (test_room_cmd_retry)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_level = 55
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
logs = []
s.send = lambda c, from_bot=False: None
b.log = lambda m, *a, **k: logs.append(m)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
R = (8, 899)
check("MME: 8/899 S is a door", w.room(R).exits["S"].kind == "door")
w.fail_edge(R, "S")
fe = getattr(w, "failed_edges", None) or {}
check("the door is gone round (failed edge)", (R, "S") in fe)
g.candidates = [R]
g.view = RoomView("Dungeon Cell", {"S", "D"}, [], [], [], time.time(), {"S"}); g.view_seq += 1
b._unwall_shown(R)
check("a door shown closed stays gone round", (R, "S") in (getattr(w, "failed_edges", None) or {}))
check("…and nothing says it shows open", not any("shows open now" in m for m in logs))
w.walls = {(R, "S"): time.time() + 7200}
b._unwall_shown(R)
check("a walled door shown closed stays walled", (R, "S") in w.walls)
# opened (by hand, by someone else): the exits line shows it open → planned with again
g.view = RoomView("Dungeon Cell", {"S", "D"}, [], [], [], time.time(), set()); g.view_seq += 1
b._unwall_shown(R)
check("the door shown open is planned with again", (R, "S") not in w.walls
      and (R, "S") not in (getattr(w, "failed_edges", None) or {}))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
