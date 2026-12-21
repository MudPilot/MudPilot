"""Dan, 12-20 22:24 (Omni): Dimebag @stop'd the leader and closed for his update; 20 s later the leader closed for its
own. Dimebag had already left the party, so the restart noted only Tommy — back in, Tommy's automatic @rego walked the
loop off without Dimebag, in a dangerous area. A member who's restarting / dropped is still one of ours: invited back,
and an @rego waits for them."""
import os, sys, time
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
s.log = lambda *a, **k: None
cb = s.comeback
# Dimebag @stop'd us before closing (remote.c_stop notes him away), then left the party
s.state.party = {"Miserable": {}, "Tommy": {}}
s.bot.x._own_party = True
cb.away["dimebag"] = time.time()
s._reinvite = None
s.remember_party()
check(f"restarting member noted for the re-invite ({s._reinvite})", sorted(s._reinvite) == ["Dimebag", "Tommy"])
# dropped (comeback waiting for him), Tommy's @stop then cleared the chase: still noted via 'away'
s._reinvite = None; cb.away.clear()
cb.missing = {"Dimebag": {"t": time.time(), "why": "dropped"}}
s.remember_party()
check(f"dropped member noted ({s._reinvite})", "Dimebag" in s._reinvite)
# long gone (away an hour ago): not noted
s._reinvite = None; cb.missing = {}; cb.away["dimebag"] = time.time() - 3600
s.remember_party()
check(f"an old 'away' isn't ({s._reinvite})", s._reinvite == ["Tommy"])
# follower: still nothing of its own to invite
s._reinvite = None; cb.away["dimebag"] = time.time()
s.bot.x._own_party = False; s.bot.x._following = "Tommy"
s.state.party = {"Miserable": {}, "Tommy": {}}
s.remember_party()
check("follower doesn't invite anyone", s._reinvite == [])
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
