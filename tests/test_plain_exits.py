"""RAM stage B2a (12-20): with the shared map file on, the ~95% plain exits are slim worlddb.PlainExit objects
(48 bytes, not an Exit's 136). They must answer everything exactly as the Exit they stand in for — and routes,
distance maps, pockets, leads_to and every other walk helper must come out the same.

Each map is loaded twice in one process: setting off (every exit an Exit, today's objects) and on (PlainExit +
MapGraph). Compared:
- every room, every exit: all fields, methods, repr, == both ways, the MegaMUD exits code;
- the same exit object every time it's read (id / `is` — croute, shut/refused doors key on it);
- route() on many random pairs, also after the same learned exits, walls, refused doors, avoid areas and a party
  level on both; dist_map forward/reverse, pocket, leads_to, _walk_len;
- off: no PlainExit anywhere; a write that would change a plain exit's constants fails loudly.

python tests\\test_plain_exits.py               (sampled: 250 pairs a map, ~1.5 min)
python tests\\test_plain_exits.py --pairs 3000  (longer)"""
import os
import random
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mudpilot import croute, mapfile, worlddb  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAIRS = int(sys.argv[sys.argv.index("--pairs") + 1]) if "--pairs" in sys.argv else 250
fails = 0


def check(ok, what):
    global fails
    print(("PASS " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails += 1


def load(db, on):
    os.environ["MUDPILOT_MAPFILE"] = "1" if on else "0"
    w = worlddb.WorldDB(db)
    w.load()
    w.MEMO_SECS = 0
    return w


def sig(ex):
    return (ex.dir, ex.to, ex.etype, ex.visible, ex.door, ex.kind, tuple(ex.actions), ex.req, ex.chance,
            ex.item_cast, ex.scatter, ex.needs_actions, tuple(map(str, ex.action_cmds())), tuple(ex.text_commands),
            ex.text_command, ex.action_items(), ex.accepts("go"), repr(ex))


def rsig(r):
    return None if r is None else [(e.dir, tuple(e.to), e.etype, e.kind) for e in r]


def both(fn):
    """fn(world) on each world; the answers (exits turned into their fields) must match."""
    def norm(v):
        if isinstance(v, (worlddb.Exit, worlddb.PlainExit)):
            return ("EX", v.dir, tuple(v.to), v.etype, v.kind)
        if isinstance(v, dict):
            return {k: norm(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [norm(x) for x in v]
        if isinstance(v, (set, frozenset)):
            return sorted(map(repr, (norm(x) for x in v)))
        return v
    return norm(fn(A)), norm(fn(B))


for dbname in ("Stock.db", "Paradigm.db"):
    db = os.path.join(HERE, "mudpilot", "bundled", dbname)
    mapfile.CACHE_DIR = tempfile.mkdtemp(prefix="mp-plain-")
    A, B = load(db, False), load(db, True)
    print(f"--- {dbname}: {len(A.rooms)} rooms", flush=True)

    # 1. structure
    pa = sum(isinstance(e, worlddb.PlainExit) for r in A.rooms.values() for e in r.exits.values())
    pb = sum(isinstance(e, worlddb.PlainExit) for r in B.rooms.values() for e in r.exits.values())
    tot = sum(len(r.exits) for r in A.rooms.values())
    check(pa == 0, f"{dbname} off: no PlainExit ({pa})")
    check(pb > 0.9 * tot and pb == getattr(B, "plain_exits", -1),
          f"{dbname} on: {pb} of {tot} exits slim ({pb / max(1, tot):.1%})")
    check(list(A.rooms) == list(B.rooms), f"{dbname}: same rooms in the same order")
    bad = []
    for k, ra in A.rooms.items():
        rb = B.rooms[k]
        if list(ra.exits) != list(rb.exits):
            bad.append((k, "keys"))
            continue
        for d, ea in ra.exits.items():
            eb = rb.exits[d]
            if sig(ea) != sig(eb) or not (ea == eb) or not (eb == ea) or (ea != eb) or (eb != ea):
                bad.append((k, d))
            elif eb is not rb.exits[d] or eb is not B.rooms[k].exits.get(d):
                bad.append((k, d, "identity"))
        if worlddb.megamud_exits_code(ra.exits) != worlddb.megamud_exits_code(rb.exits):
            bad.append((k, "code"))
    check(not bad, f"{dbname}: every exit reads the same on and off, same object each read ({bad[:5]})")
    pe = next(e for r in B.rooms.values() for e in r.exits.values() if isinstance(e, worlddb.PlainExit))
    try:
        hash(pe)
        check(False, "PlainExit is unhashable like Exit")
    except TypeError:
        check(True, "PlainExit is unhashable like Exit")
    wrote = []
    for what in ("etype", "req", "visible", "door", "chance", "item_cast", "scatter", "spare"):
        try:
            setattr(pe, what, 1)
            wrote.append(what)
        except AttributeError:
            pass
    check(not wrote, f"writing a plain exit's constants fails loudly ({wrote})")
    # add_action: the same as on an Exit (its own list, the map generation bumped, == still matches its twin)
    ka, da = next((k, d) for k, r in B.rooms.items() for d, e in r.exits.items() if isinstance(e, worlddb.PlainExit))
    g0 = worlddb.EXITS_GEN[0]
    acted = lambda: sum(e.actions is not worlddb._NO_ACTIONS for r in B.rooms.values() for e in r.exits.values()
                        if isinstance(e, worlddb.PlainExit))
    n0 = acted()
    A.rooms[ka].exits[da].add_action({"n": 1, "cmds": ["pull lever"]})
    B.rooms[ka].exits[da].add_action({"n": 1, "cmds": ["pull lever"]})
    ea, eb = A.rooms[ka].exits[da], B.rooms[ka].exits[da]
    check(sig(ea) == sig(eb) and ea == eb and worlddb.EXITS_GEN[0] == g0 + 2 and eb.actions is not worlddb._NO_ACTIONS
          and acted() == n0 + 1,
          f"{dbname}: add_action on a plain exit works as on an Exit (and only that exit)")
    check(B.spends_item(pe) == "" and getattr(pe, "_spends", 0) is None, "spends_item on a plain exit: '' (no cache)")
    check(__import__("sys").getsizeof(pe) <= 64, f"PlainExit is small ({__import__('sys').getsizeof(pe)} bytes)")

    # 2. routes, plain
    rnd = random.Random(20261220)
    keys = sorted(A.rooms)
    pairs = [(rnd.choice(keys), rnd.choice(keys)) for _ in range(PAIRS)]
    near = []
    for a in rnd.sample(keys, min(len(keys), PAIRS // 4)):
        dm = A.dist_map(a, max_nodes=400)
        if dm:
            near.append((a, rnd.choice(sorted(dm))))
    diff = found = 0
    for a, b in pairs + near:
        ra, rb = A.route(a, b), B.route(a, b)
        found += ra is not None
        if rsig(ra) != rsig(rb):
            diff += 1
    check(diff == 0, f"{dbname}: route() same on {len(pairs) + len(near)} pairs ({found} found, {diff} differ)")

    # 3. the same character changes on both: learned exits, walls, refused doors, avoid areas, level
    learned = 0
    for a, b in pairs[:400]:
        r = A.route(a, b)
        if r and len(r) > 3 and learned < 25:
            ok1 = A.add_learned(a, "enter portal", r[2].to)
            ok2 = B.add_learned(a, "enter portal", r[2].to)
            check(ok1 == ok2, f"{dbname}: add_learned same answer {a}") if ok1 != ok2 else None
            learned += bool(ok1)
        if r and len(r) > 5 and rnd.random() < 0.3:
            k_, d_ = r[len(r) // 2 - 1].to, r[len(r) // 2].dir
            A.wall(k_, d_)
            B.wall(k_, d_)
    doors = [(k, d) for k, r in A.rooms.items() for d, e in r.exits.items() if e.kind == "door"]
    for k, d in rnd.sample(doors, min(40, len(doors))):
        A.refuse_door(A.rooms[k].exits[d])
        B.refuse_door(B.rooms[k].exits[d])
    A.forget_routes()
    B.forget_routes()
    av = frozenset(rnd.sample(keys, 800))
    diff = found = 0
    for i, (a, b) in enumerate(pairs):
        kw = {}
        if i % 3 == 1:
            kw["avoid"] = av
        if i % 3 == 2:
            kw["level"] = rnd.choice((1, 10, 30, 60))
        try:
            ra = A.route(a, b, **kw)
        except TypeError:
            kw = {}
            ra = A.route(a, b)
        rb = B.route(a, b, **kw)
        found += ra is not None
        if rsig(ra) != rsig(rb):
            diff += 1
    check(diff == 0, f"{dbname}: route() same after {learned} learned exits, walls, refused doors, avoid, level "
                     f"({len(pairs)} pairs, {found} found, {diff} differ)")

    # 4. the Python walk helpers
    starts = rnd.sample(keys, 40)
    d1 = sum(1 for s in starts if (lambda p: p[0] != p[1])(both(lambda w, s=s: w.dist_map(s, max_nodes=20000))))
    d2 = sum(1 for s in starts if (lambda p: p[0] != p[1])(both(lambda w, s=s: w.dist_map(s, reverse=True, max_nodes=20000))))
    d3 = sum(1 for s in starts[:20] if (lambda p: p[0] != p[1])(both(lambda w, s=s: w.pocket(s, cap=3000))))
    d4 = sum(1 for s in starts[:10] if (lambda p: p[0] != p[1])(both(lambda w, s=s: w.leads_to(s))))
    d5 = sum(1 for a, b in pairs[:60] if (lambda p: p[0] != p[1])(both(lambda w, a=a, b=b: w._walk_len(a, b))))
    check(d1 == d2 == d3 == d4 == d5 == 0,
          f"{dbname}: dist_map fwd/rev, pocket, leads_to, _walk_len the same ({d1}/{d2}/{d3}/{d4}/{d5} differ)")
    del A, B
    os.environ.pop("MUDPILOT_MAPFILE", None)

print("ALL PASS" if fails == 0 else f"{fails} FAILED")
sys.exit(0 if fails == 0 else 1)
