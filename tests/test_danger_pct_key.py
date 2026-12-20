"""Bug hunt 2026-12-20 (danger_flee): Bot.danger_room remembers its answer per room under a key of your HP/AC/DR/party
— but not route_danger_pct itself. Lowering the setting (60 -> 30) changed nothing for routes until your HP, AC or
party changed; nor did the first answer before your class/spells were known (every lair 'safe')."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_level = 30; st.char_class = "Mage"
st.route_danger_pct = 60
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
g, b, w = s.state, s.bot, s.world
g.level, g.max_hp, g.hp, g.ac, g.dr = 30, 300, 300, 30, 4
g.known_spells = ["mmis", "magm", "simp"]
# a lair that costs ~30-50% of max HP: not dangerous at 60, dangerous at 20
pick = None
for k, r in w.rooms.items():
    if not r.lair:
        continue
    est = b.lair_danger(k)[0]
    if g.max_hp * 0.3 < est < g.max_hp * 0.5:
        pick = (k, est)
        break
check(f"a middling lair found ({pick})", pick is not None)
room = pick[0]
def later():                       # (the key is worked out once every 2 s: a few seconds on)
    if getattr(b, "_danger_key", None):
        b._danger_key = (b._danger_key[0] - 3, b._danger_key[1])
check("at 60%: not a dangerous lair", b.danger_room(room) is False)
st.route_danger_pct = 20; later()
check("Settings -> 20%: now it is (same HP, AC, party)", b.danger_room(room) is True)
st.route_danger_pct = 60; later()
check("back to 60%: not again", b.danger_room(room) is False)
# before the class and spells are known nothing's judged; once they are, it's judged at once
g.known_spells = []; st.char_class = ""; g.char_class = ""; st.attack_spells = []
st.route_danger_pct = 20
b._danger_key = None
check("class/spells not known yet: not judged", b.danger_room(room) is False)
st.char_class = "Mage"; g.known_spells = ["mmis", "magm", "simp"]; later()
check("known now: judged straight away", b.danger_room(room) is True)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
