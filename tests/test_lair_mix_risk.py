"""Dan, 12-15: "None of those lairs are dangerous for tommy" — Huge Cave 1/1753 (Max 4) spawns 10 kinds of orc and
goblin; the route warning counted a full room of the hardest hitter (4 orc fanatics, ~156% of a L18's HP). The warning
now weighs a likely spawn: one of the worst, the rest the average. Routing keeps the all-worst guard rail. And the
warning is a flashing badge now, not a window (app._route_warn only remembers it)."""
import os, sys, time, types
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_class = "Ranger"; st.char_level = 21
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
g, b = s.state, s.bot
g.level, g.char_class, g.max_hp, g.hp, g.ac, g.dr = 21, "Ranger", 272, 272, 43, 7
g.party = {}
full, n, worst = b.lair_danger((1, 1753))
mix, _n, _w = b.lair_danger((1, 1753), mix=True)
check(f"Huge Cave: worst {worst['name']}, up to {n}", worst["name"] == "orc fanatic" and n == 4)
check(f"a likely spawn is well under a room of 4 fanatics ({mix:.0f} vs {full:.0f})", mix < 0.7 * full)
rk = b.room_risk((1, 1753), hp=179)
check(f"warning for a 179-HP member, solo walker: {rk}", rk is None or rk[0] < 100)
g.party = {"Miserable": {}, "Tommy": {"class": "Mystic"}, "Dimebag": {"class": "Priest"}}
check(f"…in the party of three: not risky ({b.room_risk((1, 1753), hp=179)})", b.room_risk((1, 1753), hp=179) is None)
# the badge: _route_warn opens no window
from mudpilot.app import App
app = object.__new__(App)
app.s = s
App._route_warn(app, "1 dangerous lair(s) on the way", 10)
check("route warning only remembered for the badge", app._danger_msg and app._danger_msg[0].startswith("1 dangerous"))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
