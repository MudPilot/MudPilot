"""Hunt 12-06 (pyramid_sim): a follower never sends the 'u' itself, so the pyramid timer's level count (walk() notes
each 'u') never moved for it — Revolution's timer stayed on through levels 3-5 (no rest, no @wait for up to 20 min).
The leader's move up ('-- Following your Party leader up --') now counts the same."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Revolution"; st.char_level = 47
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = Tel(); s._entered = True
b, g = s.bot, s.state
feed = lambda *ls: [s._line([(l, Style())]) for l in ls]
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
g.party = {"Miserable": {"hp": 100, "t": time.time()}, "Revolution": {"hp": 100, "t": time.time()}}
b.x._following = "Miserable"
feed("[HP=684/MA=473]:Scorched Cavern, Firepit", "Obvious exits: south, west, up")
feed("[HP=684/MA=473]:", "-- Following your Party leader up --", "You have a strange feeling that time is running out!")
feed("Great Pyramid", "Also here: Miserable*.", "Obvious exits: north, west")
check("follower: timer on in the pyramid", b.hurrying())
feed("[HP=684/MA=473]:", "-- Following your Party leader north --", "Great Pyramid", "Also here: Miserable*.",
     "Obvious exits: south, east")
check("…a move along the level doesn't count", b.hurrying() and not b._hurry.get("ups"))
feed("[HP=684/MA=473]:", "-- Following your Party leader up --", "Great Pyramid", "Also here: Miserable*.",
     "Obvious exits: north, south")
check("led up to level 2: still timed", b.hurrying() and b._hurry.get("ups") == 1)
feed("[HP=684/MA=473]:", "-- Following your Party leader east --", "Great Pyramid", "Also here: Miserable*.",
     "Obvious exits: west, south")
feed("[HP=684/MA=473]:", "-- Following your Party leader up --", "Great Pyramid", "Also here: Miserable*.",
     "Obvious exits: north, south")
check("led up to level 3: the timer's off (rest / @wait back)", not b.hurrying())
check("…and resting is allowed again", not getattr(b, "_no_rest_until", 0) or b._no_rest_until < time.time())
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
