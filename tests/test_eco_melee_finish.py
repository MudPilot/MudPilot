"""Report 12-11 (ranger, Go to): a monster we've already swung at (backstab / melee) stays in the fight — Eco coming back
on after a rest mustn't walk away from it mid-fight."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Ranger"; st.char_level = 50
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b = s.bot
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st.eco_travel = True; b.walking = True; b.loop = False
b.path = type("P", (), {"steps": [], "title": "Go to x"})()
b.eco_limits = lambda: (2700, 54)
s.state.max_hp, s.state.hp = 673, 562
liz = {"name": "fat cave lizard", "exp": 300, "attack_data": {}}
mobs = [("fat cave lizard", liz)]
check("small fry, not fighting → walked past", b._eco_filter(mobs) == [])
# resting: Eco is off, so the backstab went out
s.state.resting = True
check("resting → Eco off, it's fought", len(b._eco_filter(mobs)) == 1)
s.state.resting = False
b._melee_on, b._melee_target, b._attack_sent_at = True, "fat cave lizard", time.time()
check("backstab just sent (no *Combat Engaged* yet) → still fought", len(b._eco_filter(mobs)) == 1)
s.state.in_combat = True; b._attack_sent_at = time.time() - 20
check("in combat with it → finished, not walked away from", len(b._eco_filter(mobs)) == 1)
other = [("thin cave lizard", {"name": "thin cave lizard", "exp": 300, "attack_data": {}})]
check("a different lizard in the next room → walked past", b._eco_filter(other) == [])
s.state.in_combat = False; b._melee_on = False
check("fight over → walked past again", b._eco_filter(mobs) == [])
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
