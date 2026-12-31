"""Hunt 12-20 (party_sim_stock): a follower that can't follow one step (held, blocked, a failed move) stays where it was
and the leader walks on. The follower sees "Miserable just left to the north." but no new room, so its room list from
before still has the leader on it. The left-behind watch went by that list and never said 'left behind': no @wait,
no @comeback, and a leader whose Go to had already arrived stood there without it for good (stock party sim: split
150 s+ and never regrouped)."""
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
gs.in_combat = False
feed("Dusty Road", "Obvious exits: north, south")
gs.view.players = ["Miserable"]
gs.view.t = time.time() - 1
x.leader_watch()
check("leader in the room: not behind", not x._left_behind and not x._behind_since)

# the leader walks on, we don't go with them (no '-- Following your Party leader --', no new room)
feed("Miserable just left to the north.")
x.leader_watch()
check(f"the leader walking out starts the left-behind clock ({x._behind_since})", bool(x._behind_since))
x._behind_since = time.time() - 31
x.leader_watch()
check("30 s on: left behind", bool(x._left_behind))
check(f"…and the leader is told @wait ({sent})", any(c == "/Miserable @wait" for c in sent))

# the leader comes back in: back with them (and the @ok for that @wait)
sent.clear()
feed("Miserable walks into the room from the north.")
x.leader_watch()
check("leader walks back in: back with them", not x._left_behind)
check(f"…@ok sent ({sent})", any("@ok" in c for c in sent))

# a fresh room view that lists the leader after they left (they walked back while we looked): still with them
x._behind_since = 0
feed("Miserable just left to the north.")
time.sleep(0.01)
feed("Dusty Road", "Obvious exits: north, south")
gs.view.players = ["Miserable"]
x.leader_watch()
check("a newer room view listing the leader wins over the older 'just left'", not x._behind_since)

# up / down: "Miserable just left downwards." (no 'to the')
x._behind_since = 0; x._left_behind = None; gs.member_moves = {}
feed("Dusty Road", "Obvious exits: north, down")
gs.view.players = ["Miserable"]
gs.view.t = time.time() - 1
x.leader_watch()
feed("Miserable just left downwards.")
x.leader_watch()
check(f"'just left downwards' starts the clock too ({gs.member_moves.get('miserable')})", bool(x._behind_since))

# ---- the leader's side: a Go to that arrived without a member still in the party
st2 = config.Settings(); st2.save = lambda: None; st2.my_name = "Miserable"; st2.board = "Stock"
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
s2 = Session(st2, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s2._no_log_file = True
sent2 = []
s2.send = lambda c, from_bot=False, *a, **k: sent2.append(c)
g, b, cb = s2.state, s2.bot, s2.comeback
g.party = {"Miserable": {"t": time.time()}, "Revolution": {"t": time.time()}}
b.x._own_party = True
rooms = [(1, 2189), (1, 527), (1, 520), (1, 2316), (1, 324)]
for r in rooms:
    g.history.append(r)
g.candidates = [rooms[-1]]
cb.last_seen = {"revolution": (rooms[0], time.time() - 40)}
b.walking = False
b._arrived_at = 0
cb.tick()
check(f"idle (no Go to just ended): a member elsewhere isn't chased, as before ({sent2})", "/Revolution @where" not in sent2)
b._arrived_at = time.time() - 10                # 'Arrived: Go to …' 10 s ago, Revolution last seen 40 s ago
b._arrived_dest = rooms[-1]
cb._scatter_asked = {}
cb.tick()
check(f"a Go to arrived without them: @where, then fetched ({sent2})", "/Revolution @where" in sent2)
check(f"…and back to where the Go to went afterwards ({cb.fetch and cb.fetch.get('back')})",
      cb.fetch and cb.fetch.get("back") == ("goto", rooms[-1], None))
check("…no invite while still in the party", cb.fetch and cb.fetch.get("no_invite")
      and not any(c.startswith("invite") for c in sent2))
cb.fetch = None; sent2.clear(); cb._scatter_asked = {}
b._arrived_at = time.time() - 10
st2.hands_off = True
cb.tick()
check("Hands off: not chased", "/Revolution @where" not in sent2)
st2.hands_off = False

# ---- found them, then left behind again a minute later: asked again (not held back by the 2-minute 'asked lately')
cb.fetch = None; sent2.clear(); st2.hands_off = False
cb._scatter_asked = {"revolution": time.time() - 70}           # asked (and found) 70 s ago
cb.last_seen = {"revolution": (rooms[0], time.time() - 35)}    # with us after that, left behind 35 s ago
b._arrived_at = time.time() - 5; b._arrived_dest = rooms[-1]
cb.tick()
check(f"left behind again after being found: asked again at once ({sent2})", "/Revolution @where" in sent2)
cb.fetch = None; sent2.clear()
cb._scatter_asked = {"revolution": time.time() - 70}
cb.last_seen = {"revolution": (rooms[0], time.time() - 80)}    # not seen since the last ask: still the 2-minute wait
cb.tick()
check(f"…not seen since the last ask: the 2-minute wait holds ({sent2})", "/Revolution @where" not in sent2)

# ---- the member walked in after our room showed ("Revolution walks into the room from the east."): here
from mudpilot.gamestate import RoomView
cb.fetch = None; sent2.clear(); cb._scatter_asked = {}
g.view = RoomView("Temple Street", {"N", "S"}, [], [], [], time.time() - 3)
g.member_moves = {"revolution": (time.time() - 2, "in")}
cb.last_seen = {"revolution": (rooms[0], time.time() - 40)}
b._arrived_at = time.time() - 5
cb.tick()
check(f"walked in after us: counted here, no @where ({sent2})", cb._here("Revolution") and "/Revolution @where" not in sent2)
g.member_moves = {"revolution": (time.time() - 4, "in")}       # came in before this room showed: not here
check("walked in before our current room showed: not here", not cb._here("Revolution"))
g.member_moves = {}

# ---- a walked text exit ('go path') a member didn't follow, party not broken: fetched, not called off by the next 'par'
from mudpilot.gamestate import RoomView
cb.fetch = None; cb.missing = {}; sent2.clear(); b._arrived_at = 0
st2.party_say_cmds = []
s2.on_settings_changed = lambda *a, **k: None
g.candidates = [(1, 1404)]
g.view = RoomView("Darkwood Forest", {"N", "S"}, [], [], [], time.time())
b._bring = {"dest": (1, 1404), "names": ["Revolution"], "t": time.time() - 9, "from": (1, 1403), "cmd": "go path"}
b._waiting_for_party_through(time.time())
check(f"didn't follow 'go path': asked @where ({sent2})", "/Revolution @where" in sent2)
check("…still in the party: fetched without an invite", cb.fetch and cb.fetch.get("no_invite"))
g.party["Revolution"]["t"] = time.time() + 1      # a 'par' read since, listing them (they never left the party)
cb.answer("Revolution", "{Park Plaza - map 1 room 112; exits: south, east}")
cb.tick()
check(f"…a 'par' listing them doesn't call the fetch off ({cb.fetch and cb.fetch.get('phase')})",
      cb.fetch is not None and cb.fetch.get("room") == (1, 112))

# ---- held by a Messages rule the plain 'you are held' words don't cover: the party's told @held (and @ok after)
#      (Stock 12-18 09:14: 'thin tendrils' held two followers, neither said @held, the leader walked on, party broke)
st3 = config.Settings(); st3.save = lambda: None; st3.my_name = "Dimebag"
s3 = Session(st3); s3._no_log_file = True
out3 = []
class _T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): out3.append(x)
    def close(self): self.connected = False
