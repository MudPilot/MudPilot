"""12-24 (Omni): 'Upgrade here: blackened wrist guard (Off-Hand) — slot is empty' while wielding an icehammer (Two
handed). An off-hand can't go on with a two-hander: no off-hand upgrades then; with a one-hander they still show."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
st.char_class = "Ranger"; st.char_level = 30
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
gw = s.gearwatch
w = s.world
g = next(x for x in w.gear.values() if x["name"].lower() == "blackened wrist guard")
s.state.carrying = "phoenix feather (Neck), witchwood breastplate (Torso), icehammer (Two handed)"
check("two-hander in hand: no off-hand upgrade", gw._two_handed() and gw.upgrade(g["name"]) is None)
s.state.carrying = "phoenix feather (Neck), witchwood breastplate (Torso), longsword (Weapon Hand)"
up = gw.upgrade(g["name"])
check(f"one-hander: the off-hand still counts ({up and up[1]})", not gw._two_handed() and up and up[1] == "Off-Hand")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
