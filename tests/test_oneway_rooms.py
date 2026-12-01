"""2026-12-01 oneway_rooms hunt: the Dark Pit fix (test_pit_climb) only knew a room with ONE exit. 'dig grave' at the
Graveyard Entry 1/816 drops you in the Musty Grottos (45 rooms); the only way out is 'climb ladder' from 1/9462, a room
with two more exits (N, E — deeper into the grottos). "You are held!" twice and the detour planned round the ladder;
the loop stood there "Stopped: lost and no route back to the path" (simserver: 0.1 s in, 0.8 s stopped). Same shape:
17/3236 (four self-loops + 'enter portal'), 13/820 'jump plank', the Flame Pit 15/1127, 1/285 'go path'…
Now: the only way back is never planned round (tried again in a moment), and a loop that finds no way back with exits
failed earlier tries them again (as Go to does) instead of stopping."""
import os, sys, tempfile, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_oneway_rooms"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import path_from_route

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.board = "Paradigm"; st.char_level = 55
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
b, w, g = s.bot, s.world, s.state
b.log = lambda m, *a, **k: logs.append(m)
b.stop = lambda why="", *a, **k: logs.append(why)
g.level = 55
A, B, GROT = (1, 816), (1, 817), (1, 9462)
loop = path_from_route(w, A, w.route(A, B) + w.route(B, A), name="graveyard loop")
g.candidates = [A]
b.start_path(loop, loop=True)
ex = w.rooms[GROT].exits["U"]
check(f"1/9462 has other exits than the ladder ({sorted(w.rooms[GROT].exits)})", len(w.rooms[GROT].exits) > 1)

def failed_edges():
    return {k for k, v in (getattr(w, "failed_edges", None) or {}).items() if v > time.time() and k[0] == GROT}

def try_climb():
    g.candidates = [GROT]
    b._send_exit(ex)
    g.move_failed += 1                               # "You are held!"
    g.pending.clear()
    b._detour_wait_until = 0
    b.walk([], False)

# 1. the ladder fails twice: it's the only way back — try again in a moment, don't plan round it
b.detour = [ex] + w.route(ex.to, A); b._detour_fails = 0
try_climb(); try_climb()
check(f"the ladder never planned round ({failed_edges()})", not failed_edges())
check(f"…says it'll try again ({[m for m in logs if 'only way out' in m]})", any("only way out" in m for m in logs))
check(f"…still on the detour ({b.detour and b.detour[0].dir})", bool(b.detour) and b.detour[0].dir == "U")
check(f"…no stop ({[m for m in logs if 'Stopped' in m]})", not any("Stopped" in m for m in logs))

# 2. the ladder failed earlier (planned round for 30 min) and there's no other way: try it again, don't stop
w.failed_edges = {(GROT, "U"): time.time() + 1800}
w.forget_routes()
b.detour = None; b._resends = (None, 0); b._replan_at = 0; b._drift = []
g.candidates = [GROT]; g.pending.clear(); b._expect_seq = None
n = len(sent)
for _ in range(3):
    if b.detour:
        break
    g.pending.clear(); b._expect_seq = None; b._replan_at = 0
    b.walk([], False)
check(f"no 'lost and no route back' ({[m for m in logs if 'Stopped' in m]})", not any("Stopped" in m for m in logs))
check(f"…a way back through the ladder ({b.detour and [e.dir for e in b.detour]})",
      bool(b.detour) and b.detour[0].dir == "U")
check(f"…and it climbs ({sent[n:]})", "climb ladder" in sent[n:])
check(f"…says why ({[m for m in logs if 'failed earlier' in m]})", any("failed earlier" in m for m in logs))
print("ALL PASS" if ok else "SOME FAILED", flush=True); sys.exit(0 if ok else 1)
