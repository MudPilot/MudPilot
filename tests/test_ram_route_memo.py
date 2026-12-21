"""ram_growth 2026-12-20: WorldDB's route memo and reverse-exit index stay small over a long session.
 - the memo kept every whole-map dist_map (~0.7-1 MB each on Paradigm) until something called forget_routes: entries
   older than MEMO_SECS (never served again) are dropped, and the dist_maps kept at once are capped by total rooms;
 - failed-search notes ('every room reached', ~0.5 MB each) past FAIL_SECS are dropped, not kept until 17;
 - the reverse-exit index (built once, kept all session) is a flat tuple per room, not a list of pairs
   (15.8 → 7.5 MB on Paradigm) — and reverse dist_maps come out exactly the same."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
from mudpilot.worlddb import WorldDB

ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n, flush=True)


w = WorldDB(os.path.join(here, "mudpilot", "bundled", "Paradigm.db"))
cls = type(w)

# 1. many whole-map dist_maps: the rooms kept stay under the cap, the newest is always kept, and served from memo
starts = list(w.rooms)[::900][:60]
for s in starts:
    w.dist_map(s)
maps = [v for v in w._memo.values() if isinstance(v[1], dict)]
rooms = sum(len(v[1]) for v in maps)
check(f"dist_maps kept under the cap ({len(maps)} maps, {rooms:,} rooms <= {cls.MEMO_MAP_ROOMS:,})",
      rooms <= cls.MEMO_MAP_ROOMS and len(maps) < len(starts))
last = w.dist_map(starts[-1])
check("the newest map is served from the memo", w.dist_map(starts[-1]) is last)
first = w.dist_map(starts[0])
check("a dropped map is worked out again, the same", first == w._dist_map(starts[0]))

# 2. entries past MEMO_SECS go at the next store (once a minute)
r = w.route((1, 1), (1, 20))
check("a route is remembered", any(isinstance(v[1], tuple) for v in w._memo.values()))
for k, v in list(w._memo.items()):
    w._memo[k] = (v[0] - cls.MEMO_SECS - 5, v[1])
w.__dict__.pop("_memo_pruned", None)
w.route((1, 1), (1, 30))
check(f"expired entries dropped ({len(w._memo)} left)", len(w._memo) == 1)
check("a fresh route still answers the same", w.route((1, 1), (1, 20)) == r)
n_before = len(w._memo)
w.route((1, 1), (1, 40))                       # (inside the minute: no scan, nothing young dropped)
check("young entries are kept", len(w._memo) == n_before + 1)

# 3. reverse index: flat tuples, same answers as walking every room's exits
w._memo = {}
d = w.dist_map((13, 503), reverse=True)
inc = w._rev_exits
check("reverse index holds flat tuples", all(isinstance(v, tuple) and len(v) % 2 == 0 for v in inc.values()))
pairs = {}
for k, rm in w.rooms.items():
    for ex in rm.exits.values():
        pairs.setdefault(ex.to, []).append((k, ex))
same = all(list(zip(v[0::2], v[1::2])) == pairs.get(to) for to, v in inc.items()) and len(pairs) == len(inc)
check("reverse index = every exit into each room, in order", same)
# the reverse map agrees with forward searches for a few rooms it reaches
probe = [k for k in list(d)[::max(1, len(d) // 8)]][:8]
fw = all(len(w.route(k, (13, 503)) or []) == d[k] for k in probe if k != (13, 503))
check(f"reverse steps match forward routes ({len(probe)} rooms)", fw)

# 4. failed-search notes (each holds every room the search reached): past FAIL_SECS they go at the next note
w._fails = {}
for i in range(5):
    w._fail_note(("fk", i), None, touched=set(list(w.rooms)[:5000]))
check("failed searches noted", len(w._fails) == 5)
for k, v in list(w._fails.items()):
    w._fails[k] = (v[0] - cls.FAIL_SECS - 5, v[1])
w._fail_note(("fk", "new"), [(1, 1), (1, 2)])
check(f"expired failed-search notes dropped ({len(w._fails)} left)", list(w._fails) == [("fk", "new")])
check("a fresh note still answers", w._failed_already(("fk", "new"), [(99, 99999)]) and
      not w._failed_already(("fk", 0), [(99, 99999)]))
w._fail_note(("fk", "young"), [(1, 1)], touched={(1, 1)})
check("young notes are kept", len(w._fails) == 2)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
