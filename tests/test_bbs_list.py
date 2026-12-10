"""(12-10) BBS list shared by the MudPilots on a PC: seeded from the characters already there, picking one sets
address/port/menu answers but not user-ID/password; BBS menus learned from what you type (never user-ID/password,
realm/character picks stay per character); your other characters on the same BBS may use every @; a taskbar ID
per BBS."""
import json, os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
root = tempfile.mkdtemp()
config.DATA_DIR = os.path.join(root, "data")
config.APP_STATE = os.path.join(config.DATA_DIR, "app.json")
config.PROFILES_DIR = os.path.join(config.DATA_DIR, "profiles")
def prof(folder, name, **kw):
    d = os.path.join(root, folder, "profiles"); os.makedirs(d, exist_ok=True)
    json.dump(kw, open(os.path.join(d, name + ".json"), "w"))
prof("data-a", "A", host="omniversebbs.com", port=3237, my_name="Dimebag", username="a1",
     logon_steps=[{"match": "Please make your selection:", "send": "m", "every": True}])
prof("data-b", "B", host="omniversebbs.com", port=3237, my_name="Tommy", username="b1",
     logon_steps=[{"match": "Please make your selection:", "send": "m", "every": True},
                  {"match": "Please select a character:", "send": "2", "every": True}])
prof("data-c", "C", host="paramud.mudinfo.net", port=2323, my_name="Bob", username="c1",
     logon_steps=[{"match": "Please enter your selection:", "send": "p", "every": True}])
from mudpilot import bbslist, winshell
from mudpilot.session import Session
from mudpilot.ansi import Style
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

lst = bbslist.load()
names = sorted(e["name"] for e in lst)
check(f"seeded from the characters here ({names})", names == ["Omniverse", "Paradigm"])
om = bbslist.find("Omniverse")
check(f"shared menu answer kept, character pick left out ({om['logon_steps']})",
      om["logon_steps"] == [{"match": "Please make your selection:", "send": "m", "every": True}] and om["port"] == 3237)
check("written beside the data folders", os.path.exists(os.path.join(root, "bbs-list.json")))

st = config.Settings(); st.save = lambda: None; st.username = "mine"
st.logon_steps = [{"match": "Please select a realm:", "send": "1", "every": True}]
ch = bbslist.apply(st, om)
check(f"picking Omniverse sets host/port/menu ({ch})", st.host == "omniversebbs.com" and st.port == 3237
      and any(s["match"] == "Please make your selection:" for s in st.logon_steps))
check("user-ID untouched", st.username == "mine")

# --- learning a BBS menu answer
st2 = config.Settings(); st2.save = lambda: None; st2.my_name = "Dimebag"; st2.username = "a1"
st2.host, st2.port, st2.logon_steps = "omniversebbs.com", 3237, []
s = Session(st2)
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): pass
s.telnet = T(); s._connected_at = time.time(); s.password = "hunter2"
def menu(txt, typed):
    s._triggers(txt, partial=True); s.send(typed)
menu("Main Menu (MAIN)\nMake your selection (N,T,D,O,H,M,L,B,? for help, or X to exit): ", "m")
check(f"menu answer learned ({st2.logon_steps})", st2.logon_steps and st2.logon_steps[-1]["send"] == "m"
      and st2.logon_steps[-1]["match"].startswith("Make your selection"))
om = bbslist.find("Omniverse")
check("…and added to the BBS list", any(x["match"].startswith("Make your selection") for x in om["logon_steps"]))
n = len(st2.logon_steps)
menu("Enter your password: ", "hunter2")
menu("Otherwise type \"new\": ", "a1")
menu("Some odd prompt: ", "hunter2")
check(f"never the user-ID / password ({st2.logon_steps[n:]})", len(st2.logon_steps) == n)
menu("Please select a character: ", "2")
check("character pick learned for this character", st2.logon_steps[-1]["send"] == "2")
check("…but not shared on the BBS list", not any("character" in x["match"] for x in bbslist.find("Omniverse")["logon_steps"]))
menu("Make your selection (N,T,D,O,H,M,L,B,? for help, or X to exit): ", "x")
check("an existing step isn't overwritten", sum(1 for x in st2.logon_steps if x["match"].startswith("Make your")) == 1)
s._fired_once.add("_was_in"); m = len(st2.logon_steps)
menu("Choose a stat: ", "3")
check("not after the realm (character editor)", len(st2.logon_steps) == m)

# --- my other characters on the same BBS may use every @
st2.remote_players = {}
check("Tommy (same BBS, this PC) trusted", s.remote.allowed("Tommy", "hangup"))
check("Bob (other BBS) not", not s.remote.allowed("Bob", "query"))
check("a stranger not", not s.remote.allowed("Stranger", "query"))
st2.trust_my_characters = False; s.remote._sib = None
check("off = not trusted", not s.remote.allowed("Tommy", "query"))

# --- taskbar ID per BBS
os.makedirs(config.DATA_DIR, exist_ok=True)
json.dump({"profile": "Dimebag"}, open(config.APP_STATE, "w"))
p = config.Settings.profile_path("Dimebag"); os.makedirs(os.path.dirname(p), exist_ok=True)
json.dump({"host": "omniversebbs.com"}, open(p, "w"))
winshell._CHOSEN = None
check(f"taskbar ID per BBS ({winshell.process_id()})", winshell.process_id() == winshell.APP_ID + ".Omniverse")
json.dump({"host": "omniversebbs.com", "taskbar_by_bbs": False}, open(p, "w"))
winshell._CHOSEN = None
check("off = one ID for all", winshell.process_id() == winshell.APP_ID)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
