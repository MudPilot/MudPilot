"""Report 2026-12-25 (Omniverse, a character not yet created): logon steps learned before the 12-20 fix (or copied in
from the saved BBS list) typed a name, birth date, sex, race, class and 'n' to Lawful on a brand-new account and
character. Steps for sign-up / character-creation questions are never answered; real BBS menu steps still are."""
import os, sys, time, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
root = tempfile.mkdtemp()
config.DATA_DIR = os.path.join(root, "data")
config.APP_STATE = os.path.join(config.DATA_DIR, "app.json")
config.PROFILES_DIR = os.path.join(config.DATA_DIR, "profiles")
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

CREATION = [("Please enter your first and last name:", "Joe S"),
            ('Please enter your date of birth in "mm/dd/yyyy" format:', "06/01/1985"),
            ("Are you male, or female?", "male"),
            ("Please choose your race [ ? for help ] :", "2"),
            ("Please choose your class [ ? for help ] :", "5"),
            ("Do you want to be Lawful?  [Yes/No]", "n")]
MENUS = [("(N)onstop, (Q)uit, or (C)ontinue?", "c"),
         ("Make your selection (N,T,D,O,H,M,L,B,? for help, or X to exit):", "m"),
         ("Please make your selection:", "m")]
st = config.Settings(); st.save = lambda: None; st.my_name = "Q2"; st.username = "q2"
st.host, st.port = "omniversebbs.com", 3237
st.logon_steps = [{"match": m, "send": a, "every": True} for m, a in CREATION + MENUS]
s = Session(st)
sent = []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = T(); s._connected_at = time.time(); s.password = "hunter2"

armed = {t["match"] for _, t in s._logon_triggers()}
import re
for m, a in CREATION:
    check(f"creation step not armed: '{m}'", re.escape(m) not in armed)
for m, a in MENUS:
    check(f"menu step still armed: '{m}'", re.escape(m) in armed)

for m, a in CREATION:
    sent.clear(); s._every_at = {}
    s._triggers(m + " ", partial=True); s._triggers(m)
    check(f"nothing typed at '{m}' ({sent})", not any(x.strip() == a for x in sent))
sent.clear(); s._every_at = {}
s._triggers("Make your selection (N,T,D,O,H,M,L,B,? for help, or X to exit): ", partial=True)
s._triggers("Make your selection (N,T,D,O,H,M,L,B,? for help, or X to exit):")
check(f"the main-menu step still answers ({sent})", any(x.strip().lower() == "m" for x in sent))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
