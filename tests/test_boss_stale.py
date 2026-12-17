"""Dan, 2026-12-16: the Bosses list is for bosses he's farming — one killed once days ago and back up for 48 h without
another kill drops off; ones he added by hand or ticked Hunt on stay; a search to add any monster."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

cfg = config.Settings(); cfg.save = lambda: None; cfg.my_name = "Miserable"
s = Session(cfg); s._no_log_file = True
B = s.bosses
B.save = lambda: None
B.data = {}
now = time.time()
bosses = [m for m in s.world.monsters.values() if m.get("boss") and m.get("regen_h") and B.killable(m)]
a, b, c, d = bosses[:4]
regen = B.respawn_secs(a["num"])
B.rec(a).update(last_kill=now - 3600, kills=[{"t": now - 3600}])                     # killed an hour ago
B.rec(b).update(last_kill=now - B.respawn_secs(b["num"]) - 49 * 3600, kills=[{"t": 1}])   # up 49 h, no kill
B.rec(c).update(last_kill=now - B.respawn_secs(c["num"]) - 47 * 3600, kills=[{"t": 1}])       # up 47 h
B.rec(d).update(last_kill=now - B.respawn_secs(d["num"]) - 100 * 3600, kills=[{"t": 1}], hunt=True)
names = {m["name"] for m in B.tracked()}
check("killed lately: listed", a["name"] in names)
check("back up 49 h without a kill: dropped", b["name"] not in names and B.stale(b["num"], now))
check("back up 47 h: still listed", c["name"] in names)
check("ticked Hunt: stays however old", d["name"] in names)
B.track(b)
check("added by hand: stays", b["name"] in {m["name"] for m in B.tracked()})
check("its record (kill history) is kept while hidden", str(b["num"]) in B.data)
hits = B.search(a["name"][:4])
check(f"search finds it ({a['name']!r} in {[m['name'] for m in hits][:5]})", any(m["num"] == a["num"] for m in hits))
check("search: one per name", len({m["name"] for m in hits}) == len(hits))
check("search: empty box, nothing", B.search("") == [])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
