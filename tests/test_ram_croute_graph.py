"""Memory (12-20): the C route copy of the map (croute.Graph) keeps no per-exit dict or per-room lists — an
{id(exit): index} dict and a [(index, dir)] list per room were ~34 MB on the Paradigm map. Its exit lookups
(shut / refused doors, failed steps) still find exactly what the old dict and lists did."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_CROUTE_CHECK"] = "1"
os.environ["MUDPILOT_MAPFILE"] = "0"                # (this one checks the process's own copy: croute.Graph)

from mudpilot import croute, worlddb  # noqa: E402

fails = 0


def check(ok, what):
    global fails
    print(("PASS " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails += 1


if croute.lib() is None:
    print("SKIP no route_core library for this system (Python search only)")
    print("ALL PASS")
    sys.exit(0)

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
w = worlddb.WorldDB(os.path.join(here, "mudpilot", "bundled", "Stock.db"))
g = croute.graph(w)
m = g.m
check(not isinstance(getattr(g, "by_id", None), dict), "no {id(exit): index} dict kept")
check(not isinstance(getattr(g, "room_exits", None), dict), "no per-room exit lists kept")
big = [k for k, v in vars(g).items() if isinstance(v, (dict, list)) and len(v) > g.n + 1 and k != "exits"]
check(not big, f"no other per-exit Python containers ({big})")
ids, at = getattr(g, "_ids", None), getattr(g, "_ids_at", None)
size = ids.itemsize * len(ids) + at.itemsize * len(at) if ids is not None and at is not None else 10 ** 9
check(size <= 12 * m, f"exit id lookup is {size // 1024} KB for {m} exits (<= 12 bytes each)")

# every exit found by its id: the index the old dict held (the last one if an exit object is listed twice)
old = {id(ex): i for i, ex in enumerate(g.exits)}
ei = getattr(g, "exit_index", lambda _k: -1)
check(all(ei(k) == i for k, i in old.items()), f"exit_index finds all {len(old)} exits like the old dict")
check(ei(12345) is None and ei(-1) is None and ei("x") is None and ei(None) is None, "unknown ids -> None")

# a room's exits: the same (index, dir) pairs the old per-room lists held, in the room's own order
off = list(g.off)
okr = True
for i in range(g.n_real):
    want = [(e, g.exits[e].dir) for e in range(off[i], off[i + 1])]
    r = w.rooms[g.keys[i]]
    if not callable(g.room_exits) or g.room_exits(i) != want or [d for _e, d in want] != [ex.dir for ex in r.exits.values()]:
        okr = False
        break
check(okr, f"room_exits(i) matches every room's exits ({g.n_real} rooms)")

# the lookups in use: a shut door, a door that refused us, a failed step — C and Python still agree
import random  # noqa: E402
import time  # noqa: E402

rnd = random.Random(1220)
keys = sorted(w.rooms)
w.MEMO_SECS = 0
before = croute.STATS["mismatch"]
tried = changed = 0
for _ in range(400):
    if tried >= 15:
        break
    a, b = rnd.choice(keys), rnd.choice(keys)
    w.forget_routes()
    r = w.route(a, b)
    if not r or len(r) < 3:
        continue
    tried += 1
    cur, steps = a, []
    for e in r:
        steps.append((cur, e))
        cur = e.to
    s1, s2, s3 = rnd.choice(steps), rnd.choice(steps), rnd.choice(steps)
    w.shut_doors = {id(s1[1])}
    w.refused_doors = {id(s2[1]): time.time() + 3600}
    w.failed_edges = {(tuple(s3[0]), s3[1].dir): time.time() + 3600}
    w.forget_routes()
    r2 = w.route(a, b)
    changed += r2 is None or [id(e) for e in r2] != [id(e) for e in r]
    w.shut_doors, w.refused_doors, w.failed_edges = None, None, {}
check(tried >= 10 and changed == tried, f"shut / refused / failed steps change the route ({changed}/{tried})")
check(croute.STATS["mismatch"] == before, "C and Python routes agree with doors shut, refused and failed")

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
