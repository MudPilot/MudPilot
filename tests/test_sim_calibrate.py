"""Simulate checked against the traces (sim_calibrate, 2026-12-01). Miserable PVE (Mage 64) on the Tidepool loop, 2,700
room fights 11-30/12-01: 1.45 rounds, ~10 HP and ~100 mana a 4-crab room; the crabs hit 15% of swings and she dodged
27%. Simulate said 1.0 rounds / 30 HP / 75 mana: it had your dodge at 0, used the spell's average roll (chai's 609
average kills a 540-HP crab every time; the game rolls 400-868), and let a monster swing a whole round in the round
it died. Buddy (Paladin 45, smash only, 'Choose spells automatically' off) was simulated casting godstrike."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, monattack
from mudpilot.session import Session
from mudpilot import simulate as S
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

# ---- Miserable PVE as her 'st' / 'abil' showed on 12-01
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_class = "Mage"; st.board = "Paradigm"
st.known_spells = ["mmis", "blur", "mshi", "dfir", "esto", "bliz", "magm", "chai", "mans", "come"]
st.attack_spells, st.multi_spell, st.multi_min_mobs, st.use_area_min, st.auto_spells = ["come"], "chai", 3, True, True
st.rest_below_hp = 70
s = Session(st, world_path=DB); s._no_log_file = True
g = s.state
g.level, g.max_hp, g.max_ma, g.ma, g.char_class = 64, 1022, 613, 613, "Mage"
g.ac, g.dr, g.magic_res, g.spellcasting, g.strength, g.agility = 83, 17, 100, 280, 110, 90
g.intellect, g.willpower, g.charm = 150, 55, 50
now = time.time()
for src, v in (("worn", 30), ("spells", 40), ("granted", 1)):          # gear, blur + manashield, granted
    g.abil_rows[(src, 34)] = (v, now)
for src, v in (("worn", 135), ("spells", 118), ("granted", 5)):
    g.abil_rows[(src, 145)] = (v, now)

check(f"dodge = level/5 + (AGI-50)/3 + (CHA-50)/5 + abil Dodge ({S.your_dodge(s)} = 12 + 13 + 0 + 71)",
      S.your_dodge(s) == 96)
r = S.run(s, (13, 503))                       # Rugged Shoreline, Tidepool: (Max 4) ironshell / scorpion crabs
check(f"4 crabs at once ({r['mobs']})", r["mobs"] == 4)
check(f"rounds a room ~ the traces' 1.45 ({r['fight_rounds']:.2f}; the average roll said 1.00)",
      1.3 <= r["fight_rounds"] <= 1.65)
check(f"HP lost a room ~ the traces' 9.9 ({r['hp_lost']:.1f}; was 29.8)", 7 <= r["hp_lost"] <= 13)
check(f"mana a room ~ the traces' 100 ({r['mana']:.0f}; was 75)", 88 <= r["mana"] <= 120)
check(f"a missed cast isn't a lost fight: wins every spawn ({r['win_pct']:.0f}%)", r["win_pct"] == 100)
crab = next(x for x in r["rows"] if x["name"] == "ironshell crab")
check(f"a lone crab: comet, ~1.16 rounds like the traces ({crab['with']}, {crab['rounds']})",
      crab["with"] == "come" and 1.05 <= crab["rounds"] <= 1.35)
user = {"ac": 83, "dr": 17, "dodge": 96, "mr": 100}
sim = monattack.simulate(s.world, crab["num"], user, rounds=400, seed=1)
check(f"crab's hits on you use your dodge ({crab['taken']} vs {sim['avg']:.1f}; dodge 0 said 7.5)",
      abs(crab["taken"] - sim["avg"]) < 0.06 and crab["taken"] < 4)
mreg = 613 * 0.004 + 258 / 50
check(f"mana comes back while you fight and walk: rest {r['rest_secs']:.1f} s < {r['mana'] / mreg:.1f} s",
      0 < r["rest_secs"] < r["mana"] / mreg)
check(f"the loop number leaves the step out (walking isn't counted): {r['exp_hr_loop']:,.0f} = exp over fight + rest",
      abs(r["exp_hr_loop"] - r["exp_clear"] * 3600 / (r["busy_secs"] - S.STEP_SECS)) < 1)
r0 = S.run(s, (13, 503), {"dodge": 0})
check(f"window's Dodge box counts ({r0['hp_lost']:.1f} HP at dodge 0 > {r['hp_lost']:.1f})", r0["hp_lost"] > r["hp_lost"])

# ---- Buddy: Paladin 45, 'smash', no attack spells and 'Choose spells automatically' off
st2 = config.Settings(); st2.save = lambda: None; st2.my_name = "Buddy"; st2.char_class = "Paladin"
st2.board = "Paradigm"; st2.known_spells = ["mihe", "prev", "hold", "gstk", "zeal"]; st2.attack_spells = []
st2.auto_spells = False; st2.attack_cmd = "smash {target}"
s2 = Session(st2, world_path=DB); s2._no_log_file = True
b = s2.state
b.level, b.max_hp, b.max_ma, b.ma, b.char_class = 45, 821, 106, 106, "Paladin"
b.ac, b.dr, b.magic_res, b.spellcasting, b.strength, b.agility, b.charm = 90, 23, 89, 134, 155, 80, 40
b.carrying = "titanic stone maul (Weapon Hand)"
for src, v in (("worn", 5), ("spells", 10)):
    b.abil_rows[(src, 24)] = (v, now)                                  # protection from evil
r2 = S.run(s2, (2, 11312))
troll = next((x for x in r2["rows"] if x["name"] == "hill troll"), None)
check(f"Buddy smashes, no godstrike ({troll and troll['with']}, {r2['mana']:.0f} mana)",
      troll and troll["with"] == "melee" and r2["mana"] == 0)
check(f"a hill troll takes ~2.4 smashes like the traces ({troll and troll['rounds']}; was 8 rounds of godstrike)",
      troll and 2.0 <= troll["rounds"] <= 3.0)
check(f"protection from evil read from 'abil' ({r2['inputs']['prot_evil']})", r2["inputs"]["prot_evil"] == 15)
r3 = S.run(s2, (2, 11312), {"prot_evil": 0})
t3 = next(x for x in r3["rows"] if x["name"] == "hill troll")
check(f"and it keeps an evil troll's hits down ({troll['taken']} < {t3['taken']} without)", troll["taken"] < t3["taken"])
st2.auto_spells = True
r4 = S.run(s2, (2, 11312))
check("with 'Choose spells automatically' on but no spell set: still melee (Dan, 12-11)",
      next(x for x in r4["rows"] if x["name"] == "hill troll")["with"] == "melee")
st2.attack_spells = ["gstk"]
r5 = S.run(s2, (2, 11312))
check("…with a spell set, the spells it knows count again",
      next(x for x in r5["rows"] if x["name"] == "hill troll")["with"] != "melee")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
