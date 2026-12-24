"""Dan, 12-24 (idea from mudengine): once a cheaper area spell is sure to kill everything left, cast it instead of the
big one — its least damage after resists covers every monster's HP left; not before the room's been hit."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.spells import calc, spell_kind
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
st.auto_combat = st.auto_nuke = True; st.use_area_min = True; st.multi_min_mobs = 2
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
b, g, w = s.bot, s.state, s.world
g.level = 50; g.max_ma, g.ma = 500, 400
area = sorted([sp for sp in w.spells.values() if spell_kind(sp) == "full" and int(sp.get("ManaCost") or 0) > 0
               and calc(sp, 50, None, 0, 0).round_dmg > 20 and int(sp.get("Learnable") or 0)],
              key=lambda sp: int(sp["ManaCost"]))
cheap, big = area[0], area[-1]
check(f"two area spells ({cheap['Name']} {cheap['ManaCost']} / {big['Name']} {big['ManaCost']})", cheap is not big)
s.known_spell_dicts = lambda: [cheap, big]
b.spellcasting = lambda: 200
b.aoe_blocked = lambda: False
mon = next(m for m in w.monsters.values() if (m.get("hp") or 0) >= 300 and not m.get("undead") and calc(cheap, 50, m, 200, 0).full_resist == 0 and calc(cheap, 50, m, 200, 0).per_cast > 0 and not s.spellbook.useless(m, cheap))
mobs = [(mon["name"], mon), ("big " + mon["name"], mon), ("fat " + mon["name"], mon)]
cl = s.combatlog
cl.fight_dmg.clear()
check("not hit yet: keeps the big one", b._area_finisher(big, mobs) is None)
least = calc(cheap, 50, mon, 200, 0)
lo = least.per_cast * least.min / max(1, (least.min + least.max) / 2)
cl.fight_dmg[mon["name"].lower()] = 3 * (mon["hp"] - lo + 1)     # each has just under the cheap spell's least left
got = b._area_finisher(big, mobs)
check(f"nearly dead room: the cheap one finishes it ({got and got['Name']})", got is cheap)
check("…and the log says so", any("Finishing the room with" in l for l in logs))
cl.fight_dmg[mon["name"].lower()] = 3 * (mon["hp"] - lo * 3)     # more left than the cheap one's least
check("not sure to kill: keeps the big one", b._area_finisher(big, mobs) is None)
cl.fight_dmg[mon["name"].lower()] = 3 * mon["hp"]
check("one monster in the room: never", b._area_finisher(big, mobs[:1]) is None)
g.ma = int(cheap["ManaCost"]) - 1 + int(b._spell_reserve() or 0)
check("can't afford it: keeps the big one", b._area_finisher(big, mobs) is None)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
