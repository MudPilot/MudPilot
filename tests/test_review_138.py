"""Review of 0.8.227.36-.38 (bug hunt 2026-12-06, review_138).

1. A loop picked while Rego's Go to is still being worked out on the planner's thread: user_walk() drops that Go to
   (it never starts), but the loop's own walk to its start was then refused with 'Still working out the last
   route — one moment' — so nothing went at all. Now the loop's Go to waits for the dropped plan to finish and goes.
   A plan that's still live (not dropped) still says 'one moment', as before; a Stop meanwhile cancels the wait.
2. The spell round clock took monster deaths for wear-offs ('The chilling cloud dissipates into nothing!',
   'The spectre shrieks in fury, and fades from view!', 'The flame elemental utters an eerie wail, and dissipates!'
   — all from Miserable's traces, 12-04/05, each followed by 'You gain N experience.')."""
import os, sys, threading, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, bgplan
from mudpilot.session import Session
from mudpilot.spellclock import SpellClock
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


# ---------------------------------------------------------------- 1. loop picked while Rego plans
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.send = lambda c, from_bot=False: None
b = s.bot

timers = []                      # a stand-in for Tk's root.after: (fn) run by pump()


def after(ms, fn):
    timers.append(fn)


def pump(n=200):
    for _ in range(n):
        if not timers:
            return
        fns = timers[:]
        del timers[:]
        for f in fns:
            f()
        time.sleep(0.01)


release = threading.Event()
rego_went = []


seq0 = getattr(b, "_stop_seq", 0)   # read before the thread starts (a slow thread start would miss the stop)


def rego_plan(_ask):             # Rego's Go to, still being worked out
    release.wait(5)
    if b._stopped_since(seq0):
        return False
    rego_went.append(1)
    return True


bgplan.plan(s, rego_plan, lambda r, e: None, after=after)
check("Rego's Go to is being worked out", b._planning)

from mudpilot import app as appmod
logs, planned = [], []
fake = type("A", (), {})()
fake.s = s
import tkinter as tk
fake.root = tk.Tk(); fake.root.withdraw(); fake.root.after = after
fake.add_log = logs.append
fake.PLANNING = appmod.App.PLANNING
fake.ask_route = lambda *a, **k: False
fake._var = lambda n: type("V", (), {"set": lambda self, v: None})()


def plan_route(fn, where="", _seq=None):
    return appmod.App.plan_route(fake, fn, where, _seq)


fake.plan_route = plan_route
real_plan = bgplan.plan


def spy(session, fn, done=None, ask=None, after=None, ask_in_thread=False):
    planned.append(fn)
    return real_plan(session, fn, done, ask=ask, after=after, ask_in_thread=ask_in_thread)


bgplan.plan = spy
try:
    # what gotodlg does for a loop you're not on: drop what's parked, then walk to the loop's start
    b.user_walk()
    plan_route(lambda ask: "loop-start", "to the loop's start")
    release.set()
    pump()
finally:
    bgplan.plan = real_plan
check(f"the dropped Rego never went ({rego_went})", not rego_went)
check(f"…and the loop's walk to its start went anyway, once it was done (logs {logs})",
      any(f(None) == "loop-start" for f in planned))

# a live plan (nothing dropped): since #61 (12-21) yours wins — that plan is dropped, yours goes when it's done
release.clear()
planned.clear(); logs.clear()
bgplan.plan(s, rego_plan, lambda r, e: None, after=after)
bgplan.plan = spy
try:
    plan_route(lambda ask: "second", "there")
    check(f"a Go to while a live plan's worked out: queued, not 'one moment' ({logs})",
          not any("Still working out" in m for m in logs) and not planned)
    release.set()
    pump()
    check("…and it goes once that plan is done", any(f(None) == "second" for f in planned))
finally:
    bgplan.plan = real_plan

# dropped plan, then Stop before it's done: the queued Go to doesn't go
release.clear()
planned.clear(); logs.clear()
bgplan.plan(s, rego_plan, lambda r, e: None, after=after)
b.user_walk()
bgplan.plan = spy
try:
    plan_route(lambda ask: "third", "there")
    b.drop_parked()                         # Stop
    release.set()
    pump()
finally:
    bgplan.plan = real_plan
check("a Stop while it waits: the queued Go to doesn't go", not planned)

# ---------------------------------------------------------------- 2. spell clock vs monster deaths
for line in ("The chilling cloud dissipates into nothing!",
             "The spectre shrieks in fury, and fades from view!",
             "The flame elemental utters an eerie wail, and dissipates!"):
    c = SpellClock(None)
    c.feed(line, now=1000.0)
    check(f"not a wear-off: '{line}'", not c.events)
for line in ("The mana flux dissipates rapidly.", "The effects of greater bless wear off.",
             "The effects of magic armour wear off!", "(Meditating) The mana flux dissipates rapidly.",
             "[HP=814/MA=477]: The mana flux dissipates rapidly.", "You can see again!"):
    c = SpellClock(None)
    c.feed(line, now=1000.0)
    check(f"a wear-off: '{line}'", c.events)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
