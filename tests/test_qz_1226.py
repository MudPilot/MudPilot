"""Reports 12-26 (a ninja on a stock board): "attempting bs after failed sneak" — 'hide' in the worm's room, 'e' out,
a silent failed sneak, 'w' back without "Sneaking...", and 'bs cave worm' as if still hidden. And "trying to sneak
between unsuccessful picklock attempts" — "Your skill fails you this time." wasn't read as a failed pick."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.ansi import Style
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
b.log = lambda m, *a, **k: None
line = lambda t: s._line([(t, Style())])
st.bs_attacks, st.attack_cmd, st.bs_cmd = True, "a {target}", "bs {target}"
g.candidates = [(1, 866)]
line("Attempting to hide...")
check("hidden in the worm's room", g.hidden_room == (1, 866))
try:
    g._locate(("move", "E", None), "Dark Cave", set())
except Exception as ex:
    print("  (locate:", type(ex).__name__, ex, ")")
check(f"a move out ends the hide ({g.hidden_room})", g.hidden_room is None)
g.candidates = [(1, 866)]
g.sneaking = False
b._bs_try = None
check(f"back in, not sneaking: plain attack ({b._opening_attack('a cave worm', 'cave worm', 1)})",
      b._opening_attack("a cave worm", "cave worm", 1) == "a cave worm")

b._opening_dir = "S"
b._locked_dir = None
b._door_wait_until = time.time() + 2.5
b.note_line("Your skill fails you this time.")
check(f"failed pick read: next try at once, no step (and no sneak) first ({b._locked_dir}, {b._door_wait_until})",
      b._locked_dir == "S" and b._door_wait_until == 0)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
