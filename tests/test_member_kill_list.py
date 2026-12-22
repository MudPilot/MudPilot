"""Report 12-22 (stock board, warlock + priest): the warlock's opening flash fizzled; meanwhile the priest killed the
fierce dark cultist — "The dark cultist collapses without a sound." The warlock wasn't in the fight, so no exp line
took it off the room list, and the next attack went at the dead one twice: "Your command had no effect", a lost round.
Out of combat, a monster's death line now takes the one just hit off the list."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
from mudpilot.ansi import Style

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Mayhem"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
g = s.state
w = s.world
line = lambda t: g.feed_line([(t, Style())])
rec = lambda n: {"name": n, "num": 0}

def room(*names):
    g.view = RoomView("Dark Cavern", {"NW"}, [(n, rec("dark cultist") if "cultist" in n else rec(n)) for n in names],
                      [], [], time.time())
    g.view_seq += 1
    g.in_combat = False
    g.need_refresh = False

names = lambda: [sh for sh, _r in g.view.monsters]

# the report's lines: a member's hit names the full name, the death line only the base name
room("giant bat", "fierce dark cultist", "dark cultist")
line("Grimor moves to attack fierce dark cultist.")
line("You attempt to cast flash, but fail.")
line("Grimor pounds fierce dark cultist for 51 damage!")
line("The dark cultist collapses without a sound.")
check(f"the fierce one (just hit) is off the list: {names()}", names() == ["giant bat", "dark cultist"])
check("and a look is due", g.need_refresh)

# only one fits: that one goes, with no hit line needed
room("giant bat", "dark cultist")
line("The dark cultist collapses without a sound.")
check(f"the only cultist is off: {names()}", names() == ["giant bat"])

# two fit and nothing says which: leave the list, look again
room("fierce dark cultist", "dark cultist")
for _ in range(3):
    line("Grimor is searching the area.")
line("The dark cultist collapses without a sound.")
check(f"ambiguous: list kept, look due: {names()}", len(names()) == 2 and g.need_refresh)

# in a fight of our own the exp line does it (_kill_credit) — not touched here
room("giant bat", "dark cultist")
g.in_combat = True
line("Grimor pounds dark cultist for 48 damage!")
line("The dark cultist collapses without a sound.")
check(f"in combat: left for the exp line: {names()}", names() == ["giant bat", "dark cultist"])
line("You gain 25 experience.")
check(f"exp line credits it: {names()}", names() == ["giant bat"])

# not a death: speech, someone dying elsewhere in words
room("giant bat", "dark cultist")
line('Grimor says "The dark cultist dies tonight"')
check(f"speech isn't a death: {names()}", len(names()) == 2)
line("The sentry insults you with his dying breath.")
check(f"'dying breath' isn't this: {names()}", len(names()) == 2)

# our own kill out of melee (a spell, no combat on): the death line takes it off, the exp line still credits it
room("giant bat", "dark cultist")
line("The dark cultist collapses without a sound.")
line("You gain 25 experience.")
check(f"out of combat, exp after the death line credits it: {g.last_kill_name} {names()}",
      g.last_kill_name == "dark cultist" and names() == ["giant bat"])

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
