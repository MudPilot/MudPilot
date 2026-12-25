"""12-25 report (0.8.314): back from an update restart, the leader's first room view ('Also here: Grimor.') came before
the first HP prompt. Game Data's 'invite if seen' fired then, session.send dropped it (nothing automatic goes out
until we're in the realm), it was marked done anyway, and Grimor never counted as arriving again: the party stayed
apart. Now the invite waits for the first room view after we're in."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
st = config.Settings(); st.save = lambda: None; st.my_name = "Mayhem"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet.sock = object(); s._connected_at = time.time() - 60
sent = []
s.telnet.send_line = lambda c: sent.append(c)
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


g = s.state
g.candidates = [(1, 1959)]
p = s.players._seen("Grimor"); p["invite_if_seen"] = True
# still logging in: the realm's first room shows before the first HP prompt
s._at_login, s._entered = True, False
g.view = RoomView("Ancient Crypt", {"S", "W"}, [], [], ["Grimor"], time.time())
sent.clear(); s.players.on_room(g)
check(f"before the first prompt: no invite yet ({sent})", not any(c.startswith("invite") for c in sent))
check("…and not marked as invited", not p.get("_invited"))
# in: the next room view (the bot's look) invites him
s._at_login, s._entered = False, True
g.view = RoomView("Ancient Crypt", {"S", "W"}, [], [], ["Grimor"], time.time())
sent.clear(); s.players.on_room(g)
check(f"in the realm: the next look invites him ({sent})", "invite Grimor" in sent)
# and still only once while he stands there
sent.clear(); s.players.on_room(g)
check(f"…once, not every look ({sent})", not any(c.startswith("invite") for c in sent))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
