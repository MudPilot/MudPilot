"""Dan, 12-23 (Omni): '@party touch crystal' into the pitch-black Black Ice Cavern broke the party. Tommy came
through but couldn't see Miserable to 'join' ("You don't see that anywhere!"), the dark room read as "Miserable isn't
here", nobody lit it (he was out of the party), the leader stopped after 3 minutes and stood 3 hours.
Now: the follower, rejoining in the dark, telepaths '@dark' and looks again; the leader lights for one it's waiting
on to rejoin, even though they're out of the party."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.ansi import Style
from mudpilot.gamestate import RoomView
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


def make(me, leader):
    st = config.Settings(); st.save = lambda: None; st.board = "Paradigm"
    st.my_name, st.party_leader = me, leader
    s = Session(st); s._no_log_file = True
    sent = []
    class Tel:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): sent.append(x)
        def close(self): pass
    s.telnet = Tel(); s._entered = True
    s._connected_at = time.time() - 60
    b, g = s.bot, s.state
    b.send = sent.append
    g.in_combat = False
    return s, st, b, g, sent


def line(s, t):
    s._line([(t, Style())])


# --- the leader: Tommy's out of the party (the crystal broke it), we're waiting on him to rejoin
s, st, b, g, sent = make("Miserable", "Miserable")
st.auto_light, st.light_cmd = True, "star"
g.party = {"Tank": {"hp": 100, "t": time.time()}}
g.view = RoomView("Black Ice Cavern, Twisting Tunnel", {"N"}); g.view_seq += 1
b._bring = {"names": ["Tank", "Tommy"], "cmd": "touch crystal", "t": time.time(), "broke": True}
line(s, "Tommy telepaths: @dark")
sent.clear()
r = b.lights.tick()
check(f"leader lights for a member out of the party it's waiting on ({sent})", r and "star" in sent)
s, st, b, g, sent = make("Miserable", "Miserable")
st.auto_light, st.light_cmd = True, "star"
g.party = {"Tank": {"hp": 100, "t": time.time()}}
g.view = RoomView("Somewhere", {"N"}); g.view_seq += 1
line(s, "Stranger telepaths: @dark")
sent.clear(); b.lights.tick()
check(f"…a stranger's @dark still isn't (no regroup wait) ({sent})", "star" not in sent)
# party empty (everyone came through broken): the asked member still gets the light, and no @dark of our own
s, st, b, g, sent = make("Miserable", "Miserable")
st.auto_light, st.light_cmd = True, "star"
g.party = {}
g.view = RoomView("(dark)", set()); g.view_seq += 1
b._bring = {"names": ["Tommy"], "cmd": "touch crystal", "t": time.time(), "broke": True}
line(s, "Tommy telepaths: @dark")
sent.clear(); b.lights.tick()
check(f"…party empty: still lit ({sent})", "star" in sent and "@dark" not in sent)
sent.clear(); b.lights.tick()
check(f"…and a lone leader never says @dark itself ({sent})", "@dark" not in sent)

# --- the follower: rejoining Miserable in a pitch-black room
s, st, b, g, sent = make("Tommy", "Miserable")
g.party = {}
g.view = RoomView("(dark)", set()); g.view_seq += 1
now = time.time()
s._rejoin = {"leader": "Miserable", "t": now - 20, "asked": now - 15, "tries": 0, "joined": False, "no_rego": True}
sent.clear()
s._rejoin_tick()
check(f"follower in the dark asks the leader for a light ({sent})", "/Miserable @dark" in sent)
n = sent.count("/Miserable @dark")
s._rejoin_tick()
check(f"…once, not every tick ({sent})", sent.count("/Miserable @dark") == n)
s._rejoin["dark_asked"] -= 6
s._rejoin_tick()
check(f"…then looks again ({sent})", "" in sent[-1:])  # (12-31: the look is a bare Enter)
# lit now: the leader shows, an @invite goes
g.view = RoomView("Black Ice Cavern, Twisting Tunnel", {"N"}); g.view.players = ["Miserable"]; g.view_seq += 1
sent.clear(); s._rejoin["asked"] = 0
s._rejoin_tick()
check(f"lit and the leader's here: asks for the invite ({sent})", "/Miserable @invite" in sent)
check("…no more @dark", "/Miserable @dark" not in sent)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
