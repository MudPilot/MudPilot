"""Threads hunt 2026-12-20: a remote @goto whose route asks the sender 'take X? reply y or n' waits on the planner's
thread for up to 90 s. @stop answered No for it (remote hunt 11-29), but the window's Stop button, a loop picked or
a move typed by hand didn't: the dead plan held the planner — Rego, your next Go to, the walk all 'Calculating
route' — for the full 90 s. Now anything that drops parked Go tos answers that question No too."""
import os, sys, time, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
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
b, rc = s.bot, s.remote
q = []
def tk_after(ms, f):
    q.append((time.time() + ms / 1000, f))
def pump(secs, until=None):
    t0 = time.time()
    while time.time() - t0 < secs:
        now = time.time()
        for x in [x for x in q if x[0] <= now]:
            q.remove(x); x[1]()
        if until and until():
            return True
        time.sleep(0.005)
    return bool(until and until())
s.tk_after = tk_after
rc._channel = "telepath"

def fake_goto(target, then=None, ask=None, **k):
    seq0 = getattr(b, "_stop_seq", 0)
    yes = ask(30, 60, "Negative Power Plane") if ask else False
    return False if b._stopped_since(seq0) else yes
b.goto = fake_goto

for how in ("Stop button", "loop picked", "move typed"):
    q.clear()
    r = rc._goto_bg("Revolution", (1, 16), "Somewhere (1/16)")
    asked = pump(3, until=lambda: getattr(rc, "_route_q", None) is not None)
    check(f"[{how}] the route question went to the sender ({r!r})", asked)
    t0 = time.time()
    if how == "Stop button":
        b.stop("Stopped by you")
    elif how == "loop picked":
        b.user_walk()
    else:
        b.drop_parked()            # (session.send: a move typed by hand while a Go to is parked)
    done = pump(5, until=lambda: not getattr(b, "_planning", False) and not q)
    secs = time.time() - t0
    check(f"[{how}] the planner's free straight away ({secs:.1f} s, not 90)", done and secs < 3)
    check(f"[{how}] question cleared", getattr(rc, "_route_q", None) is None)

# no Stop: an answer from the sender still counts
q.clear()
rc._goto_bg("Revolution", (1, 16), "Somewhere (1/16)")
pump(3, until=lambda: getattr(rc, "_route_q", None) is not None)
rc._route_answer("Revolution", "y")
pump(5, until=lambda: not getattr(b, "_planning", False) and not q)
check(f"a 'y' from the sender still answers it ({logs[-3:]})", any("said yes" in m for m in logs[-3:]))

print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
