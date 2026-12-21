"""Threads hunt 2026-12-20 (PVE 12-18 14:54:50-55): Rego's Go to was being worked out on the route planner's thread
(11 s: 'Go to 15/10023 — started by automation._rego_goto' → 'Walking path' at 14:55:01). Meanwhile Comeback went to
fetch Evolution and Revolution, both on the pier 1/1813: its goto_bg ran goto() on the window's thread, which refuses
while another plan is running — and the caller read that as 'no route': 'Comeback: no route to Evolution — carrying
on' twice in the same seconds. Now a Go to started while another is being worked out waits for it and then goes
(as one did already behind the walker's own re-plan); a Stop meanwhile still drops it, and it never waits forever."""
import os, sys, time, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): self.connected = False
s.telnet = T(); s._entered = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b = s.bot
REGO, PIER = (15, 10023), (1, 1813)
gate = threading.Event()
calls = []
def fake_goto(target, then=None, ask=None, _retry=False, _looked=False):
    on_main = threading.current_thread() is threading.main_thread()
    if getattr(b, "_planning", False) and on_main:
        calls.append((tuple(target), "refused"))
        return False                           # (the real goto(): 'a Go to is being worked out already')
    calls.append((tuple(target), threading.current_thread().name))
    if tuple(target) == REGO:
        gate.wait(5)
    return True
b.goto = fake_goto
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

# 1: Comeback's Go to while Rego's is being worked out
got = []
b.goto_bg(REGO)
time.sleep(0.05)
r = b.goto_bg(PIER, done=got.append)
b.goto_bg(PIER, done=got.append)               # (asked again meanwhile — an errand's retry every 5 s)
check(f"no 'no route' answer while the other plan runs ({got}, {calls})", got == [] and (PIER, "refused") not in calls)
gate.set()
pump(5, lambda: got)
check(f"…it goes once Rego's plan is in, once ({got}, {calls})", got == [True] and calls.count((PIER, "route-plan")) == 1)

# 2: a Stop meanwhile: it doesn't go
gate.clear(); calls.clear(); got = []
b.goto_bg(REGO)
time.sleep(0.05)
b.goto_bg(PIER, done=got.append)
b._stop_seq = getattr(b, "_stop_seq", 0) + 1
gate.set()
pump(1, lambda: False)
check(f"stopped meanwhile: the waiting Go to never starts ({calls})", not any(c[0] == PIER for c in calls) and got == [])

# 3: the plan it waits for is your own Go to (or yours comes meanwhile): that's where you're going — it never starts
gate.clear(); calls.clear(); got = []
mine = {"on": True}
real_fake = b.goto
def users_goto(target, **k):
    if tuple(target) == REGO and mine["on"] and threading.current_thread() is not threading.main_thread():
        b._user_goto_at = time.time()          # (goto(): a Go to from the window — app. / gotodlg.)
    return real_fake(target, **k)
b.goto = users_goto
b.goto_bg(REGO)
time.sleep(0.05)
b.goto_bg(PIER, done=got.append)
gate.set()
pump(1, lambda: False)
check(f"your Go to was being worked out: the bot's own waiting Go to doesn't take over ({calls}, {got})",
      not any(c[0] == PIER for c in calls) and got == [False])
mine["on"] = False; b.goto = real_fake; b._user_goto_at = 0

# 4: never waits forever: a plan that hangs past BG_WAIT_SECS gives the old answer
gate.clear(); calls.clear(); got = []
b.goto_bg(REGO)
time.sleep(0.05)
b.BG_WAIT_SECS = 0.3
b.goto_bg(PIER, done=got.append)
pump(2, lambda: got)
check(f"…after the wait cap: refused as before ({got})", got == [False])
gate.set()
pump(5, lambda: not getattr(b, "_planning", False) and not q)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
