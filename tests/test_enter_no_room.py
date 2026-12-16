"""0.8.255 (player report): "on this stock board the look command is required" — a bare Enter got only the prompt back,
so every look MudPilot did was blind (kept attacking what had died, never saw what came in). Three Enters in a row that
bring back no room → the bot's Enters go out as 'l'. A board where Enter shows the room never switches."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
import tempfile
config.DATA_DIR = tempfile.mkdtemp()

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

def make(name="Tester"):
    st = config.Settings(); st.save = lambda: None; st.my_name = name
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
    out = []
    class T:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): out.append(x)
        def close(self): self.connected = False
    s.telnet = T(); s._entered = True
    logs = []
    s.log = lambda m, *a, **k: logs.append(m)
    return s, out, logs

s, out, logs = make()
for i in range(3):
    s.send("", from_bot=True)
    s._enter_check(time.time() + 3)            # 2.5 s on, no room came back
check(f"three blind Enters: learned ({logs[-1:] })", getattr(s, "enter_no_room", False))
out.clear()
s.send("", from_bot=True)
check(f"the bot's next look goes out as 'l' ({out})", out and out[-1].strip() == "l")
out.clear()
s.state.view = RoomView("Cave", None, t=time.time())
s.send("", from_bot=True)
check(f"0.8.258: a second look within 3 s of one is dropped (no blind Enter) ({out})", not out)
s._look_sent_at -= 4
s.send("", from_bot=True)
check(f"0.8.258: 'l' even right after a room view — the bot's Enter is a 'look again' ({out})",
      out and out[-1].strip() == "l")
# remembered for this character: a new session (reconnect / restart) knows straight away
s2, out2, logs2 = make()
s2.send("", from_bot=True)
check(f"0.8.258: remembered after a restart ({out2})", out2 and out2[-1].strip() == "l")
s3, out3, _l3 = make()
s3.settings.my_name = "Other"
s3.send("", from_bot=True)
check(f"…only for that character ({out3})", out3 and out3[-1] == "")
out.clear()
s.state.view = None
s.send("", from_bot=False)
check(f"your own Enter stays an Enter ({out})", out and out[-1] == "")

s, out, logs = make("Shows")
for i in range(5):
    s.send("", from_bot=True)
    s.state.view = RoomView("White Corridor", None, t=time.time() + 0.1)   # the room came back
    s._enter_check(time.time() + 3)
check("a board where Enter shows the room: never switches", not getattr(s, "enter_no_room", False))
s, out, logs = make("Dark")
for i in range(2):
    s.send("", from_bot=True); s._enter_check(time.time() + 3)
s.send("", from_bot=True); s.state.view = RoomView("(dark)", None, t=time.time() + 0.1); s._enter_check(time.time() + 3)
s.send("", from_bot=True); s._enter_check(time.time() + 3)
check("'pitch black' counts as the room: the count starts again", not getattr(s, "enter_no_room", False))
# 12-16: in the dark Enter only answers "The room is very dark - you can't see anything" (no '(dark)' view): three
# of those learned "Enter doesn't show the room" for good
s, out, logs = make("VeryDark")
for i in range(4):
    s.send("", from_bot=True); s.state.dark_at = time.time() + 0.1; s._enter_check(time.time() + 3)
check("'very dark' answers count as Enter working", not getattr(s, "enter_no_room", False))
# a flag learned before 0.8.262 (true) is forgotten; the new one (2) is kept
import json
from mudpilot import config as _c
fn = os.path.join(_c.DATA_DIR, "enter_no_room.json")
json.dump({"h:1:old": True, "h:1:new": 2}, open(fn, "w"))
s, out, logs = make("Old")
s._enter_key = lambda: "h:1:old"
check("an old (pre-0.8.262) flag is forgotten", not s._enter_known())
s, out, logs = make("New")
s._enter_key = lambda: "h:1:new"
check("a new one is kept", s._enter_known())
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
