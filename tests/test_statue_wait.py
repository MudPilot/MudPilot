"""0.8.227.11 (Dan: "a loop that farms runed silversilk in the graveyard in Blackwood Forest... 6 weeping statue
locations that you need to stand there until they spawn... wait for the weeping statues to spawn a death shrieker
before continuing on"). MME: the graveyard's room spell turns a weeping statue lying in the room into a Death Shrieker
(1% a cast). On a loop MudPilot now waits at a statue until the Shrieker comes, and walks straight past a room whose
statue has already turned."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.auto_rest = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
sent, logs = [], []
b.send = lambda c, **k: sent.append(c)
b.log = lambda m, *a, **k: logs.append(m)
sp = w.statue_spawns()
graves = sorted(k for k, v in sp.items() if v[1] == 809)
check(f"the 7 weeping statues are found from MME ({[k[1] for k in graves]})",
      [k[1] for k in graves] == [242, 258, 260, 327, 333, 346, 349])
check(f"…each turns into a Death Shrieker ({w.monsters[809]['name']})", w.monsters[809]["name"] == "Death Shrieker")
ROOM = (17, 242)
g.candidates = [ROOM]
b.loop = True
g.view = RoomView("Graveyard", {"N", "S"}); g.view.items = [(1, "weeping statue")]; g.view.t = time.time()
check("a statue here: wait", b._statue_wait(ROOM, []))
check(f"…saying why ({b.status})", "Death Shrieker" in b.status and "weeping statue" in b.status)
check("a monster here: the fight comes first, no waiting", not b._statue_wait(ROOM, [("Death Shrieker", w.monsters[809])]))
g.view.items = []
check("the statue's gone (it turned, or someone else got it): walk on", not b._statue_wait(ROOM, []))
g.view.items = [(1, "weeping statue")]
b._statue_at = None
b._statue_wait(ROOM, [])
b._statue_at = (ROOM, time.time() - b.STATUE_WAIT_MAX - 1)
check("20 minutes and nothing: walk on", not b._statue_wait(ROOM, []))
b._statue_at = None
b.loop = False
check("not on a loop (a Go to through the graveyard): no waiting", not b._statue_wait(ROOM, []))
b.loop = True
g.candidates = [(17, 241)]
check("a graveyard room without a statue: no waiting", not b._statue_wait((17, 241), []))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
