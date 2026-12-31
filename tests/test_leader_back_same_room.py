"""Qzyphus 12-31 (0.8.328): the leader (Mayhem) logged off and back on in our room. We joined on their @join
("You are now following Mayhem"), but the room list from before their login didn't show them, and the rejoin waited
for an @invite answer that never came (the 'ask first' skip only ended after an @invite, which a leader 'not here'
never gets): '/Mayhem @comeback 10 271' every minute, the leader answering "we're in the same room"."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
from mudpilot.gamestate import RoomView
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"
st.auto_combat = st.auto_rest = st.auto_bless = st.auto_heal = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
g, x = s.state, s.bot.x
feed = lambda t: s._line([(t, Style())])
s._connected_at = time.time() - 600
feed("You are now following Mayhem")
x._followed_t = time.time() - 600                     # (joined long ago)
feed("Mayhem just left the Realm.")
check("leader gone noticed", x._leader_gone_since)
g.party = {}
g.view = RoomView("Ancient Keep, Throne Room", {"N"}, [], [], ["Grimor"], time.time() - 30)   # looked before the login
feed("Mayhem just entered the Realm.")
rj = getattr(s, "_rejoin", None)
check("a rejoin is set up (ask first)", rj and rj["leader"] == "Mayhem" and rj.get("ask_first"))
rj["t"] -= 1                                           # (a moment later Mayhem says @join)
feed("You are now following Mayhem")
check("following Mayhem again", (x._following or "").lower() == "mayhem")
sent.clear()
for _ in range(3):
    s._rejoin_tick()
check(f"no '@comeback' to a leader we're following again ({sent})", not any("@comeback" in c for c in sent))
check(f"the rejoin is done ({getattr(s, '_rejoin', None)})", not getattr(s, "_rejoin", None))
# the old guard still holds: a 'following' from before the leader dropped is no proof — ask first
feed("You are now following Mayhem")
x._followed_t = time.time() - 600
s._rejoin = {"leader": "Mayhem", "t": time.time(), "asked": time.time() - 15, "tries": 0, "joined": False,
             "ask_first": True}
g.view = RoomView("Ancient Keep, Throne Room", {"N"}, [], [], ["Grimor", "Mayhem"], time.time())
sent.clear(); s._rejoin_tick()
check(f"stale follow: still asks for the invite first ({sent})", "/Mayhem @invite" in sent and getattr(s, "_rejoin", None))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
