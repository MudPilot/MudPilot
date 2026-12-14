"""(12-11) A Mystic with no combat spells set punched nothing and cast 'drgn' (auto-picked from the spells it knows).
Dan: never pick a spell by itself when no spell is set — any class; with one set, the others it knows only replace it
when a monster resists it too much."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
def sess(cls, lvl=50):
    st = config.Settings(); st.save = lambda: None; st.char_class = cls; st.char_level = lvl
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
    s.state.char_class, s.state.level = cls, lvl
    return s
for c in ("Mystic", "Ranger", "Paladin", "Warrior", "Mage", "Priest", "Druid"):
    check(f"{c} with no spell set: no spells at all", sess(c).spell_candidates() == [])
mg = sess("Mage"); mg.settings.attack_spells = ["magm"]
cands = mg.spell_candidates()
check(f"Mage with magm set: magm plus the others it may switch to ({len(cands)})",
      len(cands) > 1 and any((x.get("Short") or "").lower() == "magm" for x in cands))
# (12-13) …but Game Data → Monsters' "Hit it with" still lists them: a priest who melees everything picks a spell
# just for nanati sorceresses — and it's cast at them, though no attack spell is set
pr = sess("Priest", 30)
allk = pr.spell_candidates(all_known=True)
check(f"Priest, nothing set: the per-monster list still has its spells ({len(allk)})", len(allk) > 0)
sp = max(allk, key=lambda x: int(x.get("ManaCost") or 0))
short = sp.get("Short") or sp["Name"]
rec = next(m for m in pr.world.monsters.values() if m["name"] == "nanati sorceress")
pr.settings.monster_spells = {"nanati sorceress": {"spell": short, "variants": False}}
pr.settings.auto_combat = True
b = pr.bot
check(f"its pick for the sorceress: {short}", b.monster_spell(rec) == short)
sent = []
b.send = lambda c, *a, **k: sent.append(c)
pr.send = lambda c, *a, **k: sent.append(c)
pr.state.hp = pr.state.max_hp = 200; pr.state.ma = pr.state.max_ma = 200
pr.spellbook.find = (lambda f: (lambda x: sp if (x or "").lower() == short.lower() else f(x)))(pr.spellbook.find)
b.fight([("nanati sorceress", rec)])
check(f"…and it's cast at her ({sent})", any(x.lower().startswith(short.lower() + " ") for x in sent))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
