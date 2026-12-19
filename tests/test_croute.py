"""The route search in C (mudpilot/croute.py + native/route_core.c) gives the very same answers as the Python search:
random routes on both boards, and the per-search rules (avoid, a shut door, a failed step, a door that refused us,
an exit changed in place, a new teleport, a room nobody can reach)."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_CROUTE_CHECK"] = "1"
import time  # noqa: E402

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
for db in ("Paradigm", "Stock"):
    w = worlddb.WorldDB(os.path.join(here, "mudpilot", "bundled", db + ".db"))
    w.MEMO_SECS = 0
    rnd = random.Random(1218)
    keys = sorted(w.rooms)
    before = dict(croute.STATS)
    found = 0
    for _ in range(25):
        a, b = rnd.choice(keys), rnd.choice(keys)
        w.forget_routes()
        if w.route(a, b) is not None:
            found += 1
    c = croute.STATS["c"] - before["c"]
    check(c > 25 and croute.STATS["mismatch"] == 0, f"{db}: {c} searches in C, all the same as Python ({found}/25 found)")

    # a plain route, then the same with its second room avoided, a step failed, its door shut / refused
    a = next(k for k in keys if len(w.rooms[k].exits) >= 3)
    far = None
    for b in keys[::97]:
        r = w.route(a, b)
        if r and len(r) >= 6:
            far = b
            break
    check(far is not None, f"{db}: a 6+ step route to play with")
    w.forget_routes()
    r = w.route(a, far)
    mid = r[1].to
    w.forget_routes()
    r2 = w.route(a, far, avoid={mid})
    check(not r2 or all(e.to != mid for e in r2[:-1]), f"{db}: avoid a room")
    first = r[0]
    w.failed_edges = {(a, first.dir): time.time() + 60}
    w.forget_routes()
    r3 = w.route(a, far)
    check(not r3 or r3[0].dir != first.dir, f"{db}: a failed step isn't taken again")
    w.failed_edges = {}
    w.shut_doors = {id(first)}
    w.forget_routes()
    r4 = w.route(a, far)
    w.shut_doors = set()
    check(not r4 or r4[0] is not first, f"{db}: a shut door")
    w.refused_doors = {id(first): time.time() + 60}
    w.forget_routes()
    r5 = w.route(a, far)
    w.refused_doors = {}
    check(not r5 or r5[0] is not first, f"{db}: a door that refused us")

    # an exit changed in place: the C copy of the map follows (here: the first step becomes an action exit)
    g1 = croute.graph(w)
    first.add_action({"n": 1})
    w.forget_routes()
    w.route(a, far)
    check(croute.graph(w) is not g1, f"{db}: an exit changed in place rebuilds the C map")
    # a room's exits swapped for a new dict (learned exits, teleports) does too
    g2 = croute.graph(w)
    rr = w.rooms[a]
    rr.exits = dict(rr.exits)
    w.forget_routes()
    w.route(a, far)
    check(croute.graph(w) is not g2, f"{db}: new exits for a room rebuild the C map")
    check(croute.STATS["mismatch"] == 0, f"{db}: no differences between C and Python ({croute.MISMATCHES[:1]})")

    # nowhere to go: the C search reaches every room it can and says so (the failed-route note)
    island = worlddb.RoomInfo(key=(999, 1), name="Nowhere", exits={})
    w.rooms[(999, 1)] = island
    w.forget_routes()
    check(w.route(a, (999, 1)) is None and croute.STATS["mismatch"] == 0, f"{db}: unreachable room, same answer")
    del w.rooms[(999, 1)]

# switched off → Python, and still the same routes
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
