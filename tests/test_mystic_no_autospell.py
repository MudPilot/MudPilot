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
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
