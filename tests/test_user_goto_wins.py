"""#61 (DECISIONS_1220, Dan OK'd 12-21): a Go to you pick (Goto window, map Go to, Run to room) while a route is being
worked out on the planner's thread was dropped — 'Still working out the last route — one moment' — and you had to pick
again. Now yours wins: the plan being worked out (the bot's own — Rego, a comeback, an errand — or an older pick of
yours) is dropped and never sets off, and yours goes the moment it's done. Newest pick wins; a Stop meanwhile drops it."""
import os, sys, threading, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, bgplan
from mudpilot.session import Session
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.send = lambda c, from_bot=False: None
b = s.bot
timers = []


def after(ms, fn):
    timers.append(fn)


def pump(secs=3.0):
    t0 = time.time()
    while time.time() - t0 < secs:
        fns = timers[:]
        del timers[:]
        for f in fns:
            f()
        if not timers and not getattr(b, "_planning", False):
            return
        time.sleep(0.01)


went = []                         # what actually set off


def planner(name, gate):
    """A plan like goto(): works on the planner's thread, then sets off unless stopped meanwhile."""
    def fn(_ask):
        seq0 = b._plan_seq
        gate.wait(5)
        if b._stopped_since(seq0):
            return False
        went.append(name)
        return True
    return fn


from mudpilot import app as appmod
import tkinter as tk
logs = []
fake = type("A", (), {})()
fake.s = s
fake.root = tk.Tk(); fake.root.withdraw(); fake.root.after = after
fake.add_log = logs.append
fake.PLANNING = appmod.App.PLANNING
fake.ask_route = lambda *a, **k: False
fake._var = lambda n: type("V", (), {"set": lambda self, v: None})()
fake.plan_route = lambda fn, where="", _seq=None: appmod.App.plan_route(fake, fn, where, _seq)
open_gate = threading.Event(); open_gate.set()

# 1: your pick while the bot's Rego is being worked out
g = threading.Event()
bgplan.plan(s, planner("rego", g), lambda r, e: None, after=after)
check("Rego's Go to is being worked out", b._planning)
fake.plan_route(planner("yours", open_gate), "there")
check(f"no 'Still working out' — your pick is queued ({logs})", not any("Still working out" in m for m in logs))
g.set(); pump()
check(f"the bot's plan never set off, yours went ({went})", went == ["yours"])

# 2: the bot's own goto_bg (comeback/errand) being worked out: its done() never runs, yours goes
went.clear(); logs.clear(); g = threading.Event(); dones = []
real_goto = b.goto
s.tk_after = after
b.goto = lambda target, **k: planner("comeback", g)(None)
try:
    b.goto_bg((1, 1813), done=dones.append)
    check("comeback's Go to is being worked out", b._planning)
    fake.plan_route(planner("yours", open_gate), "there")
    g.set(); pump()
finally:
    b.goto = real_goto
check(f"comeback's plan dropped, no done() for it, yours went ({went}, {dones})", went == ["yours"] and dones == [])

# 3: two picks of yours while the bot plans: the newest wins
went.clear(); g = threading.Event()
bgplan.plan(s, planner("rego", g), lambda r, e: None, after=after)
fake.plan_route(planner("first", open_gate), "there")
fake.plan_route(planner("second", open_gate), "there")
g.set(); pump()
check(f"newest pick wins ({went})", went == ["second"])

# 4: a pick while an older pick of yours is being worked out: the older one never sets off
went.clear(); g = threading.Event()
fake.plan_route(planner("older", g), "there")
check("your older pick is being worked out", b._planning)
fake.plan_route(planner("newer", open_gate), "there")
g.set(); pump()
check(f"older pick dropped, newer went ({went})", went == ["newer"])

# 5: Stop while your pick waits: nothing goes
went.clear(); g = threading.Event()
bgplan.plan(s, planner("rego", g), lambda r, e: None, after=after)
fake.plan_route(planner("yours", open_gate), "there")
b.drop_parked()                    # Stop
g.set(); pump()
check(f"Stop while it waits: nothing goes ({went})", went == [])
check("no pick left waiting", not getattr(fake, "_pick_waiting", False))
try:
    fake.root.destroy()
except Exception:
    pass
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
