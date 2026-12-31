"""Dan, 12-31: "Lets make mudpilot use enter instead of look" — 'l' brings the whole room description back every time.
The bot's looks are a bare Enter; Settings → Moving & routes → Walking → "Look with 'l' instead of Enter" sends 'l'
(for a board whose Enter shows only the prompt — 0.8.255's stock board report). Three blind Enters no longer switch
to 'l' for good (every one of Dan's characters had learned it, Paradigm too): they only log a hint, once."""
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

def make(name="Tester", look=False):
    st = config.Settings(); st.save = lambda: None; st.my_name = name; st.look_not_enter = look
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

check("the setting is off by default", config.Settings().look_not_enter is False)
s, out, logs = make()
s.send("", from_bot=True)
check(f"default: the bot's look is a bare Enter ({out})", out == [""])
check("look_cmd() is Enter", s.look_cmd() == "")
out.clear()
for i in range(4):
    s.send("", from_bot=True)
    s._enter_check(time.time() + 3)            # no room came back
check(f"blind Enters: still Enter, never switches ({out[-1:]})", out[-1] == "" and not s.look_with_l())
hints = [m for m in logs if "Look with 'l' instead of Enter" in m]
check(f"…a hint, once ({len(hints)})", len(hints) == 1)

s, out, logs = make("L", look=True)
s.send("", from_bot=True)
check(f"setting on: the bot's look goes out as 'l' ({out})", out == ["l"])
check("look_cmd() is 'l'", s.look_cmd() == "l")
out.clear()
s.send("", from_bot=True)
check(f"a second look while the first is unanswered is dropped ({out})", not out)
out.clear()
s.state.view = None
s.send("", from_bot=False)
check(f"your own Enter stays an Enter ({out})", out == [""])
for i in range(4):
    s._enter_probe = time.time() - 5; s._enter_check(time.time())
check("setting on: no hint", not [m for m in logs if "instead of Enter" in m])

# an old learned flag file is ignored
import json
json.dump({"h:1:x": 2}, open(os.path.join(config.DATA_DIR, "enter_no_room.json"), "w"))
s, out, logs = make("X")
s._enter_key = lambda: "h:1:x"
s.send("", from_bot=True)
check(f"an old learned flag is ignored: Enter ({out})", out == [""])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
