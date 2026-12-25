"""Report 12-25: a follower ticked for every @ command (Talk tab "full control") sent '@comeback' after the leader's
restart had emptied its party list, and got "Grimor not allowed @comeback": @comeback is a "party" command and the
Talk tab has no "party" box, so full control never covered it. Someone who may move us (@goto / @loop) may now ask us
to walk to them; nobody else outside the party gets anything new."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.remote import CATEGORIES
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Mayhem"
st.remote_enabled = True
st.remote_channels = {"telepath": True, "say": True, "gangpath": True, "broadcast": False}
st.remote_players = {"Grimor": list(CATEGORIES), "Bob": ["query", "location"]}
st.trust_my_characters = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet.sock = object(); s._connected_at = time.time() - 60
r = s.remote
s.state.party = {}                                   # just restarted: nobody in the party list
called = []
r.c_comeback = lambda who, a: called.append((who, a)) or None
logs = []
s.log = lambda m, *a, **k: logs.append(m)

r.handle("telepath", "Grimor", "@comeback 1 1943")
check(f"full control, not in the party: @comeback runs ({called})", called == [("Grimor", "1 1943")])
check("no 'not allowed' logged", not any("not allowed" in m for m in logs))

called.clear(); logs.clear()
r.handle("telepath", "Bob", "@comeback 1 1943")
check(f"query/location only, not in the party: still refused ({logs})",
      not called and any("Bob not allowed @comeback" in m for m in logs))

called.clear()
r.handle("telepath", "Stranger", "@comeback 1 1943")
check("a stranger: refused", not called)

check("move alone doesn't give the other party commands (@panic)", not r.allowed("Grimor", "party", "@panic"))
s.state.party = {"Bob": {"t": time.time()}}
check("a member may still @comeback without any ticks", r.allowed("Bob", "party", "@comeback"))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
