"""Dan, 12-20 (the Omni party's 0.8.302 update): a follower back from its update restart sent '/Miserable @rego auto'
in one burst with six @mpsync telepaths; the game dropped it (no 'Telepath Sent', no answer) and the leader sat
stopped until Dan pressed Rego. The leader answers every @rego — no answer in 6 s: send it again (up to 3 times)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Dimebag"
s = Session(st); s._no_log_file = True
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
s.log = lambda *a, **k: None
feed = lambda *ls: [s._line([(l, Style())]) for l in ls]
s._rejoin = {"leader": "Miserable", "t": time.time() - 1, "asked": time.time(), "tries": 1, "joined": False}
s.state.party = {"Miserable Cunt": {"t": time.time()}, "Dimebag Darrel": {"t": time.time()}}
s._rejoin_tick()
regos = lambda: [x for x in sent if x.lower() == "/miserable @rego auto"]
check(f"back in the party: @rego sent ({regos()})", len(regos()) == 1 and s._rego_wait)
s._rejoin_tick()
check("no second one straight away", len(regos()) == 1)
s._rego_wait["t"] -= 7
s._rejoin_tick()
check(f"no answer in 6 s: sent again ({len(regos())})", len(regos()) == 2)
feed("Miserable telepaths: {carrying on to 1/2854}")
check("the leader's answer ends the wait", s._rego_wait is None)
s._rego_wait = {"ld": "Miserable", "t": time.time() - 7, "n": 3}
s._rejoin_tick()
check(f"gives up after 3 tries ({len(regos())})", s._rego_wait is None and len(regos()) == 2)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
