"""12-08 report ('fury seemed to stick as default combat spell'): Attack spells held just 'a' — not a spell. With no
usual spell at all, every monster was logged as 'magical — your usual spells can't hurt it' and divine fury went out at
everything. Attack spells that name no spell you know = melee (said once in the log); a real spell that can't hurt a
magical monster still gets the fallback."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.spells import class_spells, is_attack_spell

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"
s = Session(st); s._no_log_file = True
s.spellbook.memory_path = None
s.spellbook._save_memory = lambda: None
b, g, w = s.bot, s.state, s.world
logs = []
s.log = lambda m, *a, **k: logs.append(m)
cls = next(k for k, v in w.classes.items() if v["Name"] == "Priest")
sps = [sp for sp in class_spells(w, cls, 45) if is_attack_spell(sp)]
st.char_class = g.char_class = "Priest"; st.char_level = g.level = 45
st.known_spells = g.known_spells = [sp["Short"] for sp in sps]
st.known_spell_rows = [[sp["Short"], sp["Name"], int(sp.get("ReqLevel") or 0), int(sp.get("ManaCost") or 0)] for sp in sps]
g.ma = g.max_ma = 400; g.hp = g.max_hp = 600
st.auto_combat = st.auto_nuke = True
st.auto_spells = False
rec = next(r for r in w.monsters.values() if r["name"] == "deranged priest")

st.attack_spells = ["a"]
check("'a' isn't a spell", s.spellbook.find("a") is None or s.spellbook.find("a").get("Short") != "a")
got = b._can_hit_fallback([("deranged priest", rec)], rec, 400)
check(f"junk Attack spells: no fallback spell, melee ({got and got[0].get('Name')})", got is None)
check(f"…and the log says why ({logs[-1:]})", any("none of them is a spell you know" in m for m in logs))
n = len(logs)
b._can_hit_fallback([("deranged priest", rec)], rec, 400)
check("…once, not every round", len(logs) == n)

# a real spell that can't hurt it: the fallback still looks for one that can
real = sps[0]["Short"]
st.attack_spells = [real]
s.spellbook.useless = lambda r, sp: sp.get("Short") == real
got = b._can_hit_fallback([("deranged priest", rec)], rec, 400)
check(f"a real spell that can't hurt it: still falls back ({got and got[0].get('Name')})", got is not None)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
