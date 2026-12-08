"""Dan, 2026-12-07: Miserable (not in Evolution's party since the day before) sent Evolution @update then @stop. When
Revolution, its party leader, sent @rego, Evolution answered "waiting for Miserable to get back first". An @stop from
someone outside the party isn't a party member stepping away for a restart."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Evolution"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.log = lambda m, *a, **k: None
rc, cb, b = s.remote, s.comeback, s.bot
s.state.party = {"Evolution": {"t": time.time()}, "Revolution": {"t": time.time()}}
b.walking = False
b.resume = None
rc.c_stop("Miserable", "")
check("an outsider's @stop: not 'away for a restart'", "miserable" not in cb.away)
r = rc.c_rego("Revolution", "")
check(f"Revolution's @rego isn't held for Miserable ({r})", "waiting" not in (r or ""))
# a party member's @stop for its own restart still holds the @rego
s.state.party["Buddy"] = {"t": time.time()}
rc.c_stop("Buddy", "")
check("a party member's @stop: away for a restart", cb.stepped_away("Buddy"))
r = rc.c_rego("Revolution", "")
check(f"…and @rego waits for them ({r})", "waiting for Buddy" in (r or ""))
cb.away.clear(); cb.rego_when_back = None
# just restarted, party not known yet, but the restart will invite Revolution: an outsider still doesn't count
s.state.party = {}
s._reinvite = ["Revolution"]
rc.c_stop("Miserable", "")
check("right after a restart (only the invite list known): outsider ignored", "miserable" not in cb.away)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
