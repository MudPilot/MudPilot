"""Dan 12-14: a monster attitude 'Run' (Game Data → Monsters) — leave the room when it's there; MudPilot ships the
gigantic black ooze as Run (your own setting for it wins)."""
import os, sys, types
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, gamerules as GR
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
check("shipped: the gigantic black ooze is Run", GR.eff(st, "monster_attitude").get("gigantic black ooze") == "run")
st.monster_attitude = {"gigantic black ooze": "enemy"}
check("your own setting wins", GR.eff(st, "monster_attitude").get("gigantic black ooze") == "enemy")
st.monster_attitude = {"gigantic black ooze": GR.NORMAL}
check("'normal' takes the shipped one away", "gigantic black ooze" not in GR.eff(st, "monster_attitude"))
st.monster_attitude = {}

s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
b = s.bot
ooze = dict(s.world.monsters.get(63) or {"name": "gigantic black ooze", "align": 1})
check("Run monsters aren't attacked", not b.hostile(ooze))
logs, sent = [], []
b.log = lambda m, *a, **k: logs.append(m)
b.flee = lambda *a, **k: sent.append("flee")
s.state.candidates = [(6, 866)]
s.state.view = types.SimpleNamespace(monsters=[("gigantic black ooze", ooze)], exits=["N"], t=0, items=[])
check("in the room: 'gigantic black ooze'", b._run_from_here() == "gigantic black ooze")
st.monster_attitude = {"gigantic black ooze": "enemy"}
check("set to Enemy: not run from", b._run_from_here() is None)
st.monster_attitude = {}
s.state.party = ["Miserable", "Revolution"]
b.x.leading = lambda: False
check("a party follower leaves it to the leader", b._run_from_here() is None)
# Dan 12-16: two ooze runs in Labyrinth Passage 1/2073 marked the minotaur there "too strong" for 30 minutes — the
# only way to 1/2124, so "No walkable route". Running from a Run monster isn't running from what's too strong
import time
del b.flee
b.x.leading = lambda: True
s.state.party = []
st.auto_combat = True
mino = {"name": "big minotaur"}
s.state.view = types.SimpleNamespace(monsters=[("gigantic black ooze", ooze), ("big minotaur", mino)], exits=["N"],
                                     t=0, items=[])
b._run_from_here = lambda: "gigantic black ooze"
b._must_fight_here = lambda: False
s.send = lambda *a, **k: None
b.send = lambda *a, **k: None
for i in range(3):
    b._cool["run"] = 0
    b.flee(mark=False)
check(f"ooze runs don't mark the room too strong ({getattr(b, '_too_strong', {})})",
      not getattr(b, "_too_strong", {}))
b.flee(); b._flee_at = 0; b.flee()
check("two real runs still do", (6, 866) in getattr(b, "_too_strong", {}))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
