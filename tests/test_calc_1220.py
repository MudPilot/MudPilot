"""Calculator bugs from the 12-20 simulate hunt (bug_hunt/patches/1220_simulate.md).

1. monattack: protection from evil was added to your AC against every monster — populate() worked out mob_is_evil
   and nothing used it (a paladin's Prev made guards and neutral animals miss him too).
2. Best case: accuracy / crits were the gear's own numbers off a base of 0 with the worn kit taken off — one point of
   Accuracy dropped Buddy's maul from 172 to 7 a round (weapon_round then used the target's AC against accuracy 3),
   and taking off a Crits item gave negative crits = more damage. The weapon's own abilities (a staff's Spellcasting)
   were taken off the base and never put back. And a smash was valued as normal swings.
3. Exp tables: Paradigm plays GreaterMUD's table while the setting says stock. Buddy's 'exp' said 1,705,823,599 for
   L51 (GreaterMUD to the exp; stock 1,814,957,900); MiserablePVE (never types 'exp', L68 at 9,953,470,581) showed
   2.6G still to earn from 'st' — really 508M.
4. Combat calculator window: its Dodge box started at 0 (quick() and Simulate use your dodge).
"""
import os, sys, time, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, monattack, expcalc
from mudpilot.session import Session
from mudpilot import bestcase as B
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PDB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
SDB = os.path.join(here, "mudpilot", "bundled", "Stock.db")
ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n)


# ---------------------------------------------------------------- 1. protection from evil only vs evil
st = config.Settings(); st.save = lambda: None; st.my_name = "Buddy"; st.char_class = "Paladin"; st.board = "Paradigm"
st.attack_spells = []; st.auto_spells = False; st.attack_cmd = "smash {target}"
s = Session(st, world_path=PDB); s._no_log_file = True
w = s.world


def avg(num, pe):
    return monattack.simulate(w, num, {"ac": 60, "dr": 10, "mr": 60, "prot_evil": pe}, rounds=3000, seed=1)["avg"]


good = next(m for m in w.monsters.values() if m.get("name") == "guardsman"
            and (m.get("attack_data") or {}).get("align") == 4 and (m.get("attack_data") or {}).get("att"))
evil = next(m for m in w.monsters.values() if m.get("name") == "hill troll")
check(f"guardsman is lawful good, hill troll evil (align {good['attack_data']['align']}, "
      f"{evil['attack_data']['align']})", good["attack_data"]["align"] == 4 and evil["attack_data"]["align"] in (1, 2, 5, 6))
g0, g1 = avg(good["num"], 0), avg(good["num"], 40)
check(f"Prot. from evil doesn't help against a good guardsman ({g1} = {g0})", g0 > 0 and g1 == g0)
e0, e1 = avg(evil["num"], 0), avg(evil["num"], 40)
check(f"but does against an evil hill troll ({e1} < {e0})", e1 < e0)

# ---------------------------------------------------------------- 2. Best case melee / weapon abilities
g = s.state
g.level, g.max_hp, g.max_ma, g.ma, g.char_class = 45, 821, 106, 106, "Paladin"
g.ac, g.dr, g.magic_res, g.spellcasting, g.strength, g.agility, g.charm = 90, 23, 89, 134, 155, 80, 40
g.carrying = "titanic stone maul (Weapon Hand)"
troll = evil
bc = B.BestCase(s, [troll])
now = bc.stats({k: x for k, x in bc.worn.items() if k in B.G.SLOTS}, bc.weapon)
m0 = bc._melee(troll, now)
more = dict(now, acc=now["acc"] + 3)
check(f"3 more Accuracy doesn't wreck the maul ({bc._melee(troll, more)} vs {m0}; was 7 vs 172)",
      m0 > 100 and bc._melee(troll, more) >= m0)
less = dict(now, crit=now["crit"] - 5)
check(f"taking off a Crits item doesn't add damage ({bc._melee(troll, less)} <= {m0})", bc._melee(troll, less) <= m0)
from mudpilot import gearcalc as G
f = G.Fighter(level=45, combat=bc.combat, agility=80, strength=155, encum_pct=33)
check(f"the maul is valued as the smash you use ({m0} = weapon_round smash "
      f"{G.weapon_round(bc.weapon, f, troll, 'smash').round_dmg})",
      m0 == G.weapon_round(bc.weapon, f, troll, "smash").round_dmg)

st3 = config.Settings(); st3.save = lambda: None; st3.my_name = "Cas"; st3.char_class = "Mage"; st3.board = "Paradigm"
s3 = Session(st3, world_path=PDB); s3._no_log_file = True
g3 = s3.state
g3.level, g3.max_hp, g3.max_ma, g3.char_class, g3.spellcasting, g3.ac, g3.dr, g3.magic_res = 30, 300, 200, "Mage", 120, 20, 2, 60
g3.carrying = "rosewood staff (Weapon Hand)"
bc3 = B.BestCase(s3, [troll])
st_now = bc3.stats({k: x for k, x in bc3.worn.items() if k in B.G.SLOTS}, bc3.weapon)
check(f"the staff you hold keeps its Spellcasting ({st_now['spc']} = the game's {g3.spellcasting}; was 115)",
      bc3.weapon and st_now["spc"] == g3.spellcasting)
check(f"with fists instead it's 5 less ({bc3.stats({}, None)['spc']})", bc3.stats({}, None)["spc"] == 115)

# ---------------------------------------------------------------- 3. exp tables
chart = expcalc.chart_for(w, "Paladin", "Half-Ogre")
gm = expcalc.greatermud_for(st, 50, 1887406594, chart)
check(f"Paradigm board -> GreaterMUD's table (setting says {st.exp_formula})", gm is True and st.exp_formula == "stock")
check(f"Buddy's L51: {expcalc.exp_needed(51, chart, gm):,} = the game's 1,705,823,599",
      expcalc.exp_needed(51, chart, gm) == 1705823599)
st4 = config.Settings(); st4.save = lambda: None; st4.board = "Stock"
s4 = Session(st4, world_path=SDB); s4._no_log_file = True
ch4 = expcalc.chart_for(s4.world, "Ranger", "Kang")
check("Stock board keeps the stock table (Kang Ranger L24 17,217,876 as the game said)",
      expcalc.greatermud_for(st4, 23, 18897250, ch4) is False and expcalc.exp_needed(24, ch4, False) == 17217876)
check("a table the game's level doesn't fit loses (stock board, L68 at 9.95G on a 690 chart)",
      expcalc.greatermud_for(st4, 68, 9953470581, 690) is True)

st5 = config.Settings(); st5.save = lambda: None; st5.my_name = "Miserable"; st5.char_class = "Mage"
st5.board = "Paradigm"; st5.char_race = "Gnome"
s5 = Session(st5, world_path=PDB); s5._no_log_file = True
p = s5.state
p.level, p.char_class, p.race, p.st_exp = 68, "Mage", "Gnome", 9953470581
p.exp_line_at = 0
s5._exp_from_st()
check(f"MiserablePVE's 'st' alone: {p.exp_needed:,} to L69 (GreaterMUD 508,296,043; stock said 2,596,357,219)",
      p.exp_needed == 508296043)

# ---------------------------------------------------------------- 4. combat calculator's Dodge box
from mudpilot import combatcalc, simulate
g.agility, g.charm = 90, 50
d = combatcalc.CombatCalc._dodge(types.SimpleNamespace(s=s))
check(f"Combat calculator's Dodge starts at your dodge ({d} = {simulate.your_dodge(s)})",
      d == simulate.your_dodge(s) and d > 0)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
