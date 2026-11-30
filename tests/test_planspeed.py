"""planspeed (2026-11-29 realm sweep): Go to planning took up to 26 s before the first step (Black Fortress), most of
it the farm round in errands.source_for searching the whole map from each of up to 12 lairs to find the ones within
LAIR_HOP. dist_map(max_dist=N) stops at N steps and gives the same steps for every room up to N; max_nodes /
max_dist are in its memo key. Also (Revolution, 11/30): gear modes sent 'wear faded shawl' ~640 times a day — his
Meditate set had it under Worn, Base under Back; an item on in another slot counts as on."""
import os, random, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

# ---- gear modes: the shawl in Back, the Meditate set lists it under Worn
st = config.Settings(); st.save = lambda: None; st.my_name = "Revolution"
s = Session(st); s._no_log_file = True
g = s.gearmodes
st.gear_modes = {"base": {"Back": "faded shawl", "Worn": "diamond emblem"},
                 "meditate": {"Worn": ["diamond emblem", "faded shawl"]}}
s.state.carrying = "faded shawl (Back), diamond emblem (Worn), silver ring"
check(f"meditate: nothing to wear ({g.plan('meditate')})", g.plan("meditate") == [])
check("base: nothing either", g.plan("base") == [])
s.state.carrying = "faded shawl, diamond emblem (Worn)"
check(f"shawl off altogether: worn again, once ({g.plan('meditate')})", g.plan("meditate") == ["wear faded shawl"])
st.gear_modes = {"base": {"Finger": ["gold ring", "gold ring"]}}
s.state.carrying = "gold ring (Finger), gold ring"
check(f"two of the same ring: the second still goes on ({g.plan('base')})", g.plan("base") == ["wear gold ring"])

# ---- dist_map cut short at max_dist: the same steps for every room up to it
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
w = s.world
rng = random.Random(29)
rooms = sorted(k for k, r in w.rooms.items() if r.exits)
starts = rng.sample(rooms, 25)
near_odd = sorted(set(getattr(w, "scatter", {}) or {}))[:8]      # random drops: the cut-short map falls back
starts += [k for k in near_odd if k in w.rooms]
bad, t_full, t_cut = [], 0.0, 0.0
for k in starts:
    t = time.time(); full = w._dist_map(k); t_full += time.time() - t
    t = time.time(); cut = w._dist_map(k, max_dist=25); t_cut += time.time() - t
    want = {r: d for r, d in full.items() if d <= 25}
    got = {r: d for r, d in cut.items() if d <= 25}
    if want != got:
        bad.append(k)
check(f"{len(starts)} starts: rooms within 25 steps and their steps match the whole map ({bad[:3]})", not bad)
check(f"cut short is faster ({t_cut:.2f} s vs {t_full:.2f} s)", t_cut < t_full)

# ---- memo key: a cut-short map is never served to a caller that wants the whole one
w.forget_routes()
k = starts[0]
small = w.dist_map(k, max_dist=3)
whole = w.dist_map(k)
check(f"whole map after a cut-short one ({len(small)} then {len(whole)} rooms)", len(whole) > len(small))
w.forget_routes()
few = w.dist_map(k, max_nodes=5)
whole2 = w.dist_map(k)
check(f"max_nodes is in the key too ({len(few)} then {len(whole2)})", len(whole2) == len(whole) > len(few))
again = w.dist_map(k, max_dist=3)
check("a cut-short ask is served from the whole map", again is whole2)

# ---- a search that found nothing: another goal none of its rooms leads to is no search, the rest are as before
w.forget_routes()
hub = (1, 1)
t = time.time(); r1 = w._route(hub, (17, 2862), level=60, have=set()); t1 = time.time() - t
check(f"Hedge Maze 17/2862 from Town Gates: no way ({t1:.2f} s), remembered", r1 is None and w._fails)
t = time.time(); r2 = w._route(hub, (17, 2874), level=60, have=set()); t2 = time.time() - t
check(f"17/2874, another Hedge Maze room: no way, no search ({t2:.3f} s)", r2 is None and t2 < 0.05)
goals = rng.sample(rooms, 40) + [(17, 2859), (17, 2880), (17, 2894), (12, 2369)]
diff = []
for gk in goals:
    a_ = w._route(hub, gk, level=60, have=set())
    keep = w._fails
    w._fails = {}
    b_ = w._route(hub, gk, level=60, have=set())
    w._fails = keep
    sig = lambda r: None if r is None else [(e.to, e.dir) for e in r]
    if sig(a_) != sig(b_):
        diff.append(gk)
check(f"{len(goals)} goals: the same route (or none) with and without what's remembered ({diff[:3]})", not diff)
w.forget_routes()
check("a new exit on the map forgets it (forget_routes)", not w._fails)

# ---- the farm round: same rooms as with whole-map searches
er = s.bot.errands
s.state.level = 30; st.auto_get_items = True
num = next((n for n, it in w.items.items() if (it.get("name") or "").lower() == "black star key"), None)
s.state.candidates = [(1, 2738)]
w.forget_routes()
t = time.time(); src = er.source_for(num, frm=(1, 2738)); dt = time.time() - t
orig = w.dist_map
w.dist_map = lambda start, *a, max_dist=None, **kw: orig(start, *a, **kw)   # the old whole-map searches
w.forget_routes()
t = time.time(); src0 = er.source_for(num, frm=(1, 2738)); dt0 = time.time() - t
w.dist_map = orig
check(f"black star key from 1/2738: {(src or {}).get('kind')} round of {len((src or {}).get('rooms') or [])} rooms, "
      f"same as the whole-map way ({dt:.1f} s vs {dt0:.1f} s)", src and src == src0)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
