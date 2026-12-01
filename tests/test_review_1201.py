"""review_1201 (2026-12-01 review of the changes since 0.8.227.18): _callers gives what inspect.stack() gave; the
held-items cache follows a reloaded item list; the Dark Pit's only-way retry and the uncounted "You cannot do that
right now!" resends both have a cap (they could send the same move every few seconds for ever)."""
import os, sys, tempfile, time, inspect
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_review_1201"))
from mudpilot import config, automation
from mudpilot.session import Session

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)

# 1. _callers(1, 3) / _callers(2, 10) == inspect.stack()[1:4] / [2:12]
def inner(skip, n, lo, hi):
    a = automation._callers(skip, n)
    b = [(os.path.basename(f.filename), f.function) for f in inspect.stack()[lo:hi]]
    return a, b
def mid(*a):
    return inner(*a)
def outer(*a):
    return mid(*a)
a, b = outer(1, 3, 1, 4)
check(f"_callers(1, 3) = inspect.stack()[1:4] ({a})", a == b and a[0][1] == "mid")
a, b = outer(2, 10, 2, 12)
check(f"_callers(2, 10) = inspect.stack()[2:12] ({a[:2]})", a == b and a[0][1] == "outer")

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.board = "Paradigm"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
logs, stops, sent = [], [], []
s.log = lambda m, *a, **k: logs.append(m)
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
b, w, g = s.bot, s.world, s.state
b.log = lambda m, *a, **k: logs.append(m)
b.stop = lambda why="", *a, **k: stops.append(why)
s.on_alert = lambda *a, **k: None

# 2. held items: same pack text, a reloaded item list (same size) → worked out again
num = next(n for n, it in w.items.items() if it.get("name") == "golden lion key")
g.carrying = "golden lion key"; g.keys = ""
check("held: the key", num in (b.held_items() or set()))
old = w.items
w.items = {k: (dict(v, name="something else") if k == num else v) for k, v in old.items()}
check("held: a reloaded list without it: not held", num not in (b.held_items() or set()))
w.items = old

# 3. the Dark Pit's only way out that never works: tried again ONLY_WAY_TRIES times, then stop (not for ever)
from mudpilot.megamud_files import read_mp
mpf = os.path.join(os.environ["MUDPILOT_DATA_DIR"], "treasure_digging.mp")
os.makedirs(os.path.dirname(mpf), exist_ok=True)
with open(mpf, "w") as f:
    f.write("[treasure digging][MudPilot]\n[FFFF:Terra Fuego:Jungle Trail, Lagoon]\n"
            "B6D00051:B6D00051:1:-1:0:::\nB6D00051:0000:[dig treasure]\n")
g.candidates = [(13, 211)]
b.start_path(read_mp(mpf), loop=True)
PIT = (13, 322)
ex = w.rooms[PIT].exits["@climb out"]
b.detour = [ex]; b._detour_fails = 0
g.cant_act_at = 0
for i in range(2 * b.ONLY_WAY_TRIES + 2):
    if stops:
        break
    g.candidates = [PIT]
    b.detour = b.detour or [ex]
    b._send_exit(ex)
    g.move_failed += 1; g.pending.clear(); b._resends = (None, 0)
    b._detour_wait_until = 0
    b.walk([], False)
check(f"a climb that never works stops in the end ({stops}, after {i} tries)",
      any("only way out" in m for m in stops) and i <= 2 * b.ONLY_WAY_TRIES)
check(f"...not before {b.ONLY_WAY_TRIES} rounds ({i})", i >= 2 * b.ONLY_WAY_TRIES - 1)

# 4. "You cannot do that right now!" over and over: not counted at first, counted after EATEN_MAX in a row
b._resends = (None, 0); b._eaten = (None, 0, 0)
key_room, mv = PIT, "climb out"
b._resend_guard(key_room, mv)                        # first send
ns = []
for _ in range(b.EATEN_MAX + 3):
    g.cant_act_at = time.time()
    b._resend_guard(key_room, mv)
    ns.append(b._resends[1])
check(f"eaten moves aren't counted at first ({ns[:3]})", ns[:b.EATEN_MAX] == [0] * b.EATEN_MAX)
check(f"...then they are ({ns[b.EATEN_MAX:]})", ns[-1] > 0)
print("ALL PASS" if ok else "SOME FAILED", flush=True); sys.exit(0 if ok else 1)
