"""planspeed_core (2026-12-01, Dan: "any way we can get rid of the lag when we select a goto location?"): route() and
dist_map() check the map's plain exits through a per-search function (_use_fn) instead of can_use for every exit, and
skip work that can't change an answer. Same answers: every exit on the bundled Paradigm map gets the same yes/no as
can_use under several rule sets, a plain exit costs what _exit_cost says, and routes / distance maps match the ones
searched with can_use itself."""
import os, sys, time, random
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot.worlddb import WorldDB
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
w = WorldDB(os.path.join(here, "mudpilot", "bundled", "Paradigm.db"))
w.load()
exits = [ex for r in w.rooms.values() for ex in r.exits.values()]
rnd = random.Random(5)
keys = sorted(w.rooms)
avoid = frozenset(rnd.choice(keys) for _ in range(3000))
goal = frozenset(rnd.choice(keys) for _ in range(500))
danger = frozenset(rnd.choice(keys) for _ in range(3000))
plain = [ex for ex in exits if ex.kind == "normal" and not ex.etype and not ex.actions]
check(f"most exits are plain ({len(plain)} of {len(exits)})", len(plain) > len(exits) // 2)
some = rnd.sample(plain, 50)
spells = w.__dict__.get("room_spells") or {}


def same_answers(label, **kw):
    bad = 0
    for passable, level, have in ((None, 64, set()), (None, None, None), ({"normal", "door"}, 10, {1, 2})):
        for av, gl in ((None, None), (avoid, goal), (avoid, rnd.choice(keys))):
            fn = w._use_fn(passable, level, have, av, gl)
            for ex in exits:
                if bool(fn(ex)) != w.can_use(ex, passable, level, have, av, gl):
                    bad += 1
    check(f"{label}: _use_fn says what can_use says for all {len(exits)} exits ({bad} differ)", bad == 0)


w.char = {"max_hp": 300, "hangup_pct": 30, "class": 5, "race": 2, "align": "good"}
same_answers("solo, L64 / no level / few kinds")
w.danger_fn = lambda k: k in danger
w._no_danger = True
same_answers("keeping out of dangerous lairs")
w._no_danger = False
w.shut_doors = {id(ex) for ex in some[:25]}
w.refused_doors = {id(ex): time.time() + 600 for ex in some[25:]}
same_answers("shut and refused exits")
w.char = dict(w.char, gate_any=True)
same_answers("the map-only 'any way in?' check")
w.char = {"max_hp": 20, "hangup_pct": 50}
same_answers("20 HP (room spells are walls)")

costs = [ex for ex in plain if not ex.req and not ex.chance]
check(f"a plain exit costs 1 step, as _exit_cost says ({len(costs)})", all(w._exit_cost(ex, None, None) == 1 for ex in costs))
low = [(k, ex.dir) for k, r in w.rooms.items() for ex in r.exits.values() if w._exit_cost(ex, k, set()) < 1]
check(f"every exit costs at least 1 step (_route skips rooms already reached that cheaply) {low[:3]}", not low)
check("no room's spell costs less than nothing", all(w.hurt_cost(k, set()) >= 0 for k in spells))
w.refused_doors = None
check("door_refused only says yes for doors / key doors when nothing's refused",
      not any(w.door_refused(ex, set()) for ex in exits if ex.kind not in ("door", "key")))

# routes and distance maps: the per-search function against can_use itself
w.shut_doors = None
w.char = {"max_hp": 300, "hangup_pct": 30, "class": 5, "race": 2, "align": "good"}
w.refused_doors = {id(ex): time.time() + 600 for ex in some[:10]}
pairs = [((1, 25), (16, 1095)), ((17, 2438), (14, 1812)), ((1, 1), (12, 1800)), ((6, 1245), (1, 297)),
         ((1, 1), (8, 462))] + [(rnd.choice(keys), rnd.choice(keys)) for _ in range(8)]


def answers():
    out = []
    for a, z in pairs:
        for lv, hv in ((64, set()), (None, None)):
            w.forget_routes()
            r = w.route(a, z, level=lv, have=hv)
            out.append(None if r is None else [(ex.to, ex.dir) for ex in r])
    for a, _z in pairs[:5]:
        for rev in (False, True):
            w.forget_routes()
            out.append(sorted(w.dist_map(a, level=64, have=set(), reverse=rev).items()))
    return out


t = time.perf_counter()
new = answers()
t_new = time.perf_counter() - t
real = WorldDB._use_fn
WorldDB._use_fn = lambda self, p, lv, hv, av, gl: (lambda ex: 2 if self.can_use(ex, p, lv, hv, av, gl) else 0)
try:
    t = time.perf_counter()
    old = answers()
    t_old = time.perf_counter() - t
finally:
    WorldDB._use_fn = real
check(f"{len(pairs)} routes x2 and 10 distance maps match can_use's ({t_new:.1f}s vs {t_old:.1f}s)", new == old)
check("some routes found", sum(1 for x in new[:len(pairs) * 2] if x) >= 6)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
