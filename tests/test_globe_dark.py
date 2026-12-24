"""Dan, 12-24 (an idea from mudengine): globe of darkness is blindness until "The unnatural darkness lifts.". Omni
12-23 10:01: "An unnatural darkness surrounds you!" — Miserable cast starlight three times, Dimebag asked the party
'@dark'; no light helps. While it's on, a pitch-black room is '(blind)' (the light code only lights '(dark)')."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, gamestate
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
st.auto_light, st.light_cmd = True, "star"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
out, logs = [], []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): out.append(x)
    def close(self): pass
s.telnet = T(); s._entered = True
s.log = lambda m, *a, **k: logs.append(m)
g, b = s.state, s.bot
def line(t): g.feed_line([(t, None)])

line("A bolt of darkness stabs at your eyes, blinding you!")
line("An unnatural darkness surrounds you!")
check("the darkness line: globe on", g.globe_on())
line("The room is pitch black - you can't see anything")
check(f"…pitch black now reads as blind ({g.view.name})", g.view.name == "(blind)")
# the light spell doesn't go
out.clear()
for _ in range(6):
    b.tick(); time.sleep(0.2)
check(f"no light spell / torch / @dark while it's on ({out})", not any(c in ("star", "@dark") or c.startswith("use ") for c in out))
check(f"…and the log says why ({[l for l in logs if 'nnatural' in l][:1]})", any("no light lifts it" in l for l in logs))
# st lists it while it lasts: still on
line("An unnatural darkness surrounds you!")
check("st's line keeps it on", g.globe_on())
line("The unnatural darkness dissipates.")
check("'dissipates': off", not g.globe_on())
line("The room is pitch black - you can't see anything")
check(f"after it: a dark room again ({g.view.name})", g.view.name == "(dark)")
out.clear()
for _ in range(6):
    b.tick(); time.sleep(0.2)
check(f"…and the light spell goes again (the control) ({out})", "star" in out)
line("An unnatural darkness surrounds you!")
line("The unnatural darkness lifts.")
check("'lifts': off", not g.globe_on())
# a missed end line runs out
line("An unnatural darkness surrounds you!")
g.globe_at = time.time() - gamestate.GLOBE_MAX_SECS - 1
check("no end line seen: over after the longest it lasts", not g.globe_on())
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
