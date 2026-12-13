"""Dan, 12-12: back in after an update, the leader stood 45 min in a dark Catacombs room — a look's 'very dark' answer
(nothing queued after logging in) never made the view '(dark)', so starlight never went. And the update itself: a
member's update @stopped the trip to the necromancer and the leader followed into its own at once — an update now
waits while a Go to is stopped partway (as it does while one walks), the follow-an-update countdown too."""
import os, sys, time, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.ansi import Style
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.board = "Stock"
st.my_name, st.party_leader = "Miserable", ""
st.auto_light, st.light_cmd = True, "star"
s = Session(st); s._no_log_file = True
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
b, g = s.bot, s.state
b.send = sent.append
g.in_combat = False
g.party = {"Miserable": {"hp": 100, "t": time.time()}, "Tommy": {"hp": 100, "t": time.time()}}
s._line([("The room is very dark - you can't see anything", Style())])
check(f"a dark answer with nothing queued: the view is dark ({g.view and g.view.name})",
      g.view is not None and g.view.name == "(dark)")
for _ in range(30):
    b.tick(); time.sleep(0.2)
    if "star" in sent:
        break
check(f"…so the light spell goes ({sent})", "star" in sent)

# an update waits while a Go to is stopped partway
r = s.remote
b.walking = False
b.resume = {"path": types.SimpleNamespace(title="Go to 9/1431"), "loop": False, "after": None, "target": (9, 1431)}
b._resume_t = time.time()
check(f"stopped partway through a Go to: the update waits ({r._auto_hold()!r})", r._auto_hold() == "the Go to is done")
b._resume_t = time.time() - 3600
check("…not for ever (half an hour)", r._auto_hold() != "the Go to is done")
b._resume_t = time.time()
u = s.updatesync
started = []
u._start = lambda p: started.append(p)
u.pending = {"ver": "9.9.9", "who": "Dimebag", "how": "party", "until": time.time() - 1}
u.tick()
check("following a member's update waits too", not started and u.pending and u.pending["until"] > time.time())
b.resume = None
u.pending["until"] = time.time() - 1
u.tick()
check("…and goes once the trip's done", bool(started))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
