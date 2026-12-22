"""memgrow (12-21): what a character holds in memory while it plays stays capped, and nothing that reads it loses the
window it needs.
  * WorldDB.prune_expired: remembered routes / failed searches past MEMO_SECS / FAIL_SECS go once a minute (they
    can't be served, so answers don't change) instead of waiting for the next route to be stored."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MUDPILOT_DATA_DIR", tempfile.mkdtemp(prefix="mp_memgrow_"))
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DEFAULT_BOARD", "Main")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from mudpilot.worlddb import WorldDB

ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n, flush=True)


# ------------------------------------------------------------------ WorldDB.prune_expired
w = WorldDB(os.path.join(ROOT, "mudpilot", "bundled", "Stock.db"))
rooms = sorted(r for r in w.rooms if r[0] == 1)
a, b = rooms[0], rooms[len(rooms) // 2]
r1 = w.route(a, b)
check("a route is remembered", len(w._memo) >= 1)
now = time.time()
w._memo[("old",)] = (now - w.MEMO_SECS - 5, [])
w._memo[("young",)] = (now - 5, [])
w.__dict__.setdefault("_fails", {})
w._fails[("oldfail",)] = (now - w.FAIL_SECS - 5, frozenset({a}))
w._fails[("newfail",)] = (now - 1, frozenset({a}))
n = w.prune_expired()
check(f"expired entries dropped ({n})", n == 2 and ("old",) not in w._memo and ("oldfail",) not in w._fails)
check("young entries kept", ("young",) in w._memo and ("newfail",) in w._fails)
check("the same route comes back", w.route(a, b) == r1)
w._memo[("old",)] = (now - w.MEMO_SECS - 5, [])
w._plan_lock.acquire()
import threading
res = []
t = threading.Thread(target=lambda: res.append(w.prune_expired()))
t.start(); t.join(2)
w._plan_lock.release()
check("never waits on a planner holding the lock", res == [0] and ("old",) in w._memo)

# ------------------------------------------------------------------ a forgotten scrolled-back MUD screen / Log pane
from types import SimpleNamespace
import tkinter as tk
from mudpilot import app as A
root = tk.Tk(); root.withdraw()
ap = object.__new__(A.App)
ap.root = root
ap.s = SimpleNamespace(settings=SimpleNamespace(scrollback_lines=500))
ap.term = tk.Text(root, state="disabled")
ap.term.mark_set("partial", "end-1c"); ap.term.mark_gravity("partial", "left")
ap.backscroll = SimpleNamespace(add=lambda segs, keep: None)
ap._following = lambda: False                        # scrolled back
ap._autoscroll = lambda follow, new=0: None
ap._scrolled_back, ap._back_since, ap._user_scroll_at = True, time.time(), 0.0
St = SimpleNamespace(tag="cx")


def lines():
    return int(ap.term.index("end-1c").split(".")[0])


for i in range(1400):
    ap.add_line([(f"line {i}", St)])
check(f"scrolled back, being looked at: kept up to 3x ({lines()})", 1400 <= lines() <= 1502)
ap._back_since = time.time() - A.SCROLLED_BACK_IDLE - 5
ap.add_line([("one more", St)])
check(f"scrolled back and untouched {A.SCROLLED_BACK_IDLE // 60} min: trimmed to the back-scroll ({lines()})",
      lines() <= 502)
ap._user_scroll_at = time.time()
for i in range(700):
    ap.add_line([(f"again {i}", St)])
check(f"you scrolled again: the view stays put again ({lines()})", lines() > 1000)
ap._scrolled_back = False
ap._following = lambda: True
ap.add_line([("following", St)])
check(f"following: trimmed as before ({lines()})", lines() <= 502)

ap.logbox = tk.Text(root, state="disabled")
ap._log_follow, ap._log_new = False, 0
ap._log_back_at = time.time()
ap.log_jump = SimpleNamespace(winfo_ismapped=lambda: True, pack=lambda **k: None, configure=lambda **k: None)
for i in range(A.LOG_PANE_KEEP + A.LOG_PANE_KEEP // 4):
    ap.add_log(f"log {i}")
n = int(ap.logbox.index("end-1c").split(".")[0])
check(f"Log pane scrolled back, looked at: not trimmed ({n})", n > A.LOG_PANE_KEEP * 1.2)
ap._log_back_at = time.time() - A.SCROLLED_BACK_IDLE - 5
ap.add_log("one more")
n = int(ap.logbox.index("end-1c").split(".")[0])
check(f"Log pane scrolled back and left: trimmed ({n})", n <= A.LOG_PANE_KEEP + 2)
root.destroy()

# ------------------------------------------------------------------ Bot._provoked_at: only the last PROVOKE_SECS count
from mudpilot import config
from mudpilot.session import Session
st_ = config.Settings(); st_.save = lambda: None; st_.my_name = "Miserable"
ss = Session(st_)
bot = ss.bot
ss.state.candidates = [(1, 5)]
ss.state.view = SimpleNamespace(monsters=[("kobold thief", None)], items=[], exits={})
now = time.time()
bot._provoked_at = {(f"mob{i}", (1, i)): now - bot.PROVOKE_SECS - 10 for i in range(600)}
bot._provoked_at[("orc", (1, 5))] = now - 5
bot._note_provoke("You hit the kobold thief for 12 damage!")
pv = bot._provoked_at
check(f"old provoked entries let go ({len(pv)} left)", len(pv) <= 3)
check("a fresh one is kept, the new one noted", ("orc", (1, 5)) in pv and ("kobold thief", (1, 5)) in pv)
check("provoked answers the same", bot._provoked("kobold thief") and bot._provoked("orc") and not bot._provoked("mob3"))

# ------------------------------------------------------------------ Scripters.seen: other players' rooms, last SEEN_FOR
from mudpilot import scripters as SC
sc = ss.scripters
now = time.time()
sc.seen = {f"Player{i}": {(1, j): now - SC.SEEN_FOR - 30 for j in range(50)} for i in range(40)}
sc.seen["Fresh"] = {(1, 7): now - 10, (1, 8): now - SC.SEEN_FOR - 30}
sc._seen_pruned = 0.0
sc._note("Newbie", (1, 9), now)
check(f"old sightings let go ({sum(len(v) for v in sc.seen.values())} left)",
      set(sc.seen) == {"Fresh", "Newbie"} and sc.seen["Fresh"] == {(1, 7): now - 10})
check(f"sightings within JUST_THERE ({SC.JUST_THERE} s) are always kept", SC.JUST_THERE <= SC.SEEN_FOR)

# ------------------------------------------------------------------ the Back-scroll setting has a ceiling
sk = A.scrollback_keep
check("Back-scroll: the setting as is", sk(SimpleNamespace(scrollback_lines=20000)) == 20000)
check(f"Back-scroll: at most {A.SCROLLBACK_MAX:,} lines", sk(SimpleNamespace(scrollback_lines=1000000)) == A.SCROLLBACK_MAX)
check("Back-scroll: at least 500, blank = 5,000", sk(SimpleNamespace(scrollback_lines=10)) == 500
      and sk(SimpleNamespace(scrollback_lines=0)) == 5000 and sk(SimpleNamespace(scrollback_lines="x")) == 5000)

print("ALL PASS" if ok else "SOME FAILED", flush=True)
os._exit(0 if ok else 1)
