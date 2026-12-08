"""Dan, 12-08: Settings → Combat → 'Show my damage at the end of each round' — a '» Round: …' line on the screen
half a second after each round's lines, once per round; off by default."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
shown = []
s.on_line = lambda segs: shown.append("".join(t for t, _ in segs))
cl = s.combatlog

check("off by default", st.show_round_damage is False)
for ln in ("You slash the orc for 120 damage!", "You critically slash the orc for 300 damage!",
           "You swing at the orc, but miss!", "The orc smashes you for 40 damage!"):
    cl.feed_line(ln)
now = time.time()
check("not yet: the round may still be coming in", cl.round_note(now) is None)
note = cl.round_note(now + 0.6)
check(f"the round's line ({note})", note == "» Round: 420 damage · 2 hits (1 crit), 1 miss · took 40")
check("only once a round", cl.round_note(now + 1.0) is None)

# a round where only the monster swings: not shown
cl._close_round()
cl.feed_line("The orc smashes you for 25 damage!")
check("monster-only round: nothing", cl.round_note(time.time() + 0.6) is None)

# through the session: off = nothing, on = the line on the screen
cl._close_round()
cl.feed_line("Your magma blast strikes the orc for 64 damage!")
cl._round["last"] -= 1
s._round_note(time.time()) if st.show_round_damage else None
check("setting off: no line", not shown)
st.show_round_damage = True
s._round_note(time.time())
check(f"setting on: the line scrolls on the screen ({shown})", shown == ["» Round: 64 damage · 1 hit"])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
