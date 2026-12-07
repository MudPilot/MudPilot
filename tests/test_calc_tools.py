"""calc_tools (bug hunt 2026-12-06): Simulate, Best case and the quick 'You vs it' numbers.

1. Simulate rolls every fight since sim_calibrate, but a room of one monster of one kind (a boss) was fought once:
   one roll decided "wins every spawn" / "you'd die" (rotting beholder: 0% vs 82%).
2. Best case: a spell's mana a round counts every cast (magma: 6 casts a round), HP and mana come back in the same
   rest (the longer, not the sum), a kit that can't take a monster the worn kit can is no good (it was left out of
   the average, so a weaker kit could score higher), and only the Spells tab's spells with auto spells off.
3. quick (room panel / Best spots monster list): your dodge counts, and the Spells tab's list with auto spells off.
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
from mudpilot import config
from mudpilot.session import Session
from mudpilot import simulate as S
from mudpilot.bestcase import BestCase
from mudpilot.combatcalc import quick
from mudpilot.spells import calc

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_level = 55
st.char_class, st.char_race = "Mage", "Gnome"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n)


g = s.state
g.level, g.max_hp, g.max_ma, g.ma, g.char_class, g.race = 55, 830, 519, 519, "Mage", "Gnome"
g.ac, g.dr, g.magic_res, g.spellcasting, g.strength, g.agility = 74, 8, 95, 276, 80, 50
g.known_spells = ["mmis", "magm", "simp", "dfir", "dtch"]
g.carrying = "vortex staff (Weapon Hand)"
w = s.world

# ---- 1. Simulate: one monster of one kind is still sampled many times
from mudpilot.danger import lair_spawn
room = None
for rid in w.rooms:
    n, mons = lair_spawn(w, rid)
    if n == 1 and len({m["num"] for m in mons}) == 1 and mons[0].get("hp") and not mons[0].get("regen_h"):
        room = rid
        break
check(f"found a one-monster lair ({room})", room)
calls = []
_orig = S._fight


def _counting(*a, **k):
    calls.append(1)
    return _orig(*a, **k)


S._fight = _counting
S.ROW_SAMPLES = 1
res = S.run(s, room)
S._fight = _orig
check(f"one-monster room: {len(calls) - 1} rolled room fights (want {S.SAMPLES})", len(calls) - 1 >= S.SAMPLES)

# ---- 2. Best case
geist = w.monster_names.get("drooling geist") or next(m for m in w.monsters.values() if m.get("hp"))
bc = BestCase(s, [geist])
magm = s.spellbook.find("magm")
c = calc(magm, 55, geist, 276, st.spell_dmg_bonus)
st2 = bc.stats({}, None)
st.attack_spells = ["magm"]
st.auto_spells = False
bc._sim.clear()
eff, mana = bc._spell(geist, st2["spc"])
check(f"Best case magma mana a round = every cast ({mana} vs {c.mana}, {c.casts} casts)", c.casts > 1 and mana == c.mana)
st.auto_spells = True
st.attack_spells = []

# a stubbed model: two monsters, numbers we choose
A = {"num": 900001, "hp": 100, "exp": 1000, "name": "a"}
B = {"num": 900002, "hp": 1000, "exp": 1000, "name": "b"}
fb = BestCase(s, [A, B])
fb._spell = lambda mon, spc: (0, 0)
fb._melee = lambda mon, st_: 100
hits = {A["num"]: 10.0, B["num"]: 10.0}
fb._hits = lambda mon, st_: hits[mon["num"]]
kit = {"hmax": 1000, "hreg": 0, "mmax": 0, "mreg": 0, "spc": 0}
hreg = max(0.2, 1000 * 0.004)
want = 2000 * 3600 / ((1 + 10) * 5 + 2 * 8 + (10 + 100) / hreg)
got = fb.exp_hr(kit)
check(f"Best case exp/hr with a stubbed fight ({got:,.0f} = {want:,.0f})", abs(got - want) < 1)
# mana and HP rest together: the longer one
fb._spell = lambda mon, spc: (100, 50)
fb._melee = lambda mon, st_: 0
kit_m = {"hmax": 1000, "hreg": 0, "mmax": 500, "mreg": 0, "spc": 0}
mreg = max(0.05, 500 * 0.004)
rest = max(110 / hreg, (50 * 1 + 50 * 10) / mreg)
want = 2000 * 3600 / ((1 + 10) * 5 + 2 * 8 + rest)
got = fb.exp_hr(kit_m)
check(f"HP and mana rest overlap ({got:,.0f} = {want:,.0f})", abs(got - want) < 1)
# a kit that can't take B (it would die) must not beat the one that can
fb._spell = lambda mon, spc: (0, 0)
fb._melee = lambda mon, st_: 100
fb._takes = fb.takes(kit)
check("the worn kit takes both", fb._takes == {A["num"], B["num"]})
hits[B["num"]] = 200.0                     # this kit: B hits for 2000 over the fight → you'd die
weak = fb.exp_hr(kit)
hits[B["num"]] = 10.0
strong = fb.exp_hr(kit)
check(f"a kit that dies to B scores below one that doesn't ({weak:,.0f} < {strong:,.0f})", weak < strong)

# ---- 3. quick: dodge counts, Spells tab list with auto spells off
mon = w.monster_names.get("drooling geist")
g.abil_rows.clear()
q0 = quick(s, mon)
g.abil_rows[("spells", 34)] = (120, time.time())
q1 = quick(s, mon)
check(f"quick: dodge lowers its damage to you ({q0['hit']} -> {q1['hit']})", q0["hit"] and q1["hit"] < q0["hit"])
st.auto_spells, st.attack_spells = False, []
q2 = quick(s, mon)
check(f"quick: auto spells off + no attack spells = melee ({q2['how']})", q2["how"] == "melee")
st.auto_spells = True

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
