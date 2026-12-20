"""Hunt 12-20 (cohesion_follower): a blind follower is still with its leader — the game moves it along ('-- Following
your Party leader north --') and every room just says 'You are blind.' The left-behind watch read that empty room as
"the leader isn't here": after 30 s it said 'left behind', sent '/Miserable @wait' and the leader stood still for the
whole blindness (the @ok only goes once the follower sees the leader again). A blind room is
like a pitch-black one (Revolution 11-06): it shows nobody, which says nothing about the leader."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Revolution"; st.leader_watch = True
st.leader_gone_wait_cmd = "/{name} @wait"
s = Session(st); s._no_log_file = True
s.notify.send = lambda *a, **k: None
s.on_alert = lambda *a, **k: None
sent = []
s.bot.send = lambda c, *a, **k: sent.append(c)
x, gs = s.bot.x, s.state
feed = lambda *ls: [gs.feed_line([(l, Style())]) for l in ls]

x.note_line("You are now following Miserable.")
gs.party = {"Miserable": {"class": "Mage", "ma": 100, "hp": 100, "rank": "", "t": time.time(), "flags": ""},
            "Revolution": {"class": "Druid", "ma": 100, "hp": 100, "rank": "", "t": time.time(), "flags": ""}}
check("following Miserable", (x._following or "").lower() == "miserable")
gs.in_combat = False
feed("-- Following your Party leader north --", "You are blind.")
check("the room shows as (blind)", gs.view is not None and gs.view.name == "(blind)")

x.leader_watch()
x._behind_since = time.time() - 200          # blind for a while (several rooms)
x._behind_cb_at = 0
x.leader_watch()
x.leader_watch()
check("not 'left behind' while blind", not x._left_behind)
check("no @wait sent to the leader", not any("@wait" in c for c in sent))
check("no @comeback sent to the leader", not any("@comeback" in c for c in sent))

# a lit, seen room without the leader is still left behind
x._behind_since = 0
feed("Dusty Road", "Obvious exits: north, south")
gs.view.players = []
x.leader_watch()
x._behind_since = time.time() - 31
x.leader_watch()
check("seen room without the leader: left behind as before", bool(x._left_behind))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
