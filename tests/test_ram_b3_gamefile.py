"""RAM B3 (12-20): read-only board game data (MME textblocks, monsters' attack_data) from one shared, mapped file when
the shared map file is on. Off: exactly the old dicts, no file. On: every record identical to the off load (values,
types, order, repr), the load's derived results identical, a damaged file rebuilt, no folder -> the old dicts."""
import copy
import json
import os
import pickle
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from mudpilot import gamefile, mapfile                       # noqa: E402
from mudpilot.worlddb import WorldDB                         # noqa: E402

FAILS = []


def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        FAILS.append(name)


HERE = os.path.dirname(os.path.abspath(__file__))
tmp = tempfile.mkdtemp(prefix="ramb3_")
mapfile.CACHE_DIR = os.path.join(tmp, "mapcache")


def load(db, on):
    os.environ["MUDPILOT_MAPFILE"] = "1" if on else "0"
    w = WorldDB(db)
    w.load()
    return w


def js(x):
    return json.dumps(x, default=dict)


DERIVED = ["room_actions", "remote_opens", "npc_ways", "npc_gives", "quest_steps", "teleports", "scatter", "item_casts",
           "room_cmds", "action_exits", "summons", "summon_triggers", "spells", "gear", "items", "shops",
           "monster_names", "dup_names"]

try:
    for board in ("Stock", "Paradigm"):
        db = os.path.join(HERE, "..", "mudpilot", "bundled", f"{board}.db")
        if not os.path.isfile(db):
            continue
        mapfile.CACHE_DIR = os.path.join(tmp, "mapcache-" + board)
        off = load(db, False)
        check(f"{board} off: plain dicts, no game file",
              type(off.textblocks) is dict and all(type(m.get("attack_data", {})) is dict for m in off.monsters.values())
              and not os.path.isdir(mapfile.CACHE_DIR))
        on = load(db, True)
        tb_a, tb_b = off.textblocks, on.textblocks
        check(f"{board} on: textblocks served from the shared file", isinstance(tb_b, gamefile.Table))
        check(f"{board} textblocks: same keys in the same order, same records and value types",
              list(tb_a) == list(tb_b) and len(tb_a) == len(tb_b)
              and all(tb_a[k] == tb_b[k] and [type(x) for x in tb_a[k]] == [type(x) for x in tb_b[k]] for k in tb_a)
              and list(tb_a.items()) == list(tb_b.items()) and list(tb_a.values()) == list(tb_b.values()))
        check(f"{board} textblocks: missing keys answer like a dict",
              all(tb_b.get(k) is None and k not in tb_b for k in (-1, 0, 10 ** 12, "7", 1.5, None, float("nan")))
              and all((k in tb_b) and tb_b[True if k == 1 else float(k)] == tb_a[k] for k in list(tb_a)[:5] if k != 0))
        nrec = bad = 0
        for n, m in off.monsters.items():
            mb = on.monsters[n]
            if list(m) != list(mb):
                bad += 1
                continue
            for k in m:
                va, vb = m[k], mb[k]
                if k == "attack_data" and isinstance(vb, gamefile.Record):
                    nrec += 1
                    if not (vb == va and va == vb and repr(va) == repr(vb) and js(va) == js(vb) and list(va) == list(vb)
                            and [type(x) for x in va.values()] == [type(x) for x in vb.values()]
                            and dict(va, mtype=0) == dict(vb, mtype=0) and vb.get("nope") is None
                            and ("att" in va) == ("att" in vb)):
                        bad += 1
                elif repr(va) != repr(vb):
                    bad += 1
        check(f"{board} every monster identical ({nrec} attack_data views, {bad} differences)",
              bad == 0 and nrec == sum(1 for m in off.monsters.values() if m.get("attack_data")))
        diff = [a for a in DERIVED if repr(getattr(off, a, None)) != repr(getattr(on, a, None))]
        check(f"{board} the load's derived results identical {diff or ''}", not diff)
        ex_a = {k: [repr(e) for e in r.exits.values()] for k, r in off.rooms.items()}
        ex_b = {k: [repr(e) for e in r.exits.values()] for k, r in on.rooms.items()}
        check(f"{board} every room's exits identical", ex_a == ex_b)
        ad = next(m["attack_data"] for m in on.monsters.values() if isinstance(m.get("attack_data"), gamefile.Record))
        try:
            ad["x"] = 1
            ro = False
        except TypeError:
            ro = True
        check(f"{board} attack_data views are read-only; a copy / pickle is a plain dict",
              ro and type(copy.copy(ad)) is dict and copy.deepcopy(ad) == ad
              and type(pickle.loads(pickle.dumps(ad))) is dict and pickle.loads(pickle.dumps(ad)) == ad)
        on2 = load(db, True)
        check(f"{board} a second load maps the same file (one per process)", on2.textblocks is on.textblocks)
        check(f"{board} the saving: the decoded-record cache stays at most 64",
              all(len(t._cache) <= 64 for t in gamefile._open.values()))
    # damaged files are never read: rebuilt
    import gc
    off = on = on2 = ad = None
    gamefile._open.clear()
    gc.collect()
    mapfile.CACHE_DIR = os.path.join(tmp, "mapcache-damage")
    db = os.path.join(HERE, "..", "mudpilot", "bundled", "Stock.db")
    good = load(db, False)
    w = load(db, True)
    w = None
    gamefile._open.clear()
    gc.collect()
    names = [f for f in os.listdir(mapfile.CACHE_DIR) if f.startswith("game-") and f.endswith(".bin")]
    for f in names:
        p = os.path.join(mapfile.CACHE_DIR, f)
        b = bytearray(open(p, "rb").read())
        b[len(b) // 2] ^= 0xFF
        open(p, "wb").write(bytes(b))
    w = load(db, True)
    check("a damaged file is rebuilt, same records",
          isinstance(w.textblocks, gamefile.Table) and list(w.textblocks.items()) == list(good.textblocks.items())
          and all(w.monsters[n] == m for n, m in good.monsters.items()))
    w = None
    gamefile._open.clear()
    gc.collect()
    for f in names:
        p = os.path.join(mapfile.CACHE_DIR, f)
        if os.path.exists(p) and "-tb-" in f:
            open(p, "r+b").truncate(100)
    w = load(db, True)
    check("a cut-short file is rebuilt", list(w.textblocks.items()) == list(good.textblocks.items()))
    # no place for the file -> the old dicts
    gamefile._open.clear()
    blocker = os.path.join(tmp, "blocker")
    open(blocker, "w").write("x")
    mapfile.CACHE_DIR = os.path.join(blocker, "sub")
    w = load(db, True)
    check("no folder for the file -> the old dicts, same records",
          type(w.textblocks) is dict and w.textblocks == good.textblocks
          and all(type(m.get("attack_data", {})) is dict for m in w.monsters.values())
          and all(repr(w.monsters[n]) == repr(m) for n, m in good.monsters.items()))
finally:
    gamefile._open.clear()
    os.environ.pop("MUDPILOT_MAPFILE", None)
    shutil.rmtree(tmp, ignore_errors=True)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
sys.exit(1 if FAILS else 0)
