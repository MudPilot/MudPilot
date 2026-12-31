"""Player report 12-30 (0.8.328), a ninja: "equip all didn't equip anything". After a death, sneaking in the temple,
'@equip-all' logged "Sneaking — holding 'eq ninja battle armour' till the next kill" — but the held 'eq's were
dropped, never sent. They're held for real now and go out once the sneak is over and we're out of a fight."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
cfg = config.Settings(); cfg.save = lambda: None; cfg.my_name = "Qzyphus"
s = Session(cfg, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
b.log = lambda m, *a, **k: None
sent = []
s.send = lambda c, *a, **k: sent.append(c)
g.max_hp, g.hp = 143, 143
g.sneaking, g.in_combat = True, False
for n in ("ninja battle armour", "leather belt", "hooded mask"):
    b.send(f"eq {n}")
b.send("eq leather belt")
check(f"sneaking: nothing sent yet ({sent})", not any(c.startswith("eq ") for c in sent))
check("…but held, once each", [c for c, _t in b._sneak_gear_q] ==
      ["eq ninja battle armour", "eq leather belt", "eq hooded mask"])
b._sneak_gear_flush(time.time())
check("still sneaking: still held", not sent and len(b._sneak_gear_q) == 3)
g.sneaking, g.in_combat = False, True
b._sneak_gear_flush(time.time())
check("sneak over but fighting: still held", not sent)
g.in_combat = False
b._sneak_gear_flush(time.time())
check(f"sneak over, out of the fight: all go out in order ({sent})",
      sent == ["eq ninja battle armour", "eq leather belt", "eq hooded mask"] and not b._sneak_gear_q)
sent.clear()
g.sneaking = True
b.send("eq silk gloves")
b._sneak_gear_q[0] = (b._sneak_gear_q[0][0], time.time() - b.SNEAK_GEAR_KEEP - 5)
g.sneaking = False
b._sneak_gear_flush(time.time())
check(f"a stale one (older than {b.SNEAK_GEAR_KEEP} s) is dropped", not sent and not b._sneak_gear_q)
g.sneaking, g.hp = True, 60
b.send("eq silk gloves")
check("under half HP: goes at once, as before", sent == ["eq silk gloves"])
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
