"""Grimor (Cleric 12), 2026-12-05 (report-20261206-100917): "still firing abil too often". 26 'abil's in one
screen: every one came a few seconds after the bot's own auto-search ('search' in each room) or its weapon bless
('use black flail'), both of which matched the quest-command words. Those are routine now; 'use lion key w',
'search' with a direction/target and 'turn stand' still re-read."""
import os, sys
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
g.carrying = ("19 runic coins, silvery skullcap (Head), holy medallion (Neck), black flail (Weapon Hand), "
              "golden lion key, rune-carved staff")

def poked(cmd):
    b._quest_poke = 0
    b.note_quest_cmd(cmd)
    return b._quest_poke > 0

check("auto-search's 'search' doesn't re-read abil", not poked("search"))
check("'sea' doesn't re-read abil", not poked("sea"))
check("'use black flail' (wielded weapon bless) doesn't re-read abil", not poked("use black flail"))
check("'use flail' doesn't re-read abil", not poked("use flail"))
check("'use holy medallion' (worn) doesn't re-read abil", not poked("use holy medallion"))
check("'use lion key w' (not worn) still re-reads abil", poked("use lion key w"))
check("'use rune-carved staff' (carried, not worn) still re-reads abil", poked("use rune-carved staff"))
check("'search north' still re-reads abil", poked("search north"))
check("'turn stand' still re-reads abil", poked("turn stand"))
check("'ask commander orb' still re-reads abil", poked("ask commander orb"))
g.carrying = ""
check("'use black flail' with no inventory read still counts", poked("use black flail"))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
