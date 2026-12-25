"""12-25 report (mage 20): the drain is repeated by the game every round — no second 'dtch' a few seconds after the
first, and once it's done the attack spell goes out straight away (not after one more dtch at full HP)."""
import os, sys, time
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
ok = True
def check(n, c):
    global ok
    print(("PASS " if c else "FAIL ") + n)
    ok = ok and bool(c)
from types import SimpleNamespace
from mudpilot.automation import Automation as Bot
b = Bot.__new__(Bot)
b._cool = {}
sent = []
sp = {"Number": 900, "Short": "dtch", "Name": "deathtouch", "ManaCost": 25}
st = SimpleNamespace(in_combat=True, hp=120, max_hp=206, ma=90, max_ma=125, level=20, view=None, known_spells=["dtch"],
                     char_class="Mage")
cfg = SimpleNamespace(drain_heal=True, drain_spell="dtch", rest_until_hp=100, rest_below_ma=0, spell_round_secs=4.0,
                      cast_cmd="{short} {target}", char_level=20, spell_dmg_bonus=0)
sb = SimpleNamespace(find=lambda x: sp, refused=set(), useless=lambda r, s_: False, note_cast=lambda r, s_: None)
b.s = SimpleNamespace(spellbook=sb, world=SimpleNamespace(classes={}), settings=cfg, state=st)
b.__dict__.update(_last_spell=None, _cast_target=None, status="", _melee_on=True)
b.x = SimpleNamespace(counted_cast=lambda: None)
b.send = lambda t: sent.append(t)
b.log = lambda t: None
b.why = lambda *a, **k: None
b.spellcasting = lambda: 100
rec = {"name": "depraved murderer", "attack_data": {"mme_avg": 6}}
mob = ("depraved murderer", rec)
import mudpilot.spells as S
S.calc = lambda *a, **k: SimpleNamespace(round_dmg=35)
check("first drain goes out", b._drain_heal(mob, rec, "depraved murderer", False) and sent == ["dtch depraved murderer"])
b._cool.clear()
b._last_hit_at = time.time()
check("a round later: not re-sent", b._drain_heal(mob, rec, "depraved murderer", False) and len(sent) == 1)
st.hp = 200
b._cool["cast"] = time.time()
check("at the goal: the drain stops", not b._drain_heal(mob, rec, "depraved murderer", False))
check("…and the cast cooldown is free for the attack spell now", "cast" not in b._cool)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
