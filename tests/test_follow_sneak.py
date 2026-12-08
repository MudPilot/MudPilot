"""12-08 (Dan, PvP party): Sneak by worked for 12-15 rooms, a fight broke Revolution's sneak, and he never sneaked again —
ran ~10 rooms until Dan sent '@do sn'. Two causes, both fixed:
1. 'sn' then a heal (grme) in the same breath: the heal broke the sneak, but the game's 'Attempting to sneak...' came
   after it and switched sneaking back on. A cast/sit/search sent after the 'sn' now wins.
2. Follow moves ('-- Following your Party leader X --') print 'Sneaking...' on Paradigm when you are; only our own moves
   were checked for it. A follow room with no 'Sneaking...' now means the sneak is gone, so the follower sneaks again."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Revolution"
st.buffs = [{"cast": "grme", "enabled": True}]
s = Session(st); s._no_log_file = True
wire = []
class T:
    connected = True
    def send_line(self, x): wire.append(x)
    def close(self): pass
s.telnet = T(); s._entered = True
gs = s.state
feed = lambda *ls: [gs.feed_line([(l, Style())]) for l in ls]

# 1. 'sn', then a heal, then the game's answer to the 'sn'
gs.sneaking = False
s.send("sn")
s.send("grme")
feed("Attempting to sneak...")
check("sn + heal before the answer: not sneaking", gs.sneaking is False)
s.send("sn")
feed("Attempting to sneak...")
check("sn on its own: sneaking", gs.sneaking is True)
gs.sneak_broken_at = time.time() - 1
s.send("sn")
feed("Attempting to sneak...")
check("a cast BEFORE the sn doesn't spoil it", gs.sneaking is True)

# 2. follow moves: 'Sneaking...' after each while sneaking; one without = sneak lost
gs.sneaking = True
feed("-- Following your Party leader north --", "Sneaking...")
feed("-- Following your Party leader north --", "Sneaking...")
check("follow moves with 'Sneaking...': still sneaking", gs.sneaking is True)
feed("-- Following your Party leader north --")          # this one came without the banner
check("…the room itself isn't judged yet (the banner comes just after it)", gs.sneaking is True)
feed("-- Following your Party leader east --")
check("next follow move: the last one had no 'Sneaking...' → sneak lost, sneak again", gs.sneaking is False)

# an 'sn' between follow moves resets the check (a room before it says nothing about now)
feed("Attempting to sneak...")
gs.sneak_broken_at = 0
feed("Attempting to sneak...")
check("sneak again: sneaking", gs.sneaking is True)
feed("-- Following your Party leader east --", "Sneaking...")
check("…and the next follow move keeps it", gs.sneaking is True)

# a board that never prints 'Sneaking...' on follow moves: never flips it off
st2 = config.Settings(); st2.save = lambda: None
s2 = Session(st2); s2._no_log_file = True
g2 = s2.state
g2.sneaking = True
for d in ("north", "east", "south"):
    g2.feed_line([(f"-- Following your Party leader {d} --", Style())])
check("a board with no follow banner at all: left alone", g2.sneaking is True)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
