"""Party bug hunt 2026-11-29.
1. A follower back from a restart asks @where for its leader (not in the room yet); the leader invites it and it
   follows again — the leftover search must not walk it off 12 s later (party Miserable 11-25 00:31, 11-26 15:32).
2. A member who answered @where after we last saw them, and wasn't there: no walk back to the old room where we
   last saw them (party PVE 11-27 12:46: 157 steps back to the graveyard after Evolution said the temple)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

def make():
    st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.party_comeback = True
    s = Session(st); s._no_log_file = True
    sent, gotos = [], []
    s.send = lambda c, from_bot=False: sent.append(c)
    s.bot.goto = lambda room, then=None: gotos.append(tuple(room)) or True
    s.bot.goto_bg = lambda room, then=None, done=None: gotos.append(tuple(room)) or True
    return s, sent, gotos

# 1 ---------------------------------------------------------------- follower rejoins: the search is called off
s, sent, gotos = make()
cb, g, b = s.comeback, s.state, s.bot
A, B = (14, 6560), (14, 6561)
g.history.extend([B, A])
g.candidates = [A]
g.view = RoomView("Bristlewood Grove", {"N"}, [], [], [], time.time())
cb.last_seen = {"revolution": (B, time.time() - 60)}
cb._ask_where("Revolution")                         # what _rejoin_tick does when the leader isn't here
cb.fetch["no_invite"] = True
cb.fetch["t"] -= 12
b.walking = False
# Revolution invited us and we joined: following him, in his party
b.x._following = "Revolution"
g.party = {"Revolution": {"t": time.time()}, "Miserable": {"t": time.time()}}
cb.tick()
check(f"following him again: no walk back to where we last saw him ({gotos})", not gotos)
check("the search is over", cb.fetch is None)
# (a leader's scattered-member walk — still in the party, no invite — isn't touched)
s2, sent2, gotos2 = make()
cb2, g2, b2 = s2.comeback, s2.state, s2.bot
g2.history.extend([B, A]); g2.candidates = [A]
g2.view = RoomView("Bristlewood Grove", {"N"}, [], [], [], time.time())
b2.x._own_party = True
g2.party = {"Revolution": {"t": time.time()}, "Miserable": {"t": time.time()}}
cb2.last_seen = {"revolution": (B, time.time() - 60)}
cb2._ask_where("Revolution"); cb2.fetch["no_invite"] = True; cb2.fetch["t"] -= 12
b2.walking = False
cb2.tick()
check(f"leading: a scattered member is still looked for ({gotos2})", gotos2 == [B])

# 2 ---------------------------------------------------------------- answered since we last saw them
s, sent, gotos = make()
cb, g, b = s.comeback, s.state, s.bot
GY, TEMPLE = (17, 327), (1, 2189)
cb._last_members = ["Miserable", "Evolution"]
g.history.extend([GY, (17, 328), TEMPLE])
g.candidates = [TEMPLE]
g.view = RoomView("Temple", {"N"}, [], [], [], time.time())
b.x._own_party = True
g.party = {"Miserable": {}}
cb.last_seen = {"evolution": (GY, time.time() - 360)}   # he died there 6 minutes ago
cb.missing = {"Evolution": {"why": "left behind", "t": time.time() - 360}}
cb.fetch = {"name": "Evolution", "phase": "asked", "room": None, "back": None, "t": time.time()}
b.walking = False
cb.answer("Evolution", "{Temple, Halls of the Dead - map 1 room 2189; exits: n}")
gotos.clear()
cb._ask_where("Evolution")                          # not there: "still isn't with us — asking again"
cb.fetch["t"] -= 11
cb.tick()
check(f"no walk back to the graveyard after he said the temple ({gotos})", GY not in gotos)
cb.fetch["t"] -= 30
cb.tick()
check("then 'didn't say where they are — carrying on'", cb.fetch is None)
# (never answered: the old walk back to where we last saw them still happens)
s, sent, gotos = make()
cb, g, b = s.comeback, s.state, s.bot
g.history.extend([GY, (17, 328), TEMPLE]); g.candidates = [TEMPLE]
g.view = RoomView("Temple", {"N"}, [], [], [], time.time())
b.x._own_party = True; g.party = {"Miserable": {}}
cb.last_seen = {"evolution": (GY, time.time() - 360)}
cb.fetch = {"name": "Evolution", "phase": "asked", "room": None, "back": None, "t": time.time() - 11}
b.walking = False
cb.tick()
check(f"no answer at all: back to where we last saw him ({gotos})", gotos == [GY])

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
