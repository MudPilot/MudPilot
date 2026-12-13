"""12-12, a ranger's report "moving without sneaking when sneak enabled" (0.8.227.95): the walker sent 'sn' for the
step, then bashed the door ('bash west'), and the move through arrived without "Sneaking..." — bashing ends a sneak,
but MudPilot still thought it was sneaking, so it didn't sneak again. (The rest of that report — 'smart' sneak only
sneaking into lair rooms in a party — was fixed in 0.8.227.96: backstabbers sneak into every room.)"""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.ansi import Style
from mudpilot.session import Session

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
wire = []
class T:
    connected = True
    def send_line(self, x): wire.append(x)
    def close(self): pass
s.telnet = T(); s._entered = True
g = s.state
line = lambda t: s._line([(t, Style())])

for cmd in ("bash west", "bash w", "bas north", "BASH door", "pick west", "open west", "unlock w", "eq fangblade"):
    g.sneaking = True
    s.send(cmd)
    check(f"'{cmd}' ends the sneak", g.sneaking is False)
for cmd in ("w", "basket", "say bash", "say open west"):
    g.sneaking = True
    s.send(cmd)
    check(f"'{cmd}' doesn't", g.sneaking is True)

# the report's order: 'sn', then 'bash west' before the sneak's answer — the answer mustn't switch it back on
g.sneaking = False
s.send("sn")
s.send("bash west")
line("Attempting to sneak...")
check("'Attempting to sneak...' answering a 'sn' sent before the bash: still not sneaking", g.sneaking is False)
# …so the next step sneaks again, and that one counts
s.send("sn")
line("Attempting to sneak...")
check("a fresh 'sn' after the bash: sneaking", g.sneaking is True)

# a custom bash command counts too
st.bash_cmd = "smash {dir}"
g.sneaking = True
s.send("smash west")
check("a custom bash command ('smash {dir}') ends the sneak", g.sneaking is False)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
