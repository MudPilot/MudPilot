"""Dan, 2026-12-18: the hydra pit — the hydra (a boss with a 4 h respawn) and six heads. The boss rule sent necromantic
bolt at the hydra, every head "moves to protect hydra", three heads ripped Miserable for 611 and he hung up. "he
shoulda nuked." A crowded room gets the area spell; a lone boss still gets the hardest-hitting spell."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_class = "Mage"
s = Session(st, world_path=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mudpilot", "bundled", "Paradigm.db"))
s._no_log_file = True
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
st.multi_spell, st.use_area_min, st.multi_min_mobs, st.aoe_safety = "hsto", True, 3, False
st.boss_big_spell = True
b.x.may_cast_attack = lambda: True
g.level, g.max_hp, g.hp, g.max_ma, g.ma = 58, 806, 806, 439, 439
known = ["nebo", "hsto", "mabl"]
s.known_spell_dicts = lambda: [sp for sp in (s.spellbook.find(k) for k in known) if sp]
hydra, head = w.identify_monster("hydra"), w.identify_monster("hydra head")
check(f"the hydra is a boss with a respawn timer ({hydra.get('regen_h')})", float(hydra.get("regen_h") or 0) > 0)
room = [("hydra", hydra)] + [(n, head) for n in ("hydra head", "angry hydra head", "thin hydra head",
                                                  "small hydra head", "hydra head", "large hydra head")]
sent.clear(); b._cool.pop("cast", None); g.in_combat = False
b.fight(list(room))
check(f"hydra + six heads: the area spell ({sent})", any(c.startswith("hsto") for c in sent)
      and not any(c.startswith("nebo") for c in sent))
b.note_line("*Combat Off*")
sent.clear(); b._cool.pop("cast", None); g.in_combat = False
b.fight([("hydra", hydra)])
check(f"the hydra alone: the boss rule's hardest-hitting single spell ({sent})",
      any(c.split()[0] in ("nebo", "mabl") for c in sent if c) and not any(c.startswith("hsto") for c in sent))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
