"""Dan's call 12-13: a monster set to 'First' (Game Data → Monsters) that walks in mid-fight takes the attack — the
shadow came in a moment before the sorceress and the party stayed on the shadow."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
logs, sent = [], []
b.log = lambda m, *a, **k: logs.append(m)
b.send = lambda c, *a, **k: sent.append(c)
st.attack_cmd, st.bs_attacks, st.auto_combat = "a {target}", False, True
st.attack_spells, st.auto_spells = [], False
names = [n for n in s.world.monster_names if "nanati" in n]
sorc = next(n for n in names if n == "nanati sorceress")
shad = next((n for n in names if "shadow" in n), None) or next(n for n in names if n != sorc)
ms, mh = (s.world.monster_names[sorc]["name"], s.world.monster_names[sorc]), \
         (s.world.monster_names[shad]["name"], s.world.monster_names[shad])
b._no_melee = lambda rec: False
g.in_combat = True
b._melee_on, b._melee_target, b._cool = True, mh[1]["name"], {}
st.monster_order = {}
b.fight([ms, mh])
check(f"no order set: stays on the {shad} ({sent})", not sent)
st.monster_order = {sorc: "first"}
b.fight([ms, mh])
check(f"{sorc} set First walks in: the attack switches to it ({sent})",
      any(c.startswith("a ") for c in sent) and b._melee_target.lower() == sorc)
check(f"…and says so ({logs[-1] if logs else ''})", logs and "set to go first" in logs[-1])
sent.clear(); b.fight([ms, mh])
check(f"…once on it, no more switching ({sent})", not sent)
st.monster_order = {sorc: "first", shad: "first"}
b._melee_target, b._cool = mh[1]["name"], {}
sent.clear(); b.fight([ms, mh])
check(f"already on another First monster: stays ({sent})", not sent)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
