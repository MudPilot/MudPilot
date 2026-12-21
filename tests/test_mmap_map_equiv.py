"""RAM stage B1 (12-20): the C route search on the shared, mapped map file (croute.MapGraph) gives exactly the answers
of its own per-process copy (croute.Graph) — and both the Python search's (MUDPILOT_CROUTE_CHECK=1).

Every route() search runs twice, once on each copy of the map, and the two answers must be the same: the same Exit
objects one for one, or the same rooms reached AND touched for a search that finds nothing, or both cut short.
Sampled on Paradigm.db and Stock.db: plain pairs; learned exits (new directions, text moves); exits changed in place;
board fixes; shut / refused doors and failed steps (also inside changed rooms); walls; item exits (have=…); avoid areas;
party level; danger routing (party, soft passes); the party-carry rule; a small max_nodes.

python tests\\test_mmap_map_equiv.py              (sampled: ~1-3 min)
python tests\\test_mmap_map_equiv.py --pairs 400  (tests\\mmap_map_equiv_long.py: thousands of pairs)"""
import os
import random
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_CROUTE_CHECK"] = "1"
os.environ["MUDPILOT_MAPFILE"] = "1"

from mudpilot import croute, mapfile, worlddb  # noqa: E402

fails = 0


def check(ok, what):
    global fails
    print(("PASS " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails += 1


class Both:
    """croute.search, run on the process's own copy and on the mapped file; the two answers compared."""

    def __init__(self, w):
        self.w = w
        self.orig = croute.search
        self.n = self.found = self.exh = self.cut = self.fallback = self.diff = 0
        self.patched_hits = 0
        self.diffs = []
        self.gc = self.gm = None

    def graphs(self):
        w = self.w
        if self.gc is None or not self.gc.current(w):
            self.gc = croute.Graph(w)
        if self.gm is None or not self.gm.current(w):
            self.gm = croute.MapGraph(w, w.__dict__["_mapfile"])
        return self.gc, self.gm

    def __call__(self, w, start, goals, *a):
        gc, gm = self.graphs()
        w.__dict__["_croute_graph"] = gc
        r1 = self.orig(w, start, goals, *a)
        w.__dict__["_croute_graph"] = gm
        r2 = self.orig(w, start, goals, *a)
        w.__dict__["_croute_graph"] = gc
        self.n += 1
        if r1 is croute.NOT_HANDLED or r2 is croute.NOT_HANDLED:
            if r1 is not r2:
                self.fallback += 1                   # (one side gave it to the Python search: the same answer anyway)
            return r1
        same = r1[0] == r2[0]
        if same and r1[0] == "found":
            same = len(r1[1]) == len(r2[1]) and all(x is y for x, y in zip(r1[1], r2[1]))
            self.found += 1
            if gm.patched and any(gm.idx.get(k) in gm.patched for k, _ex in self._steps(start, r2[1])):
                self.patched_hits += 1
        elif same and r1[0] == "exhausted":
            same = set(r1[1]) == set(r2[1]) and set(r1[2] or ()) == set(r2[2] or ())
            self.exh += 1
        elif same:
            self.cut += 1
        if not same:
            self.diff += 1
            if len(self.diffs) < 5:
                self.diffs.append((start, sorted(goals)[:2], croute_show(r1), croute_show(r2)))
        return r1

    @staticmethod
    def _steps(start, steps):
        cur = start
        for ex in steps:
            yield cur, ex
            cur = ex.to


def croute_show(r):
    if r[0] == "found":
        return [(e.dir, tuple(e.to)) for e in r[1]]
    if r[0] == "exhausted":
        return f"{len(r[1])} reached, {len(r[2] or ())} touched"
    return r[0]


def route(w, a, b, **kw):
    w.forget_routes()
    try:
        return w.route(a, b, **kw)
    except Exception as ex:                          # (a rule error is the same on both sides: not what we test)
        return ex


def steps_of(a, r):
    cur, out = a, []
    for ex in r or ():
        out.append((cur, ex))
        cur = ex.to
    return out


def run(db, pairs, seed=1220):
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    w = worlddb.WorldDB(os.path.join(here, "mudpilot", "bundled", db + ".db"))
    mf = w.__dict__.get("_mapfile")
    check(mf is not None, f"{db}: shared map file built and mapped ({mapfile.LAST_ERROR[0]})")
    if mf is None:
        return
    w.MEMO_SECS = 0
    both = Both(w)
    croute.search = both
    before = dict(croute.STATS)
    rnd = random.Random(seed)
    keys = sorted(w.rooms)
    t0 = time.time()
    try:
        g = croute.graph(w)
        check(isinstance(g, croute.MapGraph) and not g.patched, f"{db}: a fresh map is the file's, nothing changed")

        def pairs_(k):
            for _ in range(k):
                yield rnd.choice(keys), rnd.choice(keys)

        # 1. plain pairs
        found = []
        for a, b in pairs_(pairs):
            r = route(w, a, b)
            if isinstance(r, list) and len(r) >= 3:
                found.append((a, b, r))
        # 2. near pairs (more found routes): a few steps along a found route, then somewhere close by
        for a, b, r in found[: pairs // 4]:
            route(w, r[1].to, b)
            route(w, b, a)

        # 3. learned exits: new directions and text moves between rooms near each other (this character's own)
        added = 0
        want = max(10, pairs // 3)
        for a, b, r in found:
            st = steps_of(a, r)
            for i in range(0, len(st) - 2, 3):
                if added >= want:
                    break
                src, dst = st[i][0], st[i + 2][1].to
                mv = rnd.choice(["enter portal", "climb rope", "u", "d", "ne", "sw", "go hole"])
                added += bool(w.add_learned(src, mv, dst))
        check(added > 5, f"{db}: {added} learned exits added")
        g = both.graphs()[1]
        check(isinstance(g, croute.MapGraph) and len(g.patched) >= added // 2,
              f"{db}: rooms with learned exits are this MudPilot's own ({len(g.patched or {})} rooms)")
        for a, b, r in found[: pairs // 2]:
            route(w, a, b)
            route(w, b, a)
        for a, b in pairs_(pairs // 2):
            route(w, a, b)

        # 4. exits changed in place (an action, a door) and board fixes
        n_changed = 0
        for a, b, r in found[pairs // 2: pairs // 2 + 8]:
            ex = r[len(r) // 2]
            if ex.kind == "normal" and not ex.etype:
                ex.add_action({"n": 1, "cmds": ["pull lever"]})
                n_changed += 1
            route(w, a, b)
        if db == "Paradigm":
            from mudpilot import board_fixes
            try:
                board_fixes.apply(w, realm="Paradigm")
            except TypeError:
                board_fixes.apply(w)
            for a, b in pairs_(pairs // 4):
                route(w, a, b)
            for seg in getattr(w, "segments", None) or []:
                st = tuple(seg.get("start") or ()) if isinstance(seg, dict) else None
                if st in w.rooms:
                    route(w, st, rnd.choice(keys))
        w.__dict__.pop("_croute_graph", None)
        g = croute.graph(w)
        check(isinstance(g, croute.MapGraph), f"{db}: still on the shared file after {n_changed} in-place changes "
                                              f"and board fixes ({len(g.patched or {})} rooms changed; "
                                              f"{croute.MAP_ERROR[0]})")

        # 5. shut / refused doors, failed steps, walls — on found routes (some steps in changed rooms)
        changed = tried = 0
        for a, b, r in found[: pairs // 3]:
            r = route(w, a, b)
            if not isinstance(r, list) or len(r) < 3:
                continue
            st = steps_of(a, r)
            s1, s2, s3, s4 = (rnd.choice(st) for _ in range(4))
            w.shut_doors = {id(s1[1]), 12345}
            w.refused_doors = {id(s2[1]): time.time() + 3600, 777: time.time() + 3600}
            w.failed_edges = {(tuple(s3[0]), s3[1].dir): time.time() + 3600}
            w.wall(tuple(s4[0]), s4[1].dir, mins=60)
            r2 = route(w, a, b)
            tried += 1
            changed += not isinstance(r2, list) or [id(e) for e in r2] != [id(e) for e in r]
            w.char = {"gate_any": True}
            route(w, a, b)
            w.char = None
            w.shut_doors, w.refused_doors, w.failed_edges = set(), {}, {}
            w.walls = {}
        check(tried >= 2 and changed == tried, f"{db}: doors shut/refused, failed steps and walls change routes "
                                              f"({changed}/{tried})")

        # 6. item exits (have=), avoid areas, party level, max_nodes
        casts = list((w.item_casts or {}).items())
        for _ in range(min(pairs // 4, 60)):
            if casts:
                cur, pairs_c = rnd.choice(casts)
                items = set()
                for _ex, its in pairs_c:
                    items |= set(its)
                route(w, cur, rnd.choice(keys), have=items)
        for a, b, r in found[: pairs // 4]:
            mid = {ex.to for ex in r[1:-1]}
            route(w, a, b, avoid=frozenset(rnd.sample(sorted(mid), min(3, len(mid)))))
            route(w, a, b, level=rnd.choice([1, 5, 20, 50, 99]))
            route(w, a, b, max_nodes=rnd.choice([50, 500, 5000]))
        w.user_avoid = {r[len(r) // 2].to for _a, _b, r in found[:5]}
        for a, b, r in found[: pairs // 8]:
            route(w, a, b)
        w.user_avoid = None

        # 7. danger routing, a party (chance jumps a soft pass), party carry
        w.danger_fn = lambda room: (room[0] * 7919 + room[1] * 104729) % 9 == 0
        w.char = {"party": True}
        for a, b, r in found[: pairs // 4]:
            route(w, a, b)
        w.char = {"party": True, "party_have": []}
        for a, b in pairs_(pairs // 8):
            route(w, a, b)
        w.danger_fn = None
        w.char = None
    finally:
        croute.search = both.orig
    secs = time.time() - t0
    mism = croute.STATS["mismatch"] - before["mismatch"]
    print(f"     {db}: {both.n} searches compared in {secs:.0f} s — {both.found} found ({both.patched_hits} through "
          f"a changed room), {both.exh} found nothing, {both.cut} cut short, {both.fallback} one side to Python; "
          f"{croute.STATS['c'] - before['c']} C searches checked against Python", flush=True)
    check(both.n > pairs and both.found > pairs // 10, f"{db}: enough searches compared ({both.n})")
    check(both.diff == 0, f"{db}: shared file and own copy give the same answers ({both.diffs[:2]})")
    check(both.fallback == 0, f"{db}: the shared file never needed the Python search where the own copy didn't")
    check(mism == 0, f"{db}: C and Python agree ({croute.MISMATCHES[:1]})")
    return both


def main(pairs=40, dbs=("Stock", "Paradigm")):
    if croute.lib() is None:
        print("SKIP no route_core library for this system (Python search only)")
        print("ALL PASS")
        return 0
    mapfile.CACHE_DIR = tempfile.mkdtemp(prefix="mp-mapcache-")
    for db in dbs:
        run(db, pairs)
    # the file itself: a damaged or foreign file is never read; a second load maps the same file
    import glob
    files = glob.glob(os.path.join(mapfile.CACHE_DIR, "map-*.bin"))
    check(len(files) == len(dbs), f"one map file per map data ({len(files)})")
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    db = os.path.join(here, "mudpilot", "bundled", "Stock.db")
    w = worlddb.WorldDB(db)
    mf = w.__dict__.get("_mapfile")
    w2 = worlddb.WorldDB(db)
    check(mf is not None and w2.__dict__.get("_mapfile") is mf, "a second map load in the same process maps the same file")
    md5 = mapfile.file_md5(db)
    good = open(mf.path, "rb").read()
    tmpd = tempfile.mkdtemp(prefix="mp-mapbad-")

    def opens(data, md5_=md5):
        p = os.path.join(tmpd, f"t{len(os.listdir(tmpd))}.bin")
        with open(p, "wb") as f:
            f.write(data)
        try:
            mapfile.MapFile(p, md5_)
            return True
        except (OSError, ValueError):
            return False
    check(opens(good), "the good file opens")
    real_addr = mapfile._address
    mapfile._address = lambda mm: (_ for _ in ()).throw(OSError("no pythonapi"))
    try:
        p_ = os.path.join(tmpd, "cow.bin")
        with open(p_, "wb") as f:
            f.write(good)
        cow = mapfile.MapFile(p_, md5)
        check(cow.how == "copy-on-write" and list(cow.c_to[:50]) == list(mf.c_to[:50])
              and cow.node(next(iter(w.rooms))) == mf.node(next(iter(w.rooms))),
              "no ctypes.pythonapi (a compiled build): a copy-on-write view, the same arrays")
    finally:
        mapfile._address = real_addr
    check(mf.how == "read-only", f"mapped read-only here ({mf.how})")
    bad = bytearray(good)
    bad[len(bad) // 2] ^= 0xFF
    check(not opens(bytes(bad)), "a damaged file (one byte changed) is never read")
    check(not opens(good[: len(good) - 64]), "a file cut short is never read")
    check(not opens(good, md5_=b"x" * 16), "a file made from another world.db is never read")
    foreign = bytearray(good)
    foreign[8] ^= 1                                   # (format number)
    check(not opens(bytes(foreign)), "a file of another format is never read")
    # a damaged file in the cache (nobody has it open): rebuilt, then mapped
    mapfile.CACHE_DIR = tmpd
    mapfile._open.clear()
    path = os.path.join(tmpd, f"map-{md5.hex()}-{mapfile.code_tag().hex()[:8]}.bin")
    with open(path, "wb") as f:
        f.write(bytes(bad))
    mf2 = mapfile.for_world(w)
    check(mf2 is not None and open(path, "rb").read() == good, "a damaged file in the cache is rebuilt")
    os.environ["MUDPILOT_MAPFILE"] = "0"
    w3 = worlddb.WorldDB(db)
    check(w3.__dict__.get("_mapfile") is None and isinstance(croute.graph(w3), croute.Graph)
          and not isinstance(croute.graph(w3), croute.MapGraph), "switched off: no file, the old copy of the map")
    os.environ["MUDPILOT_MAPFILE"] = "1"
    print("ALL PASS" if not fails else f"{fails} FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    n = 40
    if "--pairs" in sys.argv:
        n = int(sys.argv[sys.argv.index("--pairs") + 1])
    d = ("Stock", "Paradigm")
    if "--db" in sys.argv:
        d = (sys.argv[sys.argv.index("--db") + 1],)
    sys.exit(main(n, d))
