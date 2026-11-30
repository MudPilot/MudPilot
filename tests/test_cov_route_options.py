"""Coverage (bug hunt 2026-11-29): WorldDB.route's options on the real map — avoid (the goal itself still allowed),
goal as a set, start already there, user_avoid (route-preview strikes), passable exit kinds, level-restricted exits,
the memo handing out copies, and room_spawns (lair list first, no duplicates)."""
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
w = s.world
def rooms(start, r):
    out, cur = [tuple(start)], tuple(start)
    for ex in r or []:
        cur = tuple(ex.to); out.append(cur)
    return out

r = w.route((1, 1), (1, 4))
check(f"Town Gates to 1/4 ({rooms((1, 1), r)})", r is not None and rooms((1, 1), r)[-1] == (1, 4))
check("start = goal: empty route", w.route((1, 1), (1, 1)) == [])
gs = w.route((1, 1), {(1, 3), (1, 100)})
check("goal set: one step to either", gs is not None and len(gs) == 1 and tuple(gs[0].to) in {(1, 3), (1, 100)})
ra = w.route((1, 1), (1, 4), avoid=frozenset({(1, 3)}))
check(f"avoid 1/3: goes round ({len(ra or [])} steps)", ra is not None and (1, 3) not in rooms((1, 1), ra)[1:-1])
rg = w.route((1, 1), (1, 3), avoid=frozenset({(1, 3)}))
check("avoid holding the goal: the goal is still allowed", rg is not None and rooms((1, 1), rg)[-1] == (1, 3))
r[:] = []
check("the memo hands out copies (a caller's change doesn't stick)", len(w.route((1, 1), (1, 4)) or []) >= 2)
w.user_avoid = {(1, 3)}
try:
    ru = w.route((1, 1), (1, 4))
    check("user_avoid: struck-off room not walked through", ru is not None and (1, 3) not in rooms((1, 1), ru)[1:-1])
    ru = w.route((1, 1), (1, 3))
    check("user_avoid: still reaches a struck-off goal", ru is not None and rooms((1, 1), ru)[-1] == (1, 3))
finally:
    w.user_avoid = None
    w.forget_routes()

# a door: with only 'normal' exits passable the route can't use it
door = next(((k, ex) for k, rm in w.rooms.items() if k[0] == 1 for ex in rm.exits.values()
             if ex.kind == "door" and "picklocks" not in (ex.etype or "").lower() and tuple(ex.to) in w.rooms), None)
if door:
    k, ex = door
    rd = w.route(k, tuple(ex.to))
    rn = w.route(k, tuple(ex.to), passable={"normal"}, max_nodes=3000)
    check(f"door {k} {ex.dir}: passable by default", rd is not None)
    check("passable={'normal'}: never through that door", rn is None or all(e.kind == "normal" for e in rn))

# a level-restricted exit: low level can't, high level can (or goes round)
lv = None
for k, rm in w.rooms.items():
    for ex in rm.exits.values():
        m = re.search(r"\(Level:?\s*(\d+)", ex.etype or "")
        if m and int(m.group(1)) > 5 and tuple(ex.to) in w.rooms and ex.kind == "restricted":
            lv = (k, ex, int(m.group(1)))
            break
    if lv:
        break
if lv:
    k, ex, need = lv
    lo = w.route(k, tuple(ex.to), level=1, max_nodes=5000)
    hi = w.route(k, tuple(ex.to), level=999, max_nodes=5000)
    check(f"level exit {k} {ex.dir} (L{need}): level 1 never takes it", lo is None or (lo[0].dir != ex.dir or len(lo) > 1))
    check("level 999 gets there", hi is not None)

# room_spawns
lair = next((k for k, rm in w.rooms.items() if re.match(r"\(Max \d+\):\s*\d", rm.lair or "")), None)
check("found a lair room", lair is not None)
if lair:
    sp = w.room_spawns(lair)
    nums = [m.get("Number") or id(m) for m, _h in sp]
    check(f"room_spawns {lair}: lair monsters first ({[h for _m, h in sp][:4]})", sp and sp[0][1] == "lair")
    check("no monster listed twice", len(nums) == len(set(nums)))
check("room_spawns: a room not on the map = []", w.room_spawns((999, 999)) == [])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
