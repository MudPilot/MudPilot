"""Dan, 12-23: the game's 'You notice your X is missing from your stash!' every room — off the screen (setting)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DEFAULT_BOARD", "Main")
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda *a, **k: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
class T:
    connected = True
    def send_line(self, x): pass
    def close(self): pass
s.telnet = T(); s._entered = True
shown, logs = [], []
s.on_line = lambda segs: shown.append("".join(x for x, _ in segs))
s.log = lambda m, *a, **k: logs.append(m)
feed = lambda l: s._line([(l, Style())])
feed("You notice your wyvernhide tunic is missing from your stash!")
feed("You notice your elven cloak is missing from your stash!")
feed("You notice your wyvernhide tunic is missing from your stash!")
check(f"hidden from the screen ({shown})", not any("missing from your stash" in x for x in shown))
check(f"noted in the log once per item ({len(logs)})", sum("wyvernhide tunic" in m for m in logs) == 1
      and any("elven cloak" in m for m in logs))
feed("Silver Street")
check("other lines still shown", any("Silver Street" in x for x in shown))
st.hide_stash_missing = False
feed("You notice your adamantite ring is missing from your stash!")
check("switched off: shown again", any("adamantite ring" in x for x in shown))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
