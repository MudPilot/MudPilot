"""Dan, 12-24 (idea from mudengine): back in by itself with fewer lives than the floor — stay put and alert."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tank"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
logs, sent, alerts, regos = [], [], [], []
s.log = lambda m, *a, **k: logs.append(m)
s.send = lambda c, *a, **k: sent.append(c)
s.notify.send = lambda kind, msg, force=False: alerts.append((kind, msg))
s.bot.rego = lambda *a, **k: regos.append(1) or True
s.bot.set_mode = lambda *a, **k: None
s._comeback_hold = lambda: None
def resume_now():
    s._resume_at = time.time() - 1
    s._resume_tick()

check("default floor: 1", st.min_lives == 1)
s._drop_resume = {"path": object(), "loop": True}
s.state.lives = None
resume_now()
check(f"lives not known: asks 'stat', waits ({sent})", "stat" in sent and not regos and s._drop_resume)
s.state.feed_line([("Name: Tank Abbot                    Lives/CP:      0/0", None)])
check(f"stat read: lives {s.state.lives}", s.state.lives == 0)
resume_now()
check("0 lives, floor 1: not resumed", not regos and s._drop_resume is None)
check(f"…alert and log ({alerts[-1:]})", alerts and alerts[-1][0] == "stop" and any("lives left" in l for l in logs))
s._drop_resume = {"path": object(), "loop": True}
s.state.lives = 4
resume_now()
check("4 lives: resumes as before", regos)
regos.clear()
st.min_lives = 0
s.state.lives = 0
s._drop_resume = {"path": object(), "loop": True}
resume_now()
check("floor 0 (off): resumes", regos)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
