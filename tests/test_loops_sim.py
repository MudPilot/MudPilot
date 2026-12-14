"""loops_sim hunt (2026-12-01): a level-50+ caster short of mana for its real spell backs off to rest.

_mana_backoff (0.8.223) counted every attack spell the character knows, including level-1 ones it never casts (a
level-50+ caster skips spells below level 30) — so "the cheapest spell that hurts it is 1" and with 1..11 mana it
stood in the fight neither casting nor backing off (Pirate Galleon loop in the sim: 266 s at the Dread Captain with
MA 4; data-PVE 11-24 logged the same 'cheapest is 1'). Now only spells it would really cast count."""
import os, sys, tempfile, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_loops_sim"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.char_level = 55
s = Session(st, world_path=DB); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
s.on_alert = lambda m: None; s.on_no_route = lambda m: None
b, w, g = s.bot, s.world, s.state
st.char_class = "Mage"; g.char_class = "Mage"; g.level = 55
g.max_hp = 700; g.hp = 690; g.max_ma = 400
spells = [s.spellbook.find(x) for x in ("mmis", "lite", "come")]     # 1 mana level 1; 12 level 37; 16 level 50
s.known_spell_dicts = lambda: spells
s.full_caster = lambda: True
st.auto_rest = True; st.auto_nuke = True; st.auto_combat = True; st.spell_mana_reserve = 0
low = min(spells, key=lambda sp: int(sp.get("ManaCost") or 0))
check(f"a too-low spell is known ({low.get('Short')} {low.get('ManaCost')} mana, level {low.get('ReqLevel')})",
      s.spell_too_low(low))
real = [sp for sp in spells if not s.spell_too_low(sp)]
cheap = min(int(sp.get("ManaCost") or 0) for sp in real)
mob = w.monster_names.get("orc")
rec = w.monsters.get(mob) if isinstance(mob, int) and hasattr(w, "monsters") else mob
fled = []
b.flee = lambda count=True: fled.append(count)
# (Dan 12-14: a setting, off by default; never backs off into a lair room) — 9/1: N is a lair, S isn't
g.candidates = [(9, 1)]
g.history = [(9, 1)]
g.view = RoomView("Somewhere", {"S"}, [("orc", rec)])
g.ma = 1
check("setting off (the default): no back-off", not st.mana_backoff and not b._mana_backoff(("orc", rec), rec)
      and not fled)
st.mana_backoff = True
g.view = RoomView("Somewhere", {"N"}, [("orc", rec)])
if isinstance(getattr(b, "_cool", None), dict):
    b._cool.clear()
check("the way out leads into a lair room: stays", not b._mana_backoff(("orc", rec), rec) and not fled)
g.view = RoomView("Somewhere", {"S"}, [("orc", rec)])
if isinstance(getattr(b, "_cool", None), dict):
    b._cool.clear()

g.ma = cheap - 1                                      # more than the 1-2 mana spell, less than any it casts
b._cool.pop("mana_backoff", None) if isinstance(getattr(b, "_cool", None), dict) else None
r = b._mana_backoff(("orc", rec), rec)
check(f"MA {g.ma}, cheapest real spell {cheap}: backs off to rest ({r}, {fled}; {logs[-1:]})", r and fled)
check("…and says the real spell's cost", any(f"is {cheap}" in m for m in logs))

fled.clear(); logs.clear()
g.ma = cheap + 5
if isinstance(getattr(b, "_cool", None), dict):
    b._cool.clear()
check("enough for a real spell: casts, no back-off", not b._mana_backoff(("orc", rec), rec) and not fled)

# Attack spells set by hand: only those count (come only — not the cheaper lite it'd never cast)
st.auto_spells = False; st.attack_spells = ["come"]
lb = s.spellbook.find("come")
fb = [sp for sp in real if sp is not lb]
check("lite is cheaper than come", fb and int(fb[0].get("ManaCost") or 0) < int(lb.get("ManaCost") or 0))
if True:
    g.ma = int(lb.get("ManaCost") or 0) - 1
    if isinstance(getattr(b, "_cool", None), dict):
        b._cool.clear()
    fled.clear()
    check(f"Attack spells [come], MA {g.ma}: backs off ({fled})", b._mana_backoff(("orc", rec), rec) and fled)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
