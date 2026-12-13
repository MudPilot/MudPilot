"""Dan, 12-12: "a level 50 dragging a level 10 — if the shit he's running by is going to do considerable damage to the
level 10 it should still fight". Eco's hit limit is 8% of the party's weakest max HP, a monster hitting a member
counts, and a member below the Eco HP % makes Eco fight like you being low does."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_eco_weakest"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Big"; st.char_level = 50
st.eco_min_exp = 0; st.eco_max_hit = 0; st.eco_hp_pct = 60
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
b.log = lambda m, *a, **k: None
try:
    os.remove(b._aggr_file())
except OSError:
    pass
b._aggr_set = None
st.eco_travel = True; b.walking = True; b.loop = False
b.path = type("P", (), {"steps": [], "title": "Go to x"})()
g.max_hp, g.hp = 700, 700
g.party = {"Big": {"hp": 100}, "Small": {"hp": 100}}
check(f"alone in sync: the hit limit is 8% of your 700 ({b.eco_limits()[1]})", b.eco_limits()[1] == 56)
b._weakest_hp = lambda *a, **k: 120
check(f"a 120-HP member: limit 25 (the floor) ({b.eco_limits()[1]})", b.eco_limits()[1] == 25)
rec = dict(s.world.monster_names.get("giant rat") or {"name": "giant rat", "exp": 20})
rec["attack_data"] = {}
g.candidates = [(1, 100)]
g.view = RoomView("Cave", ["north"]); g.view.monsters = [("giant rat", rec)]
mobs = list(g.view.monsters)
check("rat walked past", b._eco_filter(mobs) == [])
b.eco_note_hit("The giant rat bites Small for 30 damage!")
check(f"it bit the small member for 30 (over his 25): fought ({b._eco_filter(mobs)})", b._eco_filter(mobs) == mobs)
b._eco_hits = {}
check("forgotten: walked past again", b._eco_filter(mobs) == [])
g.party["Small"]["hp"] = 40
check("the small member at 40% (under Eco's 60%): everything fought", b._eco_filter(mobs) == mobs)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
