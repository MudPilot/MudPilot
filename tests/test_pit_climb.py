"""2026-11-30, PVE treasure digging (13/211 'dig treasure'): digging too deep drops you into a Dark Pit (13/316-322),
whose only way out is 'climb out'. With a caipora in the pit the game answered "You cannot do that right now!" twice;
the detour counted both as the exit failing, planned round the pit's only exit for 30 minutes, and the loop stood
there "Stopped: lost and no route back to the path". Now a can't-act refusal isn't counted, and the only way out of a
room is never planned round — it's tried again after a moment."""
import os, sys, tempfile, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_pit_climb"))
from mudpilot import config
from mudpilot.session import Session

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.board = "Paradigm"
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

def failed_edges():
    return {k for k, v in (getattr(w, "failed_edges", None) or {}).items() if v > time.time() and k[0] == PIT}

def try_climb(refusal):
    """the detour sends 'climb out' from the pit; the game refuses; the next tick sees the move failed"""
    g.candidates = [PIT]
    b._send_exit(ex)
    now = time.time()
    if refusal == "busy":
        g.cant_act_at = now - 3.5                    # (the walk gives a can't-act 3 s before it looks again)
    g.move_failed += 1
    g.pending.clear()
    b._detour_wait_until = 0
    b.walk([], False)

# 1. "You cannot do that right now!" (a monster in the pit) twice: not the exit's fault
b.detour = [ex]; b._detour_fails = 0
try_climb("busy"); try_climb("busy"); try_climb("busy")
check(f"busy refusals never plan round the climb ({failed_edges()})", not failed_edges())
check(f"…still on the detour ({b.detour})", bool(b.detour))
check(f"…no 'didn't work twice' ({[m for m in logs if 'twice' in m]})", not any("twice" in m for m in logs))

# 2. real failures twice: it's the only way out — try again in a moment, don't plan round it
g.cant_act_at = 0
b.detour = [ex]; b._detour_fails = 0
try_climb("fail"); try_climb("fail")
check(f"only way out never planned round ({failed_edges()})", not failed_edges())
check(f"…says it'll try again ({[m for m in logs if 'only way out' in m]})", any("only way out" in m for m in logs))
check(f"…still on the detour ({b.detour})", bool(b.detour))
n = len(sent)
b.walk([], False)
check(f"…waits a moment before the next climb ({sent[n:]})", "climb out" not in sent[n:])
b._detour_wait_until = 0
for _ in range(3):                                   # (a look may go first)
    g.pending.clear(); b._expect_seq = None
    b.walk([], False)
check(f"…then climbs again ({sent[n:]})", "climb out" in sent[n:])

# 3. a room with other exits still plans round a dud one
w.failed_edges = {}
R = (13, 211)
ex2 = w.rooms[R].exits["N"]
b.detour = [ex2]; b._detour_fails = 0
for _ in range(2):
    g.candidates = [R]; b._send_exit(ex2); g.move_failed += 1; g.pending.clear(); b._detour_wait_until = 0; b.walk([], False)
check(f"a dud exit in a room with others is planned round ({getattr(w, 'failed_edges', {})})",
      (R, "N") in (getattr(w, "failed_edges", None) or {}))
print("ALL PASS" if ok else "SOME FAILED", flush=True); sys.exit(0 if ok else 1)
