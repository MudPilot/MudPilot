"""Dan, 12-14: "for easy setup for any boss with a regen timer to just always use the hardest hitting spell" (a priest
with no attack spells set swung at chimera / wraithlord / crimson mist; godstrike hurts all three) and "attack small
gibbering horrors above regular ones so we dont end up with 6 monsters in the room" — by default."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Dimebag"; st.char_class = "Priest"
st.attack_spells = []; st.auto_spells = False; st.attack_cmd = "aa {target}"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
g.level, g.ma, g.max_ma = 20, 131, 131
known = ["harm", "agon", "hfor", "disr", "gstk", "turn", "mihe"]
s.known_spell_dicts = lambda: [sp for sp in (s.spellbook.find(k) for k in known) if sp]
casts = []
b._cast_pick = lambda sp, eff, ratio, note, mob, rec, tgt, n: casts.append((sp.get("Short"), note))
b.cast_on = lambda: True
for num, want in ((313, "gstk"), (317, "gstk"), (309, "disr")):   # chimera, wraithlord, crimson mist (undead:
    rec = w.monsters[num]; casts.clear()                              #  disrupt rates harder there)
    did = b._boss_big_spell((rec["name"], rec), rec, rec["name"].split()[-1], 1, False)
    check(f"{rec['name']} (respawns in {rec['regen_h']:g} h): its hardest-hitting spell, no setup ({casts})",
          did and casts and casts[0][0].lower() == want)
orc = next(m for m in w.monsters.values() if not m.get("regen_h") and m.get("hp"))
check(f"an ordinary monster ({orc['name']}): not this (melee as set)",
      not b._boss_big_spell((orc["name"], orc), orc, "x", 1, False))
st.boss_big_spell = False
rec = w.monsters[313]
check("the setting off: as before", not b._boss_big_spell((rec["name"], rec), rec, "chimera", 1, False))
st.boss_big_spell = True
g.ma = st.spell_mana_reserve_pct = 0
g.ma = 5
casts.clear()
b._boss_big_spell((rec["name"], rec), rec, "chimera", 1, False)
check(f"out of mana for it: a cheaper one that hurts it, or melee ({casts})", not casts or casts[0][0].lower() != "gstk")
g.ma = 131
# (0.8.254, player report: a ranger with no attack spells cast acid jet at a timed boss instead of its ~200-a-round melee)
class _CL: my_rounds, my_round_avg = 20, 2000.0
s.combatlog, cl0 = _CL(), getattr(s, "combatlog", None)
casts.clear()
check(f"melee out-hits every spell it knows: melee ({casts})", not b._boss_big_spell((rec["name"], rec), rec, "chimera", 1, False))
_CL.my_round_avg = 20.0
check("…the spell out-hits melee: the spell", b._boss_big_spell((rec["name"], rec), rec, "chimera", 1, False))
_CL.my_rounds = 0
st.char_class = g.char_class = "Ranger"
casts.clear()
check(f"a hybrid with no melee rounds seen yet: melee, not a guess ({casts})",
      not b._boss_big_spell((rec["name"], rec), rec, "chimera", 1, False))
st.char_class = g.char_class = "Priest"
s.combatlog = cl0
st.monster_spells = {"chimera": {"spell": "disr", "variants": False}}
check("your own pick for it wins (Game Data → Monsters)", b.monster_spell(rec) == "disr")
st.monster_spells = {}
# 12-20 (Dan: "save a good portion for healing while scripting… for bosses that doesn't apply"): the 80% reserve and
# Max casts don't hold back a timer boss; they still do on an ordinary monster
st.spell_mana_reserve_pct = 80; g.ma = 60; casts.clear()
check(f"under the 80% line: the boss still gets its spell ({casts})",
      b._boss_big_spell((rec["name"], rec), rec, "chimera", 1, False) and casts and casts[0][0].lower() == "gstk")
check("a timer boss spends it all; an ordinary monster doesn't",
      b.boss_spends(rec) and b.monster_spell_all_mana(rec) and not b.boss_spends(orc) and not b.monster_spell_all_mana(orc))
st.boss_big_spell = False
check("the setting off: the reserve holds for the boss too", not b.boss_spends(rec))
st.boss_big_spell = True; st.spell_mana_reserve_pct = 0; g.ma = 131
# --- small gibbering horrors first
sm, rg = w.monsters[305], w.monsters[306]
mobs = [("gibbering horror", rg), ("small gibbering horror", sm), ("gibbering horror", rg)]
out = b.x.leader_target(list(mobs))
check(f"small gibbering horror attacked first ({[m[0] for m in out]})", out[0][0] == "small gibbering horror")
st.monster_order = {"small gibbering horror": "normal"}
out = b.x.leader_target(list(mobs))
# (12-20: gibbering horrors split when killed, so the smallest of them goes first even without the shipped rule)
check(f"…'normal' takes the rule away, but the smallest of a splitting family still goes first ({[m[0] for m in out]})",
      out[0][0] == "small gibbering horror")
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
