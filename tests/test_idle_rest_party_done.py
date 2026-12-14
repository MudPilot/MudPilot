"""12-14 report (Omni): the leader, walking a loop, sat down to wait for a member (HP 69%) and then kept 'Resting while we
wait' at 100% with everyone 100% on 'par' until skipped by hand — who we wait for was only worked out by
wait_for_party, which never ran while it sat. Now the sit-down re-checks the party and gets up when they're back."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
from mudpilot import config
from mudpilot.session import Session

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
st.party_wait_pct, st.party_wait_until_pct, st.party_wait_mins = 70, 90, 2
s = Session(st); s._no_log_file = True
b, g = s.bot, s.state
b.log = lambda m, *a, **k: None
b.send = lambda *a, **k: None
b.x.leading = lambda: True
b.walking = True
now = time.time()
g.party = {"Miserable": {"hp": 100, "ma": 100, "t": now}, "Tommy": {"hp": 69, "ma": 100, "t": now}}
check("Tommy low: waiting on him", b.x.wait_for_party() and b.x.waiting_on == ["Tommy"])
g.max_hp, g.hp, g.max_ma, g.ma = 265, 265, 46, 46
g.resting = True
b._idle_rest = True
check("Tommy still low: keeps resting while we wait", b.should_rest([], False))
g.party["Tommy"] = {"hp": 100, "ma": 100, "t": time.time()}
check("everyone back up: gets up ('done waiting')",
      not b.should_rest([], False) and b._rest_end == "done waiting" and not b.x.waiting_on)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
