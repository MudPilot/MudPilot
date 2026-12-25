"""12-25 (Dan): a Go to 1/1450 logged "a shortcut opens with black star key — fetching it … beats walking round (43
rooms)" and then the cheapest-way check walked the 43 rooms without the key. The shortcut line is only said when the
plan really takes the shortcut — once per target per 10 minutes."""
import os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
ok = True
def check(n, c):
    global ok
    print(("PASS " if c else "FAIL ") + n)
    ok = ok and bool(c)
from types import SimpleNamespace
from mudpilot.automation import Automation
b = Automation.__new__(Automation)
logs = []
b.log = logs.append
Ex = lambda to: SimpleNamespace(to=to)
keyed = [Ex((1, 1144)), Ex((1, 1450))]
walk = [Ex((1, n)) for n in range(1200, 1242)] + [Ex((1, 1450))]
msg = "Go to: a shortcut opens with black star key — fetching it (~0 rooms, detour included) beats walking round (43 rooms)"
pend = lambda: ((1, 1450), msg, frozenset(tuple(e.to) for e in keyed))
b._shortcut_pending = pend()
b._shortcut_flush((1, 1450), walk)
check(f"the plan walked round: no shortcut line ({logs})", not logs)
b._shortcut_pending = pend()
b._shortcut_flush((1, 1450), keyed)
check("the plan took the shortcut: said", logs == [msg])
b._shortcut_pending = pend()
b._shortcut_flush((1, 1450), keyed)
check("…once, not on every re-plan", logs == [msg])
check("the pending note is used up", b._shortcut_pending is None)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
