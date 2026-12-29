"""(report 12-29, 0.8.325) An update closed the moment the leader stepped into the next room, before its party member
walked in after it: the member was left a room back with hostiles and the party broke up. Leading a party, the restart
now waits until every member has walked in after our last step (a sneaker shows no line: 20 s at most)."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, control
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda *a, **k: None; st.my_name = "Mayhem"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
s.log = lambda m, *a, **k: None
s.send = lambda c, from_bot=False: None
line = lambda t: g.feed_line([(t, None)])

tmp = tempfile.mkdtemp()
box = control.ControlBox(s, folder=os.path.join(tmp, "control"))
fired = []
box.on_restart = lambda: fired.append(1)
os.environ["MUDPILOT_LAUNCHER"] = "1"
req = os.path.join(box.dir, "restart.request")

for t in ("The following people are in your travel party:",
          "  Grimor                         (Priest)     [M:100%] [H: 94%]   - Backrank",
          "  Mayhem                         (Warlock)    [M:100%] [H: 90%]   - Frontrank"):
    line(t)
check(f"party read ({list(g.party)})", any(n.startswith("Grimor") for n in g.party))


def step_in():
    g.view = RoomView("Ancient Crypt, Tomb", ["east", "west"]); g.view_seq += 1
    g.moved_at = ("x", time.time())


# we just stepped into the Tomb; Grimor hasn't followed yet
open(req, "w").close(); box._asked_at = 0
step_in()
box._next_check = 0; box.tick()
check("member a room back: restart waits", not fired and os.path.exists(req))
line("Grimor walks into the room from the east.")
box._next_check = 0; box.tick()
check("member walked in: restarts", fired == [1])

# a member already standing here when we arrive (on the room's list): no wait
fired.clear(); open(req, "w").close(); box._asked_at = 0
g.member_moves = {}
step_in(); g.view.players = ["Grimor"]
box._next_check = 0; box.tick()
check("member already here: restarts", fired == [1])

# a sneaking member never shows a line: 20 s after our step, close anyway
fired.clear(); open(req, "w").close(); box._asked_at = 0
g.member_moves = {}
step_in(); g.moved_at = ("x", time.time() - control.ControlBox.MEMBER_CATCHUP_SECS - 1)
box._next_check = 0; box.tick()
check("no arrival line for 20 s: restarts anyway", fired == [1])

# no party: no wait
fired.clear(); open(req, "w").close(); box._asked_at = 0
g.party = {}; step_in()
box._next_check = 0; box.tick()
check("solo: restarts at once", fired == [1])
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
