"""Dan, 2026-12-09 (Miserable, omni): Go to the mummy reached the gate 1/1056, the room showed 'dark passageway north'
(already open) — and the plan still turned south to pull the levers. Open → straight through; shut → levers."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
from mudpilot.megamud_files import path_from_route
st = config.Settings(); st.save = lambda: None; st.my_name = "Kang"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
w, b, g = s.world, s.bot, s.state
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


GATE = (1, 1056)
TARGET = (1, 1063)                 # just through the gate (the bundled map has no way on to 1/1309)
route = w.route(GATE, TARGET)
check(f"a route from the gate to the mummy ({len(route or [])} rooms)", route)


def plan(exits, closed=()):
    g.set_room(GATE)
    g.in_combat = False
    g.view = RoomView(w.room(GATE).name, set(exits), [], [], [], time.time(), set(closed))
    mp = path_from_route(w, GATE, route, name=f"Go to {TARGET[0]}/{TARGET[1]}")
    b._goto_target = TARGET
    b.pilot.active, b.pilot.mp, b.pilot.target = True, mp, TARGET
    b.pilot._reset()
    return b.pilot._build(GATE)


p = plan({"N", "S", "E", "W"})
check(f"passage showing: first step is north through it ({p[0].move if p else None})", p and p[0].move == "N")
check("…no lever pulls in the plan", p and not any("lever" in " ".join(x.pre or []) for x in p))
b.pilot.done.clear()
p = plan({"S", "E", "W"})
check(f"passage shut: off round the levers ({p[0].move if p else None})", p and p[0].move != "N"
      and any("lever" in " ".join(x.pre or []) for x in p))
b.pilot.done.clear()
b.pilot._shut_at = {(GATE, "N"): time.time() + 1}
p = plan({"N", "S", "E", "W"})
check(f"a look from before it shut on us isn't believed ({p[0].move if p else None})", p and p[0].move != "N")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
