"""Dan, 12-13: "I get disconnected and reconnected ntfy after each update" — a restart for an update holds the alerts it
sets off (line dropped, back in, leader gone) for 10 minutes; deaths, player attacks and hang-ups still come through."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ["MUDPILOT_DATA_DIR"] = os.path.join(tempfile.mkdtemp(), "data")
os.makedirs(os.environ["MUDPILOT_DATA_DIR"], exist_ok=True)
from mudpilot import config, notify
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.ntfy_on = True
st.ntfy_kinds = ["drop", "leader", "death", "pvp", "stop"]
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
posted = []
notify.get_topic = lambda: "secret-topic"
n = s.notify
n._post = lambda *a, **k: posted.append(a)
import urllib.request
urllib.request.urlopen = lambda *a, **k: posted.append(a) or type("R", (), {"read": lambda self: b"", "__enter__": lambda self: self, "__exit__": lambda *a: None, "status": 200})()
check("not quiet to start with", not notify.quiet_now())
notify.quiet_for()
check("an update restart starts the quiet window", notify.quiet_now())
check("line dropped: held", n.send("drop", "Line dropped") is False)
check("leader gone: held", n.send("leader", "Leader gone") is False)
r = n.send("death", "You died")
check(f"a death still goes ({r})", r is not False)
notify.quiet_for(-1)
check("window over: not quiet", not notify.quiet_now())
os.remove(notify._quiet_file())
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
