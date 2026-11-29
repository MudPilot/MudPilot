"""0.8.227.16 (Dan: "atem is the higher level nuke spell [but] has no affect on the crabs since they're resistant to
water"). Revolution's Area spell was the only area spell allowed, so a room it can't hurt got single-target casts;
he set quake by hand. Now a set Area spell that can't hurt the room gives way to the best other area spell he knows,
and goes back to being used wherever it works."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
here = os.path.dirname(os.path.abspath(__file__))
st = config.Settings(); st.save = lambda: None; st.my_name = "Revolution"
s = Session(st, world_path=os.path.join(os.path.dirname(here), "mudpilot", "bundled", "Paradigm.db"))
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
st.multi_spell, st.use_area_min, st.multi_min_mobs, st.aoe_safety = "atem", True, 3, False
st.attack_spells = ["infe"]
st.known_spell_rows = json.load(open(os.path.join(here, "_rev_spell_rows.json")))
st.known_spells = [r[0] for r in st.known_spell_rows]
st.char_class = g.char_class = "Druid"
g.level, g.max_hp, g.hp, g.max_ma, g.ma = 55, 943, 943, 476, 476
st.char_level = 55
b.x.may_cast_attack = lambda: True
w, sb = s.world, s.spellbook
crab = next(m for m in w.monsters.values() if m.get("name") == "scorpion crab")
atem = sb.find("atem")
def fight(n, mon):
    sent.clear(); b._cool.pop("cast", None); g.in_combat = False; b._area_armed = 0
    b.note_line("*Combat Off*")
    b.fight([(mon["name"], dict(mon)) for _ in range(n)])
    return list(sent)
# the game said atem had no effect on the crab
sb.no_effect.add((crab["num"], atem["Number"]))
out = fight(4, crab)
area_shorts = {r[0] for r in st.known_spell_rows} - {"atem"}
check(f"4 crabs, atem useless: another area spell, not atem ({out})",
      out and not out[0].startswith("atem") and out[0].split()[0] in area_shorts and len(out[0].split()) == 1)
check("…and it says so", any("won't hurt" in str(x) for x in getattr(s, "_log_lines", [])) or b._area_fb_said)
out2 = fight(2, crab)
check(f"2 crabs: no area spell ({out2})", all(len(c.split()) > 1 for c in out2))
# a monster atem does hurt: atem as before
other = next(m for m in w.monsters.values() if m.get("name") == "drooling geist")
sb.no_effect.discard((crab["num"], atem["Number"]))
out3 = fight(3, other)
check(f"3 geists (atem works): atem ({out3})", out3[:1] == ["atem"])
# nothing learned yet: MME's water resistance alone (atem rates 0 against the crabs)
sb.no_effect.discard((crab["num"], atem["Number"]))
out4 = fight(3, crab)
check(f"3 crabs, nothing learned yet: not atem ({out4})", out4 and not out4[0].startswith("atem") and len(out4[0].split()) == 1)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
