"""Hunt 12-20 safety_relog: omniv1 Miserable on Omniverse — the realm banner says ' PVP Disabled', but 'This is a PvP
realm' was still ticked from before the 12-15 fix — hung up on 'Phantom moves to attack everyone in the room' in the
middle of a Go to (12-18 09:52) and sat at the menu (a PvP hang-up never comes back in by itself). A realm whose own
banner says PvP is off is treated like a PVE realm: a PvP-looking line is logged, not hung up on. A 'Server PvP
Message' still hangs up, and a banner from an earlier connection doesn't count."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


def make(banner=True):
    st = config.Settings(); st.save = lambda: None; st.pvp_realm = True; st.hangup_on_pvp = True
    st.my_name = "Miserable"
    s = Session(st); s._no_log_file = True
    closed, logs = [], []
    class FakeTel:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): pass
        def close(self): closed.append(1); self.connected = False
    s.telnet = FakeTel(); s._want_connected = True
    s._connected_at = time.time() - 30
    s.log = lambda m, *a, **k: logs.append(m)
    feed = lambda *ls: [s._line([(l, Style())]) for l in ls]
    if banner:
        feed("THE NEW REALM RULESET 4/4/2026", " Stock Realm", " Unlimited Item Count", " PVP Disabled")
    s._entered = True
    return s, closed, feed, logs


s, closed, feed, logs = make()
feed("Phantom moves to attack everyone in the room!")
check("banner said PVP Disabled: 'Phantom moves to attack everyone' doesn't hang up", not closed)
check("…it says why", any("not hanging up" in m for m in logs))
feed("Bob strikes you for 20 damage!")
check("…nor does 'Bob strikes you'", not closed)
feed("Server PvP Message: Bob has attacked you!")
check("…a Server PvP Message still hangs up", closed)

s, closed, feed, logs = make(banner=False)
feed("Phantom moves to attack everyone in the room!")
check("no banner (a PvP realm): still hangs up", closed)

s, closed, feed, logs = make()
s._connected_at = time.time() + 1          # a new connection since the banner
feed("Bob strikes you for 20 damage!")
check("banner from an earlier connection doesn't count", closed)

s, closed, feed, logs = make(banner=False)
feed("Bob gossips: PVP Disabled", "Bob strikes you for 20 damage!")
check("'PVP Disabled' in chat doesn't count", closed)

s, closed, feed, logs = make(banner=False)          # review 12-20: a banner-like line once in the realm
feed(" PVP Disabled", "Bob strikes you for 20 damage!")
check("'PVP Disabled' seen after entering the realm doesn't count", closed)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
