"""Threads hunt 2026-12-20: a Stop that lands while a Go to is in its last checks on the route planner's thread
(bgplan) — _goto_check (pockets, up to 3000 rooms each; a door question) and _light_first — still set off: goto()
looked for a Stop only before those checks, and start_path ran after them regardless. Now a Stop any time before the
walk starts means it doesn't start (and nothing it parked meanwhile is left to start it later)."""
import os, sys, time, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
here_ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
st.auto_spells = st.auto_bless = st.auto_rest = st.auto_heal = False
st.check_needed_items = False; st.stop_before_boss = False; st.danger_check = False
s = Session(st, world_path=os.path.join(here_, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
from mudpilot.automation import Automation as _A
_A.DEFAULT_PROMPT_AREAS = (); _A.DEFAULT_PROMPT_MAP_AREAS = ()
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): pass
s.telnet = Tel(); s._entered = True
logs, sent = [], []
s.log = lambda m, *a, **k: logs.append(m)
s.send = lambda x, from_bot=False, **k: sent.append(x)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b, w, g = s.bot, s.world, s.state

q = []
def tk_after(ms, f):
    q.append((time.time() + ms / 1000, f))
def pump(secs=10, until=None):
    t0 = time.time()
    while time.time() - t0 < secs:
        now = time.time()
        for x in [x for x in q if x[0] <= now]:
            q.remove(x); x[1]()
        if until and until():
            return True
        time.sleep(0.005)
    return bool(until and until())
idle = lambda: not getattr(b, "_planning", False) and not q
s.tk_after = tk_after

START, TGT = (1, 3), (1, 16)
check("there's a way to walk", bool(w.route(START, TGT)))

in_check, go_on = threading.Event(), threading.Event()
real_check = b._goto_check
def slow_check(*a, **k):
    if threading.current_thread() is not threading.main_thread():
        in_check.set()
        go_on.wait(5)                  # (the pockets / a door question: seconds on the mini PC)
    return real_check(*a, **k)
b._goto_check = slow_check

def run(stop_how):
    b.walking = False
    b.path = None
    g.candidates = [START]
    in_check.clear(); go_on.clear()
    got = []
    b.goto_bg(TGT, done=got.append)
    check(f"[{stop_how}] planned on the worker thread", in_check.wait(5) and b._planning)
    if stop_how == "button":
        b.stop("Stopped by you")       # the Stop button, on the window's thread, while the worker's still checking
    else:
        b.user_walk()                  # a loop picked meanwhile (the window's thread)
    go_on.set()
    pump(until=idle)
    check(f"[{stop_how}] the plan's over", idle())
    check(f"[{stop_how}] stopped while it was being worked out: not walking (walking={b.walking})", not b.walking)
    check(f"[{stop_how}] nothing parked to start it later", not b.parked())
    check(f"[{stop_how}] the caller's done() didn't run ({got})", got == [])

run("button")
run("loop picked")

# and with no Stop it still goes
g.candidates = [START]; b.walking = False
in_check.clear(); go_on.set()
b.goto_bg(TGT)
pump(until=idle)
check(f"no Stop: it walks (walking={b.walking})", b.walking)

print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
