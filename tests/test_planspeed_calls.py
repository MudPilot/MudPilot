"""planspeed_calls (2026-12-01, Dan: "any way we can get rid of the lag when we select a goto location?"): fewer
searches per Go to plan, same answers.
- _dry_route: the raft-shop trip (_raft_trip) and the no-room check (_no_room_on) are only worked out when the dry way
  is longer than double the wet one — they only ever raised the cap above that. Same way chosen as before.
- _no_room_on: no carry_pick (a source search) when no item in the set could be "no room" anyway.
- Danger.warm: the lair monsters' damage worked out in the background — the same numbers mob_dpr gives."""
import os, sys, threading, time
from types import SimpleNamespace as NS
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.danger import Danger
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, w = s.bot, s.world
st.check_needed_items = True
s.state.party = {}

# ---- _dry_route: same answer as the old "cap first" rule, without the raft trip / no-room check when not needed
def mk(n, wet=False):
    return [NS(to=("wet" if (wet and i == n // 2) else (9, i))) for i in range(n)]
calls = {"raft": 0, "room": 0}
def run(route_len, alt_len, raft, short):
    route = mk(route_len, wet=True)
    alt = mk(alt_len) if alt_len is not None else None
    b.held_items = lambda: set()
    b._needy_rooms = lambda here_, r, carry: {"wet"} if any(e.to == "wet" for e in r) else set()
    b._raft_trip = lambda *a: calls.__setitem__("raft", calls["raft"] + 1) or raft
    b._no_room_on = lambda *a: calls.__setitem__("room", calls["room"] + 1) or short
    b._cool["dry_route_note"] = time.time()        # (no log line: it would ask _no_room_on for its words)
    w_route = w.route
    w.route = lambda *a, **k: alt
    try:
        got = b._dry_route((1, 1), (2, 2), route)
    finally:
        w.route = w_route
    cap = 10 ** 6 if short else max(route_len + max(60, route_len), raft)      # the old rule
    want = alt if (alt is not None and len(alt) <= cap) else route
    return got is want
cases = [(50, 80, 0, ""), (50, 120, 0, ""), (50, 120, 300, ""), (50, 300, 200, ""), (50, 300, 0, "no room"),
         (200, 390, 0, ""), (200, 420, 500, ""), (200, 420, 410, ""), (10, None, 999, ""), (10, 70, 0, "")]
for c in cases:
    calls.update(raft=0, room=0)
    same = run(*c)
    base = c[0] + max(60, c[0])
    lazy = c[1] is None or c[1] <= base
    check(f"dry way {c}: same answer as before" + (", no raft trip / no-room check" if lazy else ""),
          same and (not lazy or calls == {"raft": 0, "room": 0}))
for k in ("held_items", "_needy_rooms", "_raft_trip", "_no_room_on"):
    b.__dict__.pop(k, None)

# ---- _no_room_on: carry_pick only when its answer could matter
picks = []
b.carry_pick = lambda s_, own=True: picks.append(s_) or min(s_)
b.held_items = lambda: set()
w_cn, w_items = w.carry_needs, w.items
w.carry_needs = lambda steps, **k: [{90001, 90002}]
w.items = {**w_items, 90001: {"encum": 300, "name": "log raft"}, 90002: {"encum": 50, "name": "canoe"}}
try:
    route = [NS(to=(9, 1))]
    s.state.enc, s.state.coins = None, {}
    b._no_room = {}
    check("weight not known, no 'no room' lately: no source search", b._no_room_on((1, 1), route, set()) == ""
          and not picks)
    s.state.enc = (100, 1000)
    check("room for either one: no source search", b._no_room_on((1, 1), route, set()) == "" and not picks)
    s.state.enc = (900, 1000)
    msg = b._no_room_on((1, 1), route, set())
    check(f"the raft won't fit: asked which it'd get, says so ({msg})", picks and "weighs 300" in msg)
    picks.clear(); s.state.enc = None
    b._no_room = {90001: time.time()}
    msg = b._no_room_on((1, 1), route, set())
    check(f"no room for it lately: asked, says so ({msg})", picks and "lately" in msg)
finally:
    w.carry_needs, w.items = w_cn, w_items
    for k in ("carry_pick", "held_items"):
        b.__dict__.pop(k, None)
    s.state.enc = None

# ---- Danger.warm: the same numbers as working them out on the Go to
s.state.ac, s.state.dr = 58, 11
d = s.danger
t0 = time.perf_counter()
check("warm starts", d.warm(pause=0))
check("not twice at once", not d.warm(pause=0))
for th in threading.enumerate():
    if th.name == "danger-warm":
        th.join()
n = len(d._hit_cache)
print(f"   ({n} lair monsters in {time.perf_counter() - t0:.1f} s)")
check("lair monsters worked out", n > 100)
fresh = Danger(s)
nums = sorted({k[0] for k in d._hit_cache})[::max(1, n // 25)]
same = all(d.mob_dpr(w.monsters[m]) == fresh.mob_dpr(w.monsters[m]) for m in nums)
check(f"same damage a round as a fresh look ({len(nums)} monsters)", same)
s.state.ac = 64
check("AC a few points off: no second warm", not d.warm(pause=0))
s.state.ac = 80
check("AC well off: warms again", d.warm(pause=0))
for th in threading.enumerate():
    if th.name == "danger-warm":
        th.join()
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
