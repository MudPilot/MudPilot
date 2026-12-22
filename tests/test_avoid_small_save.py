"""(Dan 12-21) An avoided area's short way is only offered (y/n, 10 s count) when it saves a real amount — at least
20 rooms and a quarter of the trip. Saving 1 room: the safe way, no question."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.avoid_mode = "ask"
s = Session(st); s._no_log_file = True
b = s.bot
class Ex:
    def __init__(self, to): self.to = to
class R:
    def __init__(self, n): self.name = n
BAD = (9, 9)
class W:
    def __init__(self, short, safe): self.short, self.safe = short, safe
    def route(self, here, target, level=None, have=None, avoid=None, **k):
        if avoid:
            return [Ex((1, i)) for i in range(self.safe)]
        return [Ex(BAD)] + [Ex((2, i)) for i in range(self.short - 1)]
    def room(self, k): return R("Black Wasteland" if k == BAD else "x")
b.avoid_for = lambda t, h: {BAD}
b._opener_route = lambda *a, **k: None
b._shortcut_route = lambda here, target, lvl, avoid, have, route: route
b._npp_only_ok = lambda area: False
asked = []
def ask(short, long, area):
    asked.append((short, long)); return True

s.world = W(115, 116)
r = b._plan_route((0, 0), (5, 5), ask=ask)
check(f"1 room saved: no question, safe way ({asked})", not asked and len(r) == 116)
s.world = W(100, 115)
r = b._plan_route((0, 0), (5, 5), ask=ask)
check(f"15 rooms saved: still no question ({asked})", not asked and len(r) == 115)
s.world = W(100, 160)
r = b._plan_route((0, 0), (5, 5), ask=ask)
check(f"60 rooms saved (37%): asked ({asked})", asked == [(100, 160)])
asked.clear(); b._trip_allow = {}
s.world = W(300, 330)
r = b._plan_route((0, 0), (5, 5), ask=ask)
check(f"30 of 300 saved (10%): no question ({asked})", not asked and len(r) == 330)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