s3.telnet = _T()
s3.state.party = {"Dimebag": {}, "Tommy": {}}
s3.bot.x._following = "Tommy"
def line3(t):                                     # the order session._line uses
    s3.comeback.feed_line(t); s3.msgrules.feed_line(t); s3.bot.note_line(t)
for start, end, rule in (("You are bound by sticky threads", "The organic cords binding you dissolve", "thin tendrils"),
                         ("Your legs are entangled by a bola!", "You work yourself free.", "bola")):
    out3.clear(); s3.bot.x.care._reported.clear(); s3.bot.x.ailments.clear(); s3.msgrules.conditions.clear()
    line3(start); time.sleep(0.05)
    check(f"{rule}: held ({list(s3.msgrules.conditions)}) and the party's told @held ({out3})",
          "held" in s3.msgrules.conditions and any(c.strip() == "@held" for c in out3))
    out3.clear(); line3(end); time.sleep(0.05)
    check(f"{rule} wears off: @ok ({out3})", any(c.strip() == "@ok" for c in out3))

# ---- our own '@party sys goto' failed: the room from before the move (still listing the leader) is no guide
from mudpilot.gamestate import RoomView as _RV
out3.clear()
s3.bot.x._following = ""
s3.state.party = {}
s3.state.candidates = [(1, 2189)]
s3.state.view = _RV("Silvermere Town Square", {"N", "S"}, players=["Dimebag", "Tommy"], t=time.time() - 20)
s3._connected_at = time.time() - 60
s3._rejoin = {"leader": "Dimebag", "t": time.time() - 10, "asked": time.time() - 2, "tries": 1, "joined": False,
              "ask_first": True, "no_rego": True, "moved": time.time() - 10}
s3._rejoin_tick()
check(f"party move 10 s ago, room shown before it: looks again ({out3})", any(c.strip() in ("l", "") for c in out3))
out3.clear()
s3.state.view = _RV("Silvermere Town Square", {"N", "S"}, players=["Tommy"], t=time.time())
s3._rejoin_tick()
check(f"…the fresh look hasn't got the leader: asks them to come back, no @invite ({out3})",
      any("@comeback" in c for c in out3) and not any("@invite" in c for c in out3))
out3.clear()
s3._rejoin = {"leader": "Dimebag", "t": time.time() - 3, "asked": time.time() - 40, "tries": 1, "joined": False,
              "ask_first": True, "no_rego": True, "moved": time.time() - 3}
s3.state.view = _RV("Silvermere Town Square", {"N", "S"}, players=["Dimebag"], t=time.time() - 20)
s3._rejoin_tick()
check(f"…but in the first seconds (the leader re-invites a member that made it): no look yet ({out3})",
      not any(c.strip() == "l" for c in out3))

# ---- a nameless gang-house room isn't 'Park Plaza'' (a name MME gives other rooms): the tracker never puts us there
w = s2.world
check("nameless 15/852 doesn't fit 'Park Plaza' (MME's name for 10 rooms)", not w.match_room((15, 852), "Park Plaza", {"S", "E"}))
check("…it still fits a gang-house title MME hasn't got", w.match_room((15, 852), "Entrance Green House Room", {"S", "E"}))
check("…and a real Park Plaza still fits", w.match_room((1, 112), "Park Plaza", {"S", "E"}))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
