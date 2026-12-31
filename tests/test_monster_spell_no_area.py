"""Report 12-29 (level-8 druid): Game Data → Monsters: warlock bandit → vine, 'even below Min mana for combat spells'.
In a room of three bandits it swung instead. The 'crowded room gets the area spell' rule dropped the vine pick,
but the druid has no area spell, so the automatic pick (85% mana reserve) went to melee. With no area spell to
cast, the per-monster pick stands."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Jade"
s = Session(st, world_path=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mudpilot", "bundled", "Paradigm.db"))
sent = []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): self.connected = False
s.telnet = T()
s.bot.send = lambda c: sent.append(c)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b, g, w = s.bot, s.state, s.world
st.auto_combat = st.auto_nuke = st.auto_spells = True
st.attack_spells, st.multi_spell = ["vine"], ""
st.use_area_min, st.multi_min_mobs, st.aoe_safety = True, 3, False
st.spell_mana_reserve, st.spell_mana_reserve_pct = 0, 85
st.char_class, st.char_level = "Druid", 8
g.level, g.max_hp, g.hp, g.max_ma, g.ma = 8, 87, 76, 64, 54
st.monster_spells = {"warlock bandit": {"spell": "vine", "variants": False, "all_mana": True}}
b.x.may_cast_attack = lambda: True
vine = s.spellbook.find("vine")
check(f"vine is in the spell book ({(vine or {}).get('Name')})", bool(vine))
s.spell_candidates = lambda *a, **k: [sp for sp in (vine,) if sp]
wb = next((m for m in w.monsters.values() if (m.get("name") or "").lower() == "warlock bandit"), None) or \
    {"name": "warlock bandit", "num": 1}
other = {"name": "fierce bandit", "num": 2}
room = [("nasty warlock bandit", dict(wb)), ("short bandit", dict(other)), ("fierce bandit", dict(other))]

sent.clear(); b._cool.pop("cast", None); g.in_combat = False
b.fight(room)
check(f"3 here, no area spell known: vine at the warlock bandit ({sent})", any(c.startswith("vine") for c in sent))

# an area spell known: the crowded room still gets it (test_area_override's rule unchanged)
quak = s.spellbook.find("quak")
if quak:
    g.level, st.char_level, g.max_ma, g.ma = 60, 60, 600, 600
    s.spell_candidates = lambda *a, **k: [vine, quak]
    b.note_line("*Combat Off*")
    sent.clear(); b._cool.pop("cast", None); g.in_combat = True; b._area_armed = 0
    b.fight(room)
    check(f"…an area spell known: the area spell ({sent})", any(c.startswith("quak") for c in sent))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
