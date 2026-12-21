"""Threads hunt 2026-12-20: bgplan plays the planner's route question (take X? / a door nobody can open) on the
window's thread. If that question raised (a Tk error making or grabbing the Yes/No window — 'grab failed', the window
closing), the error went straight out of the planner's poll: the poll was never rescheduled, so _planning stayed True
for good (no walk, no Go to, no Rego ever again) and Session.send / log stayed swapped for the planner's queue that
nobody drained any more — every command after it silently lost. Now a question that fails counts as No (the safe
answer) and the plan finishes normally."""
import os, sys, time, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, bgplan
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): pass
s.telnet = Tel(); s._entered = True
sent = []
s.send = lambda x, from_bot=False, **k: sent.append(x)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b = s.bot
q = []
def tk_after(ms, f):
    q.append((time.time() + ms / 1000, f))
def pump(secs):
    t0 = time.time()
    while time.time() - t0 < secs:
        now = time.time()
        for x in [x for x in q if x[0] <= now]:
            q.remove(x)
            try:
                x[1]()
            except Exception as e:          # (what Tk does with an after callback that raises: reports it, carries on)
                print("  (Tk would report: %s: %s)" % (type(e).__name__, e))
        if not q:
            return True
        time.sleep(0.005)
    return False

def bad_ask(*a):
    raise RuntimeError("grab failed: another application has grab")

got = []
def fn(ask):
    s.send("look")                              # played back on the window's thread
    return ask(30, 60, "Negative Power Plane")  # the question fails on the window's thread
bgplan.plan(s, fn, lambda r, e: got.append((r, e)), ask=bad_ask, after=tk_after)
pump(5)
check(f"the plan finished (planning={getattr(b, '_planning', None)})", not getattr(b, "_planning", False))
check(f"done() ran with the safe answer, No ({got})", got == [(False, None)])
check("Session.send is the real one again", "send" not in s.__dict__ or not getattr(s.send, "__qualname__", "").startswith("plan."))
sent.clear()
s.send("north")
check(f"a send afterwards isn't swallowed by a dead queue ({sent})", sent == ["north"])

print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
