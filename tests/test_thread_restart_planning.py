"""Threads hunt 2026-12-20: an update / control-folder restart closed while a Go to was still being worked out on the
route planner's thread (bgplan: Rego, the walk back to a loop, a comeback). Nothing was walking yet, so resume.json
said walking: false — after the restart the character stood there (a Rego came back as a 'stopped' Go to waiting for
another @rego; the walk back to a loop was forgotten). Now the restart waits for the plan (a few seconds; never longer
than the usual safe-moment cap)."""
import os, sys, time, json, tempfile, threading
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, control
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda *a, **k: None; st.my_name = "Buddy"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): pass
s.telnet = T(); s._entered = True
b, g = s.bot, s.state
logs = []
s.log = lambda m, *a, **k: logs.append(m)
s.send = lambda c, from_bot=False, **k: None
q = []
def tk_after(ms, f): q.append((time.time() + ms / 1000, f))
def pump(secs, until):
    t0 = time.time()
    while time.time() - t0 < secs:
        now = time.time()
        for x in [x for x in q if x[0] <= now]:
            q.remove(x); x[1]()
        if until():
            return True
        time.sleep(0.005)
    return until()
s.tk_after = tk_after
g.candidates = [(1, 3)]
g.in_combat = False

gate = threading.Event()
TGT = (1, 16)
def slow_goto(target, then=None, ask=None, **k):
    gate.wait(5)                       # (a long route on the mini PC)
    b.walking = True
    b._goto_target = tuple(target)
    b.path = type("P", (), {"title": f"Go to {target[0]}/{target[1]} X", "steps": [], "filename": ""})()
    return True
b.goto = slow_goto

tmp = tempfile.mkdtemp()
box = control.ControlBox(s, folder=os.path.join(tmp, "control"))
fired = []
box.on_restart = lambda: fired.append(1)
os.environ["MUDPILOT_LAUNCHER"] = "1"
req = os.path.join(box.dir, "restart.request")

b.walking = False
b.resume = {"target": TGT}
b._rego_goto(b.resume, TGT, None)          # Rego: worked out on the planner's thread
check("Rego's Go to is being worked out", getattr(b, "_planning", False))
open(req, "w").close()
box._next_check = 0; box.tick()
check(f"restart asked meanwhile: waits for the plan ({fired})", not fired and os.path.exists(req))
gate.set()
pump(5, lambda: not getattr(b, "_planning", False) and not q)
box._next_check = 0; box.tick()
check(f"plan's in (walking): the restart goes ({fired})", fired == [1])
try:
    with open(os.path.join(box.dir, "resume.json")) as f:
        r = json.load(f)
except Exception:
    r = {}
check(f"…and carries the Go to over (walking={r.get('walking')}, goto={r.get('goto')})",
      r.get("walking") and r.get("goto") == list(TGT))

# a plan that never ends doesn't hold the restart for good
fired.clear(); open(req, "w").close(); box._asked_at = 0
b._planning = True
box._next_check = 0; box.tick()
check("planning: waits", not fired)
box._asked_at = time.time() - control.SAFE_WAIT_MAX - 1
box._next_check = 0; box.tick()
check("…but not forever", fired == [1])
b._planning = False
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
