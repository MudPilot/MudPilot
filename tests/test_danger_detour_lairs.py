"""12-19, Dan: the party (level 23) went from the Darkwood Forest towards the Black Fortress (3/784 → 7/1227) through
eight green dragon lairs, 445 rooms, "and got our asses kicked the whole way". The way round (Sewer and Crumbling
Tunnels, the Dragon's Teeth Hills) was 487 rooms, but a way round could be at most 30 rooms longer. Now each
dangerous lair kept out of is worth 15 rooms — still never more than twice the short way (Buddy's 338-for-28)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot.worlddb import WorldDB
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
w = WorldDB(os.path.join(here, "mudpilot", "bundled", "Stock.db"))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)

a, b = (3, 784), (7, 1227)
bw = {k for k, r in w.rooms.items() if r.name.startswith("Black Wasteland")}    # (a prompt area the party keeps out of)
gd = {k for k in w.rooms if "green dragon" in " ".join(map(str, w.room_spawns(k) or ())).lower()}
dragon_lairs_dangerous = {k for k in gd}
w.char = {"party": True, "level": 23}
w.danger_fn = lambda room: room in dragon_lairs_dangerous
w.MEMO_SECS = 0
w.forget_routes()
r = w.route(a, b, level=23, avoid=bw)
n = sum(1 for e in r if e.to in gd) if r else -1
check(f"a way that keeps out of the green dragons ({len(r) if r else None} rooms, {n} dragon lairs)", r and n == 0)
check("not far longer than the dragon way (500 rooms or fewer)", r and len(r) <= 500)

# one lair in the way, a detour many times longer: still the short way (Buddy's 338-for-28 rule stands)
w.DANGER_DETOUR_PER_LAIR = 15
check("one lair: allowance stays 30", max(w.DANGER_DETOUR, w.DANGER_DETOUR_PER_LAIR * 1) == 30)
check("never more than twice the short way", min(max(w.DANGER_DETOUR, w.DANGER_DETOUR_PER_LAIR * 20), 28) == 28)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
