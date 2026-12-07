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

# Grimor 12-07 ('push sarcophagus') and Dan 12-07 (Buddy 'abil' 3-4 times a minute in the Lost City treetops after
# 'turn knot' / 'push knot' / 'tear bark'): a map action that opens the way on from this room is walking, not a quest
g.carrying = ""
for room, cmd in (((6, 859), "push sarcophagus"), ((16, 547), "turn knot"), ((16, 567), "push knot"),
                  ((16, 569), "tear bark")):
    g.candidates = [room]
    check(f"'{cmd}' in {room[0]}/{room[1]} (opens the way on) doesn't re-read abil", not poked(cmd))
g.candidates = [(16, 356)]
check("'go hatch' (an exit's own text) doesn't re-read abil", not poked("go hatch"))
g.candidates = [(1, 1)]
check("'push sarcophagus' somewhere it opens nothing still re-reads abil", poked("push sarcophagus"))
check("'drop 5 silver nobles' (coin weight) doesn't re-read abil", not poked("drop 5 silver nobles"))
check("'drop golden lion key' still re-reads abil", poked("drop golden lion key"))
# a way on that's behind a quest flag still re-reads
gated = next(((k, ex) for k, r in s.world.rooms.items() for ex in r.exits.values()
              if ex.kind == "text" and ex.text_commands and s.world.ABIL_GATE_RE.search(ex.etype or "")
              and __import__("re").match(r"^(say|ask|give|push|pull|press|turn|touch|use)", ex.text_commands[0], 2)), None)
if gated:
    g.candidates = [gated[0]]
    check(f"'{gated[1].text_commands[0]}' in {gated[0]} (behind a quest flag) still re-reads abil",
          poked(gated[1].text_commands[0]))
g.candidates = []
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
