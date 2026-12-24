"""Dan, 12-24 (idea from mudengine): an alert when a loop's last few laps earn well under its usual exp/hr."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, notify
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tank"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
logs, sent = [], []
s.log = lambda m, *a, **k: logs.append(m)
s.notify.send = lambda kind, msg, force=False: sent.append((kind, msg))
ls = s.loopstats
def lap(exp, secs=420):
    return {"exp": exp, "secs": secs}
check("the alert kind is listed", "slow" in notify.KINDS)
usual = [lap(33000)] * 10
check("too few laps: nothing", ls._slow_check("Salamanders", [lap(33000)] * 5 + [lap(1000)] * 3) is None)
check("at the usual pace: nothing", ls._slow_check("Salamanders", usual + [lap(31000)] * 3) is None and not sent)
check("a bit slow (70%): nothing", ls._slow_check("Salamanders", usual + [lap(23000)] * 3) is None)
m = ls._slow_check("Salamanders", usual + [lap(9000)] * 3)
check(f"under half: alert ({m})", m and sent and sent[-1][0] == "slow" and "usual" in sent[-1][1])
check("…and logged", any("well below usual" in l for l in logs))
check("not again within the hour", ls._slow_check("Salamanders", usual + [lap(9000)] * 3) is None and len(sent) == 1)
check("another loop has its own clock", ls._slow_check("Tidepool", usual + [lap(9000)] * 3) and len(sent) == 2)
check("one slow lap among good ones: nothing", ls._slow_check("Glades", usual + [lap(33000), lap(33000), lap(1000)]) is None)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
