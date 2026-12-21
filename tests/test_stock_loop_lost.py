"""Bug hunt 2026-12-20 stock_loops: a solo loop on a stock board (no 'pro') knocked into a room the tracker can't see.

1. 'No exit' where the loop expects one: Paradigm asks 'pro'; a stock board did nothing, so the step went out again
   from the room the tracker only thought it was in, the 2nd 'no exit' walled a REAL exit of that room and the loop
   stopped "no exit n from 1/1966 and no other way on MME's map" (practice server, Ancient Crypt loop on Stock.db:
   moved into 1/1951 without a room showing). Now the first 'no exit' sends a look, and the room on screen re-places
   the tracker. And a 'no exit' for the same room+move from an earlier visit (sorted out by a look, walked on since)
   made the FIRST 'no exit' of a new visit a wall: 1/2307's only exit walled, the Slums loop stopped. Only the same
   move sent again from the room counts now.
2. Lost in the Slums' look-alike streets, _lost_lookalike_goto's one-step Go to went from a guessed look-alike
   (1/1218) and landed in another guess (1/1105): the 'step into the target took you elsewhere' guard (meant for a
   room spell that throws you out) counted it — the second time the loop stopped "tried twice, not looping round
   again". A step from / into a guessed room doesn't count now."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_stock_loop_lost"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import path_from_route, Step
DB = os.path.join(here, "mudpilot", "bundled", "Stock.db")
ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n, flush=True)


st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.board = "Stock"
s = Session(st, world_path=DB); s._no_log_file = True
s.on_alert = lambda m: None; s.on_no_route = lambda m: None
b, w, g = s.bot, s.world, s.state
sent, logs, stops = [], [], []
s.send = lambda c, *a, **k: sent.append(c)
b.send = lambda c, *a, **k: sent.append(c)
_l = b.log
b.log = lambda m, *a, **k: (logs.append(str(m)), _l(m, *a, **k))[1]
_stop = b.stop
b.stop = lambda why="", *a, **k: (stops.append(why), _stop(why, *a, **k))[1]
check("Stock board: no 'pro' to ask", b.locate_off())

# ---- 1. 'no exit' on the loop: look before calling it a wall
seq = [1943, 1944, 1945, 1946, 1947, 1948, 1949, 1950, 1953, 1954, 1955, 1956, 1957, 1958, 1959, 1960, 1961, 1962,
       1963, 1964, 1965, 1966, 1965, 1964, 1963, 1962, 1961, 1960, 1959, 1958, 1957, 1944, 1943]
rt = []
for a_, b_ in zip(seq, seq[1:]):
    rt += w.route((1, a_), (1, b_))
loop = path_from_route(w, (1, 1943), rt, name="crypt loop")
i66 = next(i for i, x in enumerate(loop.steps) if x.room == (1, 1966))
g.candidates = [(1, 1966)]
g.history = [(1, 1966)]
b.start_path(loop, loop=True, checked=True)
b.idx = i66
mv = loop.steps[i66].move.lower()
sent.clear()
b._no_exit = (((1, 1966), mv), time.time() - 20)          # a 'no exit' on an earlier visit, sorted out since
b._resends = (((1, 1966), mv), 0)                          # this visit's first try
b.note_line(mv)                                            # (the game echoes the move)
b.note_line("There is no exit in that direction!")
check(f"1st 'no exit' from 1/1966 {mv}: a look goes out ({sent})", "" in sent)
check(f"... and an old 'no exit' from an earlier visit doesn't make it a wall ({stops}, {logs[-2:]})",
      not any("no exit" in x for x in stops) and ((1, 1966), mv.upper()) not in (getattr(w, "walls", None) or {}))
# the look showed 1/1966 after all (the tracker stays): a 2nd 'no exit' is a wall, as before
b._resends = (((1, 1966), mv), 1)                          # the same move sent again from here
b.note_line(mv)
b.note_line("There is no exit in that direction!")
check(f"2nd 'no exit' from the same room: gone round / stopped as before ({stops[-1:]}, {logs[-2:]})",
      any("no exit" in x for x in stops + logs[-3:]))

# ---- 2. Go to's 'step into the target went elsewhere' guard and guessed look-alikes
b.stop("test reset")
stops.clear()
pl = b.pilot
pl._use = lambda *a, **k: True
pl._build = lambda here: None
b._drifted = lambda *a, **k: False
b.too_strong_rooms = lambda: []
s.tk_after = None
stp = Step("", 0, "N", room=(1, 1218), dest=(1, 1203))


def bounce(guess):
    pl.target = (1, 1203)
    pl.need_plan = False
    pl.last = {"frm": (1, 1218), "dest": (1, 1203), "step": stp, "t": time.time(), "plain": True, "guess": guess}
    pl._here_guessed = guess
    return pl._replan((1, 1105), True)


pl._bounces = {}
bounce(True); bounce(True)
check(f"stepped from / into guessed look-alikes twice: not 'tried twice' ({stops})",
      not any("tried twice" in x for x in stops))
pl._bounces = {}
bounce(False); bounce(False)
check(f"from a room we were sure of, twice: still stops ({stops})", any("tried twice" in x for x in stops))
print("ALL PASS" if ok else "SOME FAILED", flush=True)
os._exit(0 if ok else 1)
