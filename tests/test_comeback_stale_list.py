"""Dan, 12-20 (the Omni party back in the Halls of the Dead): Tommy (18:23) and Dimebag (18:40) low-HP 'sys goto sil'd
to the temple and telepathed '@comeback 1/2189' in the same second as "X breaks off combat". A sys goto shows no
leaving line, so the room's list still had them: "we're together already, not walking" left them in the temple, and
the leader fought on alone until he was beaten down there too. Our known room isn't theirs: go and get them."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
b, c = s.bot, s.comeback
s.log = lambda *a, **k: None
ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)
b.x._own_party = True
s.state.party = {"Miserable": {}, "Dimebag": {}}
rooms = list(s.world.rooms)
here, temple = rooms[0], rooms[10]
s.state.candidates = [here]
c._here = lambda n: True                       # the room's list still has him (no leaving line for a sys goto)
calls = []
s.remote._goto_bg = lambda who, key, label: calls.append(key) or f"walking to {label}"
r = s.remote.c_comeback("Dimebag", f"{temple[0]}/{temple[1]}")
check(f"we know we're not in his room: going to get him ({r}, {calls})", calls == [temple] and "same room" not in r)
calls.clear()
c.fetch = None
s.state.candidates = [temple]
r = s.remote.c_comeback("Dimebag", f"{temple[0]}/{temple[1]}")
check(f"really in his room: no walk ({r})", r == "we're in the same room" and not calls)
# look-alike twins (review 12-20): we placed ourselves on one twin, he on the other, and he's listed here — together
calls.clear(); c.fetch = None
by = {}
for k_, r_ in s.world.rooms.items():
    by.setdefault(r_.name, []).append(k_)
t1, t2 = next(v for v in by.values() if len(v) >= 2)[:2]
s.state.candidates = [t1]
r = s.remote.c_comeback("Dimebag", f"{t2[0]}/{t2[1]}")
check(f"twin room, listed here: no walk ({r}, {calls})", not calls)
c._here = lambda n: False
r = s.remote.c_comeback("Dimebag", f"{t2[0]}/{t2[1]}")
check(f"twin room, not listed here: go and get him ({r}, {calls})", calls == [t2])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
