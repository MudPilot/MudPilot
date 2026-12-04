"""Grimor (Cleric 8), 2026-12-04 (report-20261204-121459): "mudpilot inputting 'abil' more often than seems
necessary". Every 'turn fierce zombie' (the Cleric's turn-undead spell) matched the quest-command word 'turn'
('turn stand' opens the Golden Spire library), so 'abil' was read again after nearly every fight.
A known spell aimed at a monster in the room is a cast, not a quest step; 'turn stand' still re-reads."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Grimor"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
b.log = lambda m, *a, **k: None

check("the world has a spell whose short is 'turn'",
      any((sp.get("Short") or "").lower() == "turn" for sp in s.world.spells.values()))

class View:
    monsters = [("fierce zombie", None), ("giant bat", None)]
    items = ["stand"]
g.view = View()

def poked(cmd):
    b._quest_poke = 0
    b.note_quest_cmd(cmd)
    return b._quest_poke > 0

check("'turn fierce zombie' (spell at a monster here) doesn't re-read abil", not poked("turn fierce zombie"))
check("'turn zom' (short target) doesn't re-read abil", not poked("turn zom"))
check("'turn stand' (room command) still re-reads abil", poked("turn stand"))
check("'ask commander orb' still re-reads abil", poked("ask commander orb"))
check("'turn' with no target still counts", poked("turn"))
g.view = View(); View.monsters = []
check("'turn zombie' with no monster here still counts", poked("turn zombie"))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
