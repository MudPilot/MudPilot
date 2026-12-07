"""Hunt 12-06 (rego_resume): the Update button's 'Restart now' closed MudPilot straight away — no resume.json. Miserable PVE
and Buddy (auto-connect off) then sat offline after every update until Dan clicked Connect (PVE 12-04 16:17 → 16:19,
17:16 → 17:27, 12-05 22:37 → 22:43; Buddy 12-04 16:18 → 16:19), and a loop running at the time was forgotten. The box
promises "MudPilot logs back in and carries on". Now it asks the control folder for its safe restart (as @update does),
which writes resume.json first."""
import inspect, json, os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, control
from mudpilot.session import Session
from mudpilot.megamud_files import MPath
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.auto_connect = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, c = s.bot, s.control
sent, logs = [], []
s.send = lambda cmd, *a, **k: sent.append(cmd)
s.log = lambda m, *a, **k: logs.append(m)
c.dir = tempfile.mkdtemp()
ok = True


def check(n, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + n)


# Dan stopped the loop, then clicked Update → Restart now
loop = MPath("Tidepool (Full)-13 503", "MudPilot", "", "")
loop.filename = os.path.join(c.dir, "Tidepool.mp")
b.walking, b.path, b.loop = False, None, False
b.resume = {"path": loop, "loop": True, "after": None, "target": None}
s._want_connected = True; st.auto_reconnect = True          # (online: telnet isn't open in a test)
fn = getattr(c, "restart_for_update", None)
check("control folder has the Update button's restart", callable(fn))
if callable(fn):
    check("asks for the safe restart", fn("9.9.9") and os.path.exists(c._p("restart.request")))
    check(f"...and says so ({logs[-1:]})", any("9.9.9" in m and "safe moment" in m for m in logs))
    closed = []
    c.on_restart = lambda: closed.append(1)
    control.by_launcher = lambda: True
    c._next_check = 0
    c.tick()
    f = c._p("resume.json")
    data = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {}
    check(f"the restart writes resume.json before closing ({closed}, {sorted(data)})", closed and data)
    check(f"...logs back in afterwards (connected={data.get('connected')})", data.get("connected") is True)
    check(f"...and Rego still carries on with the stopped loop (stopped={data.get('stopped')}, "
          f"title={data.get('title')})", data.get("stopped") is True and data.get("title") == loop.title)

# the app's Update box uses it (not a bare close with no resume.json)
from mudpilot import app
src = inspect.getsource(app)
yes = src.split("Restart now to install", 1)[-1].split("installs the next time MudPilot opens", 1)[0]
check("Update box -> Restart now goes through the control folder", "restart_for_update" in yes)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
