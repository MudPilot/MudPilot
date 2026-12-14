"""Log review 12-13: mortally wounded for 12 minutes, the bot sent 'join Seath' / 'par' every 30 s — each one
"You may not do that while you are mortally wounded!". Those wait until you're up."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
out = []
class Tel:
    connected = True
    def send_line(self, x): out.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
s.state.max_hp, s.state.hp = 200, -9
for c in ("join Seath", "par", "invite Tommy"):
    s.send(c, from_bot=True)
check(f"mortally wounded: no join / par / invite ({out})", not any(x.split(" ")[0] in ("join", "par", "invite") for x in out))
s.state.hp = 5
s.send("par", from_bot=True)
check(f"up again: they go ({out})", "par" in out)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
