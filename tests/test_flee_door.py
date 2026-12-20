"""Bug hunt 2026-12-20 (danger_flee): running only counted "There is no exit in that direction!" as a failed way out.
Running into a shut door ("The door is closed in that direction!") cost the round and nothing else was tried - and
each new run went 'back the way we came' through the same closed door again, every 3 s, while being hit."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.say_panic = False; st.go_back_if_running = True
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
sent = []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = T(); s._want_connected = True
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

# a room with a door, that we came into through that door
cand = None
for k, r in w.rooms.items():
    doors = [d for d, e in r.exits.items() if e.kind == "door" and e.visible and len(d) == 1]
    plain = [d for d, e in r.exits.items() if e.kind == "normal" and e.visible and len(d) == 1]
    if doors and plain:
        cand = (k, doors[0], plain)
        break
check(f"a room with a door and a plain exit ({cand})", cand is not None)
room, door, plain = cand
prev = w.room(room).exits[door].to
g.candidates = [room]
g.history = [prev, room]
exits = {door} | set(plain)

# the door's shown shut: not the way out, though it's the way we came
g.view = RoomView(w.room(room).name, set(exits), closed={door})
sent.clear(); b._flee_at = 0; b._run_from = None
b.flee()
check(f"a shut door isn't the way out, even back the way we came ({sent} - door {door})",
      sent and sent[-1] != door.lower() and sent[-1].upper() in plain)

# the door looked open, but the run bumps into it: another way out at once
g.view = RoomView(w.room(room).name, set(exits))
sent.clear(); b._flee_at = 0; b._run_from = None
b.flee()
check(f"back the way we came first ({sent})", sent == [door.lower()])
sent.clear()
b.note_line("The door is closed in that direction!")
check(f"shut door -> the next exit straight away ({sent})", sent and sent[-1].upper() in plain)
# no run going: a shut-door line is left to the door handling
sent.clear(); b._flee_dir = None
b.note_line("The door is closed in that direction!")
check(f"not running: no extra move ({sent})", not any(x.upper() in exits for x in sent))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
