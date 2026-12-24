"""Dan, 12-23: a Go to that can't tell which room this is walks a room or two itself — peeking every way first and
never stepping into a boss, a monster that attacks on sight or a fight that could kill you; up to 10 steps."""
import os, sys, time, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot.feelout import FeelOut
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print((("PASS " if c else "FAIL ") + n).encode("ascii", "replace").decode())

class St:
    def __init__(self):
        self.on_peek, self.view, self.view_seq, self.in_combat, self.candidates = [], None, 0, False, [(1, 1), (1, 2)]
        self._title_guess = False
    @property
    def room(self):
        return self.candidates[0] if len(self.candidates) == 1 else None

sent, logs, replans = [], [], []
st = St()
b = types.SimpleNamespace(st=st, cfg=types.SimpleNamespace(hands_off=False), walking=False, status="", _locate_at=0,
                          log=logs.append, send=sent.append, locate_now=lambda why="": sent.append("pro") or True,
                          replan=lambda *a, **k: replans.append(a),
                          is_aggressive=lambda r, s="": bool(r.get("aggr")),
                          _fight_too_strong=lambda recs, here=True: 999.0 if any(r.get("big") for r in recs) else 0.0)
f = FeelOut(b)
def show(exits, mobs=()):
    st.view = RoomView("Rocky Path", set(exits), [(m, r) for m, r in mobs], [], [], time.time()); st.view_seq += 1
def peek(mobs=(), dark=False):
    v = RoomView("(dark)" if dark else "Rocky Path", {"N"}, [(m, r) for m, r in mobs], [], [], time.time())
    for cb in st.on_peek:
        cb(v)

show({"N", "E", "W"})
check("starts", f.start((15, 1053)) and f.active)
f.tick(); check(f"peeks the first way ({sent[-1:]})", sent[-1] == "l east")
peek([("hill giant", {"aggr": 1})])
f.tick(); check(f"…then the next ({sent[-1:]})", sent[-1] == "l north")
peek([("dark-elf archmage", {"boss": 1})])
f.tick(); check(f"…and the last ({sent[-1:]})", sent[-1] == "l west")
peek([("rat", {})])
sent.clear(); f.tick()
check(f"steps into the only room that isn't deadly ({sent})", sent == ["west"])
f.job["moved_t"] -= 2; f.tick()
check(f"asks where it is after the step ({sent})", "pro" in sent)
st.candidates = [(15, 900)]
f.tick()
check(f"room known: goes on with the Go to ({replans})", replans and replans[0][0] == (15, 1053) and not f.active)

# every way deadly: stops, never walks
st.candidates = [(1, 1), (1, 2)]; sent.clear(); logs.clear()
show({"N", "S"})
f.start((15, 1053)); f.tick(); peek([("giant", {"big": 1})]); f.tick(); peek([("drake", {"aggr": 1})]); f.tick()
check(f"every way out deadly: no step, waits to look again ({sent})", not any(c in ("north", "south") for c in sent)
      and f.active and any("every way out looks dangerous" in l.lower() for l in logs))
f.job["blocked_until"] = 0; sent.clear(); f.tick()
check(f"…then looks again ({sent})", sent and sent[0].startswith("l "))
f.job["t"] -= f.GIVE_UP_SECS; f.job["blocked_until"] = 0; f.job["asked"] = None
f.job["peeked"] = {"N": [("giant", {"big": 1})], "S": [("drake", {"aggr": 1})]}; f.tick()
check("…and gives up only at the time limit", not f.active)

# keeps going up to 10 rooms, then gives up
st.candidates = [(1, 1), (1, 2)]; sent.clear(); logs.clear()
show({"N"})
f.start((15, 1053))
for i in range(f.MAX_STEPS + 2):
    f.tick(); peek(); f.tick()
    if f.job:
        f.job["moved_t"] -= 10; st.view_seq += 1; f.tick()
steps = sum(1 for c in sent if c == "north")
check(f"walks up to {f.MAX_STEPS} rooms, then stops ({steps})", steps == f.MAX_STEPS == 40 and not f.active)

# your Stop / something else walking ends it
show({"N"}); f.start((15, 1053)); b.walking = True; f.tick()
check("something else walking: ends", not f.active)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
