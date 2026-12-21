"""Live 2026-12-20 15:33 (a brand-new stock-board character): signing up and creating the character by hand taught
MudPilot logon steps for one-time questions — 'new new' for 'Please enter your first and last name:', a date of birth,
'm' for 'Are you male, or female?', race '10' and 'y' to 'Do you want to be Lawful?'. Your own details went into the
settings, and the race / alignment answers typed themselves the next time the creation screens came up. Sign-up and
character-creation questions are never learned; real menus still are."""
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

st = config.Settings(); st.save = lambda: None; st.my_name = "Grimor"; st.username = "gr1"
st.host, st.port, st.logon_steps = "omniversebbs.com", 3237, []
s = Session(st)
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): pass
s.telnet = T(); s._connected_at = time.time(); s.password = "hunter2"
def menu(txt, typed):
    s._triggers(txt, partial=True); s.send(typed)

for prompt, typed in [("Please enter your first and last name: ", "new new"),
                      ('Please enter your date of birth in "mm/dd/yyyy" format: ', "09/09/09"),
                      ("Are you male, or female? ", "m"),
                      ("Please choose your race [ ? for help ] : ", "10"),
                      ("Do you want to be Lawful?  [Yes/No] ", "y")]:
    menu(prompt, typed)
    check(f"not learned: '{prompt.strip()}' → '{typed}' ({[x['match'] for x in st.logon_steps]})",
          not any(x["match"].strip() == prompt.strip() for x in st.logon_steps))
menu("Make your selection (N,T,D,O,H,M,L,B,? for help, or X to exit): ", "m")
check(f"a real BBS menu answer is still learned ({st.logon_steps})",
      st.logon_steps and st.logon_steps[-1]["send"] == "m" and st.logon_steps[-1]["match"].startswith("Make your"))
menu("Please select a character: ", "2")
check("…and the character pick", st.logon_steps[-1]["send"] == "2")

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
