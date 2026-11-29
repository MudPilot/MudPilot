"""0.8.227.14 (Dan: "He's not using quak... on 3 monsters or more"). Revolution, a level-55 druid, set Area spell to
quak (earthquake, level 28). The level-30 floor for 50+ full casters dropped it without a word and he cast inferno at
one crab of four. Your own Area spell goes out; the floor still holds for the automatic picks."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Revolution"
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
b, g = s.bot, s.state
st.auto_combat = st.auto_nuke = True
st.multi_spell, st.use_area_min, st.multi_min_mobs, st.aoe_safety = "quak", True, 3, False
st.attack_spells = ["infe"]
st.char_class = g.char_class = "Druid"
g.level, g.max_hp, g.hp, g.max_ma, g.ma = 55, 943, 943, 476, 476
st.char_level = 55
b.x.may_cast_attack = lambda: True
w = s.world
crab = next(m for m in w.monsters.values() if m.get("name") == "scorpion crab")
check("earthquake counts as 'too low' for a level-55 druid (the floor itself is unchanged)",
      s.spell_too_low(s.spellbook.find("quak")))
sent.clear(); b._cool.pop("cast", None); g.in_combat = False
b.fight([("scorpion crab", dict(crab)) for _ in range(4)])
check(f"4 crabs: his Area spell quak goes out ({sent})", any(c.startswith("quak") for c in sent))
b.note_line("*Combat Off*")
sent.clear(); b._cool.pop("cast", None); g.in_combat = True; b._area_armed = 0
b.fight([("scorpion crab", dict(crab)) for _ in range(2)])
check(f"2 crabs: no quak ({sent})", not any(c.startswith("quak") for c in sent))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
