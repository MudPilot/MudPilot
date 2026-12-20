"""Bug hunt 2026-12-20 (danger_flee): 'dive pool' (Bountiful Oasis 12/73) and 'dive well' (12/118) are teleports, so the
leader says '@party dive pool' and waits where it lands for everyone to come through - and it lands in the Muddy
Underwater Passage, which drowns you if you stand still (0.8.62: nothing holds the walk there). The portal wait did.
Now the wait moves on to the first room you can stand in."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.say_panic = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = Tel(); s._entered = True
b, g, w = s.bot, s.state, s.world
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

oasis = (12, 73)
ex = next((e for e in w.room(oasis).exits.values() if e.kind == "text" and e.accepts("dive pool")), None)
check(f"'dive pool' at 12/73 is a teleport into the passage ({ex and ex.to})", ex is not None and "(Teleport)" in (ex.etype or ""))
land = ex.to
g.party = {"Miserable": {}, "Revolution": {}}
now = time.time()
b._bring = {"dest": land, "names": ["Revolution"], "t": now - 2, "from": oasis, "cmd": "dive pool", "said": True,
            "item": None, "broke": True, "check": True}
g.candidates = [land]
g.view = RoomView(w.room(land).name, {"N", "S"})
check("landed in a deadly room", b.in_deadly())
check("the portal wait doesn't hold the walk where you drown", b._waiting_for_party_through(time.time()) is False)
check("and it isn't forgotten", b._bring is not None)
# walked on out: the first dry room is where everyone's waited for
wet = lambda k: bool(w.room(k)) and w.room(k).name.lower() == "muddy underwater passage"
dry = next(e.to for k, r in w.rooms.items() if wet(k) for e in r.exits.values() if w.room(e.to) and not wet(e.to) and e.to != oasis)
g.candidates = [dry]
g.view = RoomView(w.room(dry).name, {"N", "S"})
check(f"out of the water at {dry}", not b.in_deadly())
check("there it waits for the others to come through", b._waiting_for_party_through(time.time()) is True)
check(f"and waits in that room ({b._bring and b._bring.get('land')})", b._bring and b._bring.get("land") == dry)
# a fresh invite (join watch) doesn't hold you in the water either
s._join_watch = {"Revolution": {"t": time.time(), "t0": time.time()}}
b._bring = None
g.candidates = [land]; g.view = RoomView(w.room(land).name, {"N", "S"})
b.walking = True
b.path = None; b.status = ""
try:
    b.walk([], False)
except Exception as e:
    pass
check(f"no 'Waiting for Revolution to join' in the water ({b.status!r})", "to join" not in (b.status or ""))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
