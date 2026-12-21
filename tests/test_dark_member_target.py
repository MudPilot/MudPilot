"""Hunt 12-20 (fight2): in the dark a member's hit names the monster after the attack's own words. Omni party 12-20
16:47 (stock board, pitch-black Ancient Ruin): "Dimebag casts godstrike on nanati for 70 damage!" went on the room's
list as 'godstrike on nanati', "Miserable slices and dices angry nanati sorceress for 30 damage!" as 'and dices angry
nanati sorceress', "Tommy critically punches nanati for 66 damage!" as 'punches nanati' — and the bots swung at them:
'pu godstrike on lady of the dark', 'smash punches angry nanati sorceress' ("Your command had no effect", a round
each). The name is MME's name plus the size/mood words just before it."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Tommy"; st.auto_combat = True
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
sent = []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = T(); s._entered = True
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
g = s.state
g.party = {"Dimebag": {}, "Miserable": {}, "Tommy": {}}
def line(t):
    g.feed_line([(t, None)])
def mons():
    return [sh for sh, _r in (g.view.monsters if g.view else [])]
def dark():
    g.view = None
    line("The room is pitch black - you can't see anything")
cases = [
    ("Dimebag casts godstrike on nanati for 70 damage!", "nanati"),
    ("Dimebag casts godstrike on lady of the dark for 81 damage!", "lady of the dark"),
    ("Miserable slices and dices angry nanati sorceress for 30 damage!", "angry nanati sorceress"),
    ("Miserable slices and dices nasty nanati bladesman for 30 damage!", "nasty nanati bladesman"),
    ("Tommy critically punches nanati for 66 damage!", "nanati"),
    ("Miserable punches angry nanati sorceress for 12 damage!", "angry nanati sorceress"),
    # unchanged: the plain shapes the dark-engage rule was written for
    ("Miserable slashes the angry nanati sorceress for 40 damage!", "angry nanati sorceress"),
    ("Miserable clenches a fist and points a finger at nanati deathweaver.", "nanati deathweaver"),
]
for t, want in cases:
    dark()
    line(t)
    m = mons()
    check(f"{t!r} → {want!r} ({m})", m == [want])
# lit room: nothing added, as before
from mudpilot.gamestate import RoomView
import time
g.view = RoomView("Ancient Ruin", {"n"}, t=time.time())
line("Dimebag casts godstrike on nanati for 70 damage!")
check(f"lit room: not added ({mons()})", not mons())
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
