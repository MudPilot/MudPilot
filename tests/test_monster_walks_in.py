"""Dan, 12-13: "Nanati sorceress walks into the room from the west … should automatically attack it without having to
see it displayed in the room." Its arrival line puts it on the room's list at once (dark rooms too)."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
g = s.state
g.party = {"Miserable": {}, "Dimebag": {}, "Tommy": {}}
g.candidates = [(15, 252)]
from mudpilot.ansi import Style
_feed = g.feed_line
g.feed_line = lambda t: _feed([(t, Style())])
def names():
    return [sh for sh, _r in (g.view.monsters if g.view else [])]
g.view = RoomView("White Corridor", {"north", "southeast"}, monsters=[], t=time.time())
g.feed_line("[HP=218/MA=31]:nanati sorceress moves into the room from the east.")
check(f"a sorceress walks in: on the room's list at once ({names()})", "nanati sorceress" in names())
g.feed_line("Big nanati sorceress moves into the room from the south.")
check(f"…the big one too ({names()})", any("big nanati sorceress" == n.lower() for n in names()))
g.view = RoomView("(dark)", None, t=time.time())
g.feed_line("A nanati bladesman walks into the room from the west.")
check(f"in the dark as well ({names()})", "nanati bladesman" in names())
n0 = len(names())
g.feed_line("Lexia walks into the room from the west.")
g.feed_line("Dimebag walks into the room from the south.")
check(f"players and party members aren't monsters ({names()})", len(names()) == n0)
g.view = RoomView("White Corridor", {"north"}, monsters=[], t=time.time())
g.note_command("n")
g.feed_line("nanati shadow moves into the room from the south.")
check(f"stepping out: not put on the room we're leaving ({names()})", not names())
# …and the bot attacks it on the same tick, without waiting for the look
st.auto_combat = True
sent = []
class Tel:
    connected = True
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
b = s.bot
g.pending.clear(); g.in_combat = False
g.hp = g.max_hp = 200
g.view = RoomView("White Corridor", {"north", "southeast"}, monsters=[], t=time.time() - 5)
g.feed_line("nanati sorceress moves into the room from the east.")
check("the arrival asked for a look", g.need_refresh)
for _ in range(3):
    b.tick()
check(f"…and it attacked straight away ({sent})", any("sorceress" in x for x in sent))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
