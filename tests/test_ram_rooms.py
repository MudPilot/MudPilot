"""12-20 memory (rooms): the map load keeps one int object per room number / light level / shop / npc
(SQLite hands back a new int for every value above 256 — 54k room numbers, 13k different, on Paradigm). Every room
still has exactly the values and types the map file says, and its key is still the rooms dict's own key."""
import os, sqlite3, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot.worlddb import WorldDB

fails = 0


def check(name, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + name)
    fails += 0 if ok else 1


here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for board in ("Paradigm", "Stock"):
    db = os.path.join(here, "mudpilot", "bundled", board + ".db")
    w = WorldDB(db)
    con = sqlite3.connect(db)
    raw = {(mp, rm): (light, shop, npc) for mp, rm, _n, light, shop, npc, *_r in con.execute("SELECT * FROM rooms")}
    delay = {(mp, rm): dl for mp, rm, dl in con.execute("SELECT * FROM room_delay")}
    con.close()
    bad = []
    for k, r in w.rooms.items():
        want = raw.get(k)
        got = (r.light, r.shop, r.npc)
        if (want is None or got != want or [type(x) for x in got] != [type(x) for x in want]
                or r.key is not k or r.delay != int(delay.get(k) or 0) or type(r.delay) is not int
                or type(k[0]) is not int or type(k[1]) is not int):
            bad.append(k)
    check(f"{board}: every room's numbers equal the map file's, same types ({len(bad)} differ)",
          not bad and len(w.rooms) == len(raw))
    for what, get in (("room number", lambda r: r.key[1]), ("light", lambda r: r.light),
                      ("npc", lambda r: r.npc), ("shop", lambda r: r.shop), ("delay", lambda r: r.delay)):
        big = [get(r) for r in w.rooms.values() if not -5 <= get(r) <= 256]
        objs, vals = len({id(v) for v in big}), len(set(big))
        check(f"{board}: one int object per {what} value ({objs} objects for {vals} values)", objs == vals)

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
