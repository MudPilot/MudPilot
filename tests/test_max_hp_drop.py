"""12-19, Dan: Dimebag (priest) cast minor healing on itself every few seconds while 'par' showed it at [H:100%].
Its last 'st' said 232/245; its max had since dropped to 220, so 220/245 = 89.8% sat under the 90% heal line for
good. The game's own 100% in 'par' now resets the max to what we have."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Dimebag"
s = Session(st); s._no_log_file = True
g = s.state
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)

from mudpilot.ansi import Style


def feed(*lines):
    for ln in lines:
        g.feed_line([(ln, Style())])

check("the game state knows our name", g.my_name == "Dimebag")
g.hp, g.max_hp = 232, 245
for ln in ["[HP=220/MA=96]:", "The following people are in your travel party:",
           "  Miserable Cunt                 (Ranger)     [M: 80%] [H:100%] R - Frontrank",
           "  Tommy Chong                    (Mystic)     [K: 33%] [H:100%] R - Frontrank",
           "  Dimebag Darrel                 (Priest)     [M: 61%] [H:100%]   - Backrank",
           "[HP=220/MA=96]:"]:
    feed(ln)
check(f"par says we're full at 220: max is 220 now ({g.hp}/{g.max_hp})", g.hp == 220 and g.max_hp == 220)
check(f"party still read ({sorted(g.party)})", {"Miserable", "Tommy", "Dimebag"} <= set(g.party))
# a member's 100% doesn't touch ours
g.hp, g.max_hp = 200, 245
for ln in ["The following people are in your travel party:",
           "  Miserable Cunt                 (Ranger)     [M: 80%] [H:100%] R - Frontrank",
           "  Dimebag Darrel                 (Priest)     [M: 61%] [H: 81%]   - Backrank", "[HP=200/MA=96]:"]:
    feed(ln)
check(f"not full: max left alone ({g.max_hp})", g.max_hp == 245)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
