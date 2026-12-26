"""Report 2026-12-26 (Mage 20, Stock, Rhudaur loop): 'Danger ahead: up to 2x dark monk (0/round each, ~72 damage)'.
A lair judged from fights seen there has no per-round figure (assess() puts dpr 0), and the log printed the 0.
It now says the damage comes from fights seen there; MME-only estimates keep their per-round number."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from types import SimpleNamespace
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Baba"; st.char_level = 20; st.char_class = "Mage"
st.danger_check = True; st.auto_rest = True; st.danger_stop = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
g, b, w = s.state, s.bot, s.world
g.level, g.max_hp, g.hp = 20, 206, 120
g.in_combat = False
lair = next(k for k, r in w.rooms.items() if r.lair)
logs = []
b.log = lambda m, *a, **k: logs.append(m)
b._rest_barred = lambda: False
step = SimpleNamespace(dest=lair)

def run(assessed):
    logs.clear(); s.danger._said.clear(); b._danger_hp = 0
    s.danger.needed_pct = lambda room: (83.0, dict(assessed))
    held = b._danger_ahead(step, [])
    return held, " | ".join(logs)

held, msg = run({"count": 2, "mob": "dark monk", "dmg": 72, "rounds": 0, "dpr": 0, "observed": True})
check(f"rests first ({held})", held)
check(f"no '0/round each' for a lair judged from fights seen there: {msg!r}", "0/round" not in msg and "~72 damage" in msg
      and "fights seen there" in msg)
held, msg = run({"count": 3, "mob": "ogre", "dmg": 90, "rounds": 4, "dpr": 15, "observed": True})
check(f"a real per-round figure is still shown: {msg!r}", "15/round each, ~90 damage" in msg)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
