"""Dan, 2026-12-08: "no way to update via the remote control browser" — an Update button on the phone page. Same as
'@update' by telepath: GitHub's newest official release only, restart at a safe moment. Hidden on copies that can't
update themselves; watch-only phones can't press it."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, updater, webremote, webpage
from mudpilot.session import Session

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
w, r = s.web, s.remote

check("watch-only: refused", w.act("update")["ok"] is False and not getattr(r, "_upd", None))
w.control_why = lambda: ""

updater.under_launcher = lambda: False
check("from source: button hidden", w.snapshot()["can_update"] is False)
res = w.act("update")
check(f"from source: refused ({res['msg']})", res["ok"] is False and not getattr(r, "_upd", None))

updater.under_launcher = lambda: True
updater.frozen = lambda: True
updater.check = lambda: {"version": "9.9.9", "asset": {"x": 1}}
updater.download = lambda info: "C:/nowhere/MudPilot-9.9.9.zip"
check("launcher build: button shown", w.snapshot()["can_update"] is True)
w._last_act = 0
res = w.act("update")
check(f"pressed: started ({res['msg']})", res["ok"] and r._upd and r._upd["by"] == "phone" and r._upd["quiet"])
check("snapshot says it's busy", w.snapshot()["update"] != "")
w._last_act = 0
check("second press: already updating", w.act("update")["ok"] is False)
end = time.time() + 5
while r._upd.get("state") not in ("ready", "failed") and time.time() < end:
    time.sleep(0.05)
check("downloaded", r._upd.get("state") == "ready")
sent = []
s.send = lambda c, *a, **k: sent.append(c)
r._update_tick()
check("restart asked for", os.path.exists(s.control._p("restart.request")) and r._upd["state"] == "restarting")
try:
    os.remove(s.control._p("restart.request"))
except OSError:
    pass
check("no telepath reply to 'phone'", not any("phone" in c for c in sent))
check("page has the button and the action", 'id="bupd"' in webpage.HTML and 'act("update")' in webpage.JS)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
