"""12-24 Omni: Go to Gulgulthra (6/3107) bought the mine pass at the Miner's Guild, the party said "everyone has mine
pass" — then the dry-way pass (_dry_route) planned the party as carrying nothing, read the mine-pass gate as water,
went 'round' it (596 rooms, needing the black star key) and took the party through the slums and the Cracked Tunnel
worms. Items every follower is known to carry count, as in the boss pass."""
import os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", tempfile.mkdtemp(prefix="mudpilot_drypass_"))
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Dimebag"; st.check_needed_items = True
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
b, w, g = s.bot, s.world, s.state
PASS_ = next(n for n, i in w.items.items() if i["name"].lower() == "mine pass")
b.held_items = lambda: {PASS_}
b.avoid_set = lambda: set()
b.route_level = lambda: None
g.party = {"Dimebag": {}, "Yang": {}}
here_, goal = (6, 1567), (6, 3107)
route = w.route(here_, goal, have={PASS_})
check(f"with the pass: the Dwarven mines way ({len(route)} rooms)", route and len(route) < 400)
b.party_carry = lambda: frozenset()
r = b._dry_route(here_, goal, route)
check(f"follower not known to carry one: round it, as before ({len(r)})", len(r) > len(route))
logs.clear(); b._cool = {}
b.party_carry = lambda: frozenset({PASS_})
r = b._dry_route(here_, goal, route)
check(f"everyone known to carry a mine pass: the mines way kept ({len(r)})", r is route)
check("…no 'round the water'", not any("round the water" in l for l in logs))
g.party = {}
r = b._dry_route(here_, goal, route)
check("solo with the pass: kept", r is route)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
