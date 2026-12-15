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

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

def make():
    st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"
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
check(f"…but not when it saw the room a moment ago (a plain Enter) ({out})", out and out[-1] == "")
out.clear()
s.state.view = None
s.send("", from_bot=False)
check(f"your own Enter stays an Enter ({out})", out and out[-1] == "")

s, out, logs = make()
for i in range(5):
    s.send("", from_bot=True)
    s.state.view = RoomView("White Corridor", None, t=time.time() + 0.1)   # the room came back
    s._enter_check(time.time() + 3)
check("a board where Enter shows the room: never switches", not getattr(s, "enter_no_room", False))
s, out, logs = make()
for i in range(2):
    s.send("", from_bot=True); s._enter_check(time.time() + 3)
s.send("", from_bot=True); s.state.view = RoomView("(dark)", None, t=time.time() + 0.1); s._enter_check(time.time() + 3)
s.send("", from_bot=True); s._enter_check(time.time() + 3)
check("'pitch black' counts as the room: the count starts again", not getattr(s, "enter_no_room", False))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
