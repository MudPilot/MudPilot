"""Dan, 12-23: the gang house guardians are Friend by default — never attacked unless they start it; your own
Game Data → Monsters rule for one still wins."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DEFAULT_BOARD", "Main")
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamerules import eff
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda *a, **k: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
b = s.bot
for g in ("ruby", "topaz", "amber", "emerald", "sapphire", "amethyst", "onyx", "silver", "gold", "diamond"):
    check(f"{g} guardian: friend by default", eff(st, "monster_attitude").get(f"{g} guardian") == "friend")
rec = {"name": "ruby guardian", "align": 2, "exp": 1}
check("not attacked", not b.hostile(rec))
st.monster_attitude = {"ruby guardian": "enemy"}
check("your own Enemy for it still wins", b.hostile(rec))
check("gigantic black ooze still Run", eff(st, "monster_attitude").get("gigantic black ooze") == "run")
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
