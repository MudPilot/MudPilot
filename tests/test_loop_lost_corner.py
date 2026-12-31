"""Report 12-31 (0.8.328 and again on 0.8.329), a party lost in the Orc Barracks: a look-alike guess put the loop a
column off, in a corner room (north + west only) that the step list had down as step 70's room. Step 70 goes east:
no such exit. The 'way back to the path' counted this room as a path room — 0 steps — so the loop stopped "I can't
tell which room this is", and every Rego / Loop pick put it back at step 70 in the same room.

Now: a room where the step's way doesn't exist isn't a way back; a look-alike room isn't trusted for one; and instead
of stopping, the loop does what a lost Go to does — walks a room or two (south first, then west / east: the corners
of a block of look-alikes tell rooms apart — Dan: "it should just naturally migrate to the southwest or southeast
corner to confirm its location and carry on"), then goes back to the loop."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_loop_lost_corner"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
from mudpilot.megamud_files import path_from_route, Step
DB = os.path.join(here, "mudpilot", "bundled", "Stock.db")
ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n, flush=True)


st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.board = "Stock"
s = Session(st, world_path=DB); s._no_log_file = True
s.on_alert = lambda m: None; s.on_no_route = lambda m: None
b, w, g = s.bot, s.world, s.state
sent, logs, stops = [], [], []
s.send = lambda c, *a, **k: sent.append(c)
b.send = lambda c, *a, **k: sent.append(c)
_l = b.log
b.log = lambda m, *a, **k: (logs.append(str(m)), _l(m, *a, **k))[1]
_stop = b.stop
b.stop = lambda why="", *a, **k: (stops.append(why), _stop(why, *a, **k))[1]

corner = (15, 153)
check("15/153 (north + west only) has a look-alike on the map", w.look_alike(corner))

# a loop round the barracks that (wrongly) has a step from 15/153 going east, as the misplaced step list had
rt = w.route((15, 150), (15, 152)) + w.route((15, 152), (15, 150))
loop = path_from_route(w, (15, 150), rt, name="Orc Barracks (test)")
i152 = next(i for i, x in enumerate(loop.steps) if x.room == (15, 152))
bad = Step(loop.steps[i152].hash, 0, "E", room=corner, dest=None)
loop.steps.insert(i152 + 1, bad)
g.candidates = [corner]
g.history = [corner]
b.start_path(loop, loop=True, checked=True)
b.idx = i152 + 1
g.view = RoomView("Orc Barracks", {"N", "W"})
g.view_seq += 1
stops.clear(); logs.clear()
# (the usual 3 tries and 8 s first — a late redraw isn't being lost — then it feels its way out instead of stopping)
g.locate_until = 0
for _ in range(6):
    if not b.walking:
        break
    b._no_such_exit(bad, corner)
    if b._wall:
        b._wall[1] -= 3; b._wall[4] -= 7; g.view_seq += 1; g.locate_until = 0
fo = b.feelout
check(f"not stopped 'can't tell which room this is' ({stops})", not any("can't tell" in x for x in stops))
check("the walk stopped for the feel-out (it walks now, not the step list)", not b.walking)
check(f"... it's finding out where it is instead ({logs[-3:]})", fo.active and any("Lost on" in x for x in logs))
check(f"... with the room marked not known: its look-alikes ({g.candidates})",
      g.room is None and corner in g.candidates and len(g.candidates) > 1)
check("... and it goes back to the loop afterwards", fo.job and fo.job["args"][1] is loop)
check("... no 'way back' of 0 steps from the corner", not any("0-step" in x for x in logs))

# the walk heads for the south corners: south first, then west, then east (as safe as each other)
j = {"peeked": {}, "came": None}
check("south first", fo._pick(["E", "N", "S", "W"], j)[0] == "S")
check("then west", fo._pick(["E", "N", "W"], j)[0] == "W")
check("then east", fo._pick(["E", "N"], j)[0] == "E")
check("not back where it came from if there's another way", fo._pick(["N", "W"], {"peeked": {}, "came": "W"})[0] == "N")

# once only every few minutes: a second wall straight after a feel-out isn't another one
fo.stop()
b2 = b._lost_on_loop(corner)
check("a second one straight away waits (no feel-out loop)", not b2)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
