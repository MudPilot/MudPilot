"""MegaMUD character .ini import with the key names real MegaMUD files use (bug hunt 2026-12-20, megamud_import —
five real character files: grim, grim 2, Charlie, Elon, ParaMegamud's sample.ini).
- [Combat] AttackCmd ('a', 'smash') is the melee command, not the first attack spell (the bot would cast 'a').
- [Combat] AttackSpl / MultAttack / PreAttack / MultMstrCnt / MaxMstrs, [Spells] BlessCmd1-10, [Health] HpLogoff%
  are imported.
- [Toolbar] AutoCombat / AutoGet (whether the button shows) don't overwrite [MegaMud] AutoCombat / AutoGet."""
import os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.megamud_profile import read_ini, plan_import, apply_import
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

INI = """[MegaMud]
AutoCombat=0
AutoGet=0
AutoSneak=1
[Toolbar]
AutoCombat=1
AutoGet=1
AutoHide=1
[Health]
HpFull%=90
HpRest%=70
HpLogoff%=10
ManaFull%=80
ManaRest%=60
[Spells]
HealCmd=grhe
BlessCmd1=bast
BlessCmd2=aura
BlessCmd3=
[Combat]
AttackCmd=smash
AttackSpl=srip
MultAttack=fbal
PreAttack=slow
MultMstrCnt=3
MaxMstrs=4
ManaAttack%=20
[Party]
PartyBless1=
"""
d = tempfile.mkdtemp()
p = os.path.join(d, "Tester.ini")
with open(p, "w", encoding="latin-1") as f:
    f.write(INI.replace("\n", "\r\n"))
maps, extra = plan_import(read_ini(p))
got = {}
for m in maps:
    got.setdefault((m[0], m[1]), (m[3], m[4]))
check("Combat/AttackCmd → attack_cmd 'smash {target}'", got.get(("Combat", "AttackCmd")) == ("attack_cmd", "smash {target}"))
check("AttackCmd not an attack spell", not any(m[3] == "attack_spells" and m[4] == "smash" for m in maps))
check("Combat/AttackSpl → attack spell srip", got.get(("Combat", "AttackSpl")) == ("attack_spells", "srip"))
check("Combat/MultAttack → multi_spell", got.get(("Combat", "MultAttack")) == ("multi_spell", "fbal"))
check("Combat/PreAttack → pre_attack_spell", got.get(("Combat", "PreAttack")) == ("pre_attack_spell", "slow"))
check("Combat/MultMstrCnt → multi_min_mobs 3", got.get(("Combat", "MultMstrCnt")) == ("multi_min_mobs", 3))
check("Combat/MaxMstrs → max_mobs 4", got.get(("Combat", "MaxMstrs")) == ("max_mobs", 4))
check("Health/HpLogoff% → hangup_hp_pct 10", got.get(("Health", "HpLogoff%")) == ("hangup_hp_pct", 10))
check("Spells/BlessCmd1 + 2 → buffs", got.get(("Spells", "BlessCmd1"), ("",))[0] == "buffs"
      and got.get(("Spells", "BlessCmd2"), ("",))[0] == "buffs")
check("empty BlessCmd3 not a buff", ("Spells", "BlessCmd3") not in got)
check("Toolbar/AutoCombat not a setting", ("Toolbar", "AutoCombat") not in got and "Toolbar/AutoCombat" in extra)
check("Toolbar/AutoGet not a setting", ("Toolbar", "AutoGet") not in got)

s = config.Settings(); s.save = lambda: None
s.auto_combat, s.auto_loot = True, True
apply_import(s, maps, extra)
check(f"applied: auto_combat / auto_loot from [MegaMud] = off ({s.auto_combat}, {s.auto_loot})",
      s.auto_combat is False and s.auto_loot is False)
check(f"applied: attack_cmd {s.attack_cmd!r}", s.attack_cmd == "smash {target}")
check(f"applied: attack_spells {s.attack_spells}", s.attack_spells and s.attack_spells[0] == "srip"
      and "smash" not in s.attack_spells)
check(f"applied: buffs {[b['cast'] for b in s.buffs]}", [b["cast"] for b in s.buffs][-2:] == ["bast", "aura"])
check(f"applied: hang up at 10% ({s.hangup_low_hp}, {s.hangup_hp_pct})", s.hangup_low_hp and s.hangup_hp_pct == 10)
check(f"applied: area spell {s.multi_spell!r} at {s.multi_min_mobs}, opener {s.pre_attack_spell!r}, max {s.max_mobs}",
      (s.multi_spell, s.multi_min_mobs, s.pre_attack_spell, s.max_mobs) == ("fbal", 3, "slow", 4))
# a command already holding {target} stays as written
m2, _ = plan_import([("Combat", "AttackCmd", "bs {target}")])
check("AttackCmd with {target} kept", m2 and m2[0][4] == "bs {target}")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
