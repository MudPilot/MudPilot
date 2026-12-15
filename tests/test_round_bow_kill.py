"""0.8.254 (player report): a bow's "You loose an arrow and strike deranged priest for 27 damage!" was put down as a
round against 'arrow' (its damage missing from the priest's total), and the line where the priest died read
"477 / 800 (60%)" — it had been hurt before (or MME's HP is high). Dead is dead: no percentage."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.combatlog import MY_HIT_RE, AND_HIT_RE

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.show_round_damage = True
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
cl = s.combatlog
for ln in ("You loose an arrow and strike deranged priest for 27 damage!",
           "You critically loose an arrow and strike deranged priest for 120 damage!"):
    cl.feed_line(ln)
r = cl._round
check(f"bow hits: the priest's round ({r and r.get('mon')})", r and r.get("mon") == "deranged priest")
check(f"…and its total ({cl.fight_dmg})", cl.fight_dmg.get("deranged priest") == 147 and "arrow" not in cl.fight_dmg)
m = AND_HIT_RE.match("You surprise the orc and stab it for 300 damage!")
check("'…and stab it': still the orc", m and m.group(1) == "it")
cl.feed_line("You surprise the orc and stab it for 300 damage!")
check(f"backstab total on the orc ({cl.fight_dmg})", cl.fight_dmg.get("orc", 0) == 300 or "it" not in cl.fight_dmg)
cl.feed_line("*Combat Off*")
cl.fight_dmg.clear()
for ln in ("You whip deranged priest for 300 damage!", "You lash deranged priest for 177 damage!",
           "The deranged priest shouts out some gibberish, falling to the ground dead.",
           "You gain 200000 experience.", "*Combat Off*"):
    cl.feed_line(ln)
    if ln.startswith("You gain"):
        s.state.last_kill_name = "deranged priest"
        cl.on_exp(200000)
note = cl.round_note() or ""
check(f"the kill line: dead, no percentage ({note})", "dead" in note and "%" not in note and "477" in note)
cl.feed_line("You whip deranged priest for 50 damage!")
cl._round["last"] -= 1
import time
note = cl.round_note() or ""
check(f"a fresh one later: back to the percentage ({note})", "%" in note)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
