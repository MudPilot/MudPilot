"""0.8.227.25 '@hang on' / '@hang off' (Dan, 2026-12-02): NoHang from a party member. Needs the hangup permission."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
st.remote_players = {"Revolution": ["query", "move", "hangup"], "Buddy": ["query", "move"]}
s = Session(st); s._no_log_file = True
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
def feed(l):
    s.remote._recent.clear(); sent.clear(); s._line([(l, Style())])

check("NoHang off at start", not st.no_hang)
feed("Revolution telepaths: @hang off")
check(f"@hang off -> NoHang on ({sent})", st.no_hang and any("NoHang" in x for x in sent))
feed("Revolution telepaths: @hang")
check(f"@hang alone reports ({sent})", any("OFF (NoHang)" in x for x in sent) and st.no_hang)
feed("Revolution telepaths: @hang on")
check(f"@hang on -> hang-ups back ({sent})", not st.no_hang and any("hang-ups on" in x for x in sent))
feed("Buddy telepaths: @hang off")
check(f"no hangup permission: refused ({sent})", not st.no_hang)
feed("Revolution telepaths: @hang maybe")
check(f"bad word: says how ({sent})", any("@hang on" in x for x in sent) and not st.no_hang)

# PvP realm: 20 minutes, a party warning at 5 left, another @hang off resets it
import time as _t
r = s.remote
st.pvp_realm = True
s.state.party = {"Miserable": {}, "Revolution": {}}
feed("Revolution telepaths: @hang off")
check(f"PvP: on, 20 min ({sent})", st.no_hang and any("20 min" in x for x in sent))
r._nohang_t0 -= 15 * 60 + 5
sent.clear(); r._nohang_tick()
check(f"5 min left: party told ({sent})", any(x.startswith("bg ") and "5 min" in x for x in sent) and st.no_hang)
sent.clear(); r._nohang_tick()
check("…once", not sent)
feed("Revolution telepaths: @hang off")
check(f"another @hang off: 20 more ({r.nohang_left()})", r.nohang_left() > 19 * 60 and not r._nohang_warned)
r._nohang_t0 -= 20 * 60 + 1
sent.clear(); r._nohang_tick()
check(f"20 min up: hang-ups back on, party told ({sent})", not st.no_hang and any("over" in x for x in sent))
# toolbar NoHang on a PvP realm is timed too
st.no_hang = True; r._nohang_tick()
check("toolbar NoHang timed too", r.nohang_left() is not None and r.nohang_left() > 19 * 60)
# not a PvP realm: no timer
st.pvp_realm = False; r._nohang_tick()
r._nohang_t0 = None
check("PVE realm: no timer", r.nohang_left() is None and st.no_hang)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
