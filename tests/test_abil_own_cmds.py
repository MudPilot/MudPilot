"""Dan, 12-14: "miserable on omni still uses abil a lot... it shouldn't, or at least shouldn't hardly ever." Every read
after the login one followed something MudPilot did itself: 'search e' for a hidden exit, a route's 'touch rod
barrier' / 'pull lever', 'drop log' (the raft stash), 'give log to dimebag', 'use potion of levitation', 'give 50 gold
Tommy'. Those aren't quest steps any more; what you type, a leader's @do, and talking to someone still are."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
g.party = {"Dimebag": {}, "Tommy": {}}
def poked(cmd, bot):
    b._quest_poke = 0
    b.note_quest_cmd(cmd, bot)
    return bool(b._quest_poke)
for c in ("search e", "touch rod barrier", "pull lever", "drop log", "give log to dimeb", "use potion of levitation",
          "give 50 gold Tommy"):
    check(f"MudPilot's own '{c}': no abil", not poked(c, True))
check("you typing 'give 50 gold Tommy' (a party member): no abil", not poked("give 50 gold Tommy", False))
check("you typing 'give chalice to bishop': abil", poked("give chalice to bishop", False))
check("you typing 'pull lever': abil", poked("pull lever", False))
check("a route's 'ask sphinx stars': abil", poked("ask sphinx stars", True))
s.remote._in_do = True
check("a leader's @do 'touch statue': abil", poked("touch statue", True))
s.remote._in_do = False
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
