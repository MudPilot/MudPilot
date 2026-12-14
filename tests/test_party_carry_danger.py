"""12-14 Omni wipe: a party Go to (Miner's Guild -> Quaggoths) had a 101-room way that needs a mine pass; not knowing
whether every follower carries one, _party_carry_way swapped in an 835-room way through 30 worm lairs, and the red worms
in the Cracked Tunnel killed the party. The swap must never take a more dangerous way."""
import os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", tempfile.mkdtemp(prefix="mudpilot_carrydanger_"))
from types import SimpleNamespace as NS
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
b, w = s.bot, s.world
short = [NS(to=(6, i), kind="item") for i in range(101)]
long_ = [NS(to=(7, 1000 + i), kind="normal") for i in range(835)]
b._carry_short = lambda rt: [1] if rt is short else []
w.route = lambda *a, **k: long_
w.item_name = lambda n: "mine pass"
b.avoid_set = lambda: set()
b._dry_keep = lambda t: frozenset()
b.route_level = lambda: None
b.every_item = lambda: set()
danger = {(7, 1408), (7, 1434), (7, 1486)}
b.danger_room = lambda r: r in danger
r = b._party_carry_way((6, 1567), (6, 1811), short)
check(f"the way without the pass goes through worm lairs: keeps the short way ({len(r)})", r is short)
check(f"…and says why ({logs[-1:]})", logs and "dangerous lair" in logs[-1] and "keeping the 101-room way" in logs[-1])
danger.clear()
b._cool = {} if isinstance(getattr(b, "_cool", None), dict) else getattr(b, "_cool", None)
r = b._party_carry_way((6, 1567), (6, 1811), short)
check(f"no more dangerous: takes the way that needs nothing ({len(r)})", r is long_)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
