"""#22 (Dan, 12-21: "do b"): errand ping-pong. Omni 12-20 15:07: a raft errand's walk needed the king crab claw → claw
moved up; the claw's walk needed the raft → raft moved up; 4 Go tos in 20 s. Now when the item to move up is the one the
current item was moved up FOR, they need each other: no more swapping, the walk goes as planned. An ordinary 'needs an
item this errand gets later' still moves it up (once)."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import MPath
st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.check_needed_items = True
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): pass
s.telnet = T(); s._entered = True
w, b, g = s.world, s.bot, s.state
logs = []
b.log = lambda m, *a, **k: logs.append(m)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
RAFT, CLAW = 690, 1289
mp = MPath("Go to 1/1813 Pier", "", "", "")
mp.resolved = True
b.errands._is_leg = lambda ea, mp_: True
need = {"now": [CLAW]}
b.missing_items = lambda mp_: (list(need["now"]), [])
b.errands.active = {"todo": [{"num": RAFT, "kind": "shop", "room": (1, 1813)},
                             {"num": CLAW, "kind": "monster", "room": (16, 287)}],
                    "started": time.time(), "at": None, "tries": 0}
# 1. the raft's walk needs the claw: claw moved up (as before)
b.start_path(mp)
todo = [t["num"] for t in b.errands.active["todo"]]
check(f"raft's walk needs the claw: claw moved up first ({todo})", todo == [CLAW, RAFT])
# 2. the claw's walk needs the raft: they need each other — no swap back
logs.clear()
need["now"] = [RAFT]
mp2 = MPath("Go to 16/287 Sandbar", "", "", ""); mp2.resolved = True
walked = False
try:
    b.start_path(mp2)
except ZeroDivisionError:
    walked = True                # (past the reshuffle into walking a path with no steps: what we want)
todo = [t["num"] for t in b.errands.active["todo"]]
check(f"claw's walk needs the raft: not swapped back ({todo})", todo == [CLAW, RAFT])
check(f"…logged ({[l for l in logs if 'each need' in l]})", any("each need the other" in l for l in logs))
check(f"…walks the claw leg as planned (walked={walked})", walked)
check("…and no 'getting it first'", not any("getting" in l and "first" in l for l in logs))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
