"""Hunt 12-20 party_sim3 (3-member Paradigm party sim, injected trouble).
1. An '@party go rift' sent from another room is the next crossing, not a repeat: the 8-s repeat filter dropped the
   second one (a comeback through the rift and straight back, a loop crossing it both ways) — the members never went,
   the leader waited 10 s, '@do'd them, and the party broke each time.
2. A member who left by 'sys goto' (low-HP escape) was still on the list of the room we stood in: the comeback walk
   said 'Found X on the way' before its first step and stood 20 s. Only a room shown since we set off counts.
3. A follower that escaped by 'sys goto' and was told "You are no longer following X." never asked X to come back:
   the party list from its last 'par' still had the others, so comeback.leading() said it led. And the party-broke
   '@comeback' it did send (before landing) named the fight's room it had just left.
4. After '@party go rift' nobody is fetched for 20 s (they regroup on the other side). Once everyone was through and
   back in, that window stayed open: a member who left 4 s into the next Go to was never fetched (626 steps alone).
   The same on the follower's side: through, following again — and its own drop a few seconds later was ignored."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet.sock = object(); s._connected_at = time.time() - 60; s._entered = True
sent = []
s.telnet.send_line = lambda c: sent.append(c)
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


g = s.state
# ---- 1. @party repeat filter
def enter(room):
    g.candidates = [room]; g.history.append(room)


enter((16, 10411))
s.send("@party go rift", from_bot=True)
check(f"first '@party go rift' goes ({sent})", sent.count("@party go rift") == 1)
s.send("@party go rift", from_bot=True)
check("the same one again before we've moved is a repeat (dropped)", sent.count("@party go rift") == 1)
enter((16, 10411))                           # a look / 'pro' in the same room: still not moved on
s.send("@party go rift", from_bot=True)
check("…also after a look in the same room (a blocked leader's retry)", sent.count("@party go rift") == 1)
enter((16, 10650))                           # through the rift, and back a second later
s.send("@party go rift", from_bot=True)
check(f"from the other side it's the next crossing: sent ({sent})", sent.count("@party go rift") == 2)
s.send("@party go rift", from_bot=True)
check("…and repeated there, dropped again", sent.count("@party go rift") == 2)
enter((16, 10411))                           # a loop: south, north, south again within 8 s
s.send("@party go rift", from_bot=True)
check(f"back in the first room after crossing: sent again ({sent})", sent.count("@party go rift") == 3)
sent.clear()
s.send("invite Buddy", from_bot=True)
enter((16, 10650))
s.send("invite Buddy", from_bot=True)
check(f"invites are still one per 8 s wherever we are ({sent})", sent.count("invite Buddy") == 1)

# ---- 2. 'Found X on the way' from a stale room list
cb, b = s.comeback, s.bot
g.candidates = [(6, 953)]
g.view = RoomView("White Marble Corridor", {"N", "S"}, [], [], ["Revolution"], time.time() - 1)   # before they left
cb.fetch = {"name": "Revolution", "phase": "going", "room": (1, 2189), "t": time.time(), "t0": time.time(),
            "no_invite": False}
b.walking = True
stops = []
_stop = b.stop
b.stop = lambda why="", *a, **k: (stops.append(why), setattr(b, "walking", False))
cb.tick()
check(f"stale room list (shown before we set off): not 'found on the way' ({stops})",
      not any("on the way" in x for x in stops) and cb.fetch and cb.fetch["room"] == (1, 2189))
# walked in after that room showed (before we set off), then left by sys goto: still not found on the way
g.member_moves = {"revolution": (time.time() - 0.5, "in")}
g.view = RoomView("White Marble Corridor", {"N", "S"}, [], [], [], time.time() - 1)
cb.fetch["t"] = time.time()
b.walking = True
cb.tick()
check(f"walked in before we set off (then gone): not 'found on the way' ({stops})",
      not any("on the way" in x for x in stops))
g.member_moves = {}
# a room shown since, with them in it: found
time.sleep(0.01)
b.walking = True
g.candidates = [(6, 954)]
g.view = RoomView("White Marble Corridor", {"N", "S"}, [], [], ["Revolution"], time.time())
cb.tick()
check(f"a room shown since we set off with them in it: found on the way ({stops})",
      any("Found Revolution on the way" in x for x in stops))

# ---- 4. the '@party' window ends when everyone's through and back in
b.stop = _stop
b.stop("test")
cb.fetch = None
cb.missing = {}
sent.clear()
g.candidates = [(16, 10650)]
g.party = {"Miserable": {}, "Revolution": {}}
cb.note_sent("@party go rift")
check("'@party go rift': moving together (no comeback for a while)", cb.moving_together())
now = time.time()
g.view = RoomView("Fractured Moor", {"N"}, [], [], ["Revolution"], now)
b._bring = {"dest": (16, 10650), "names": ["Revolution"], "t": now, "from": (16, 10411), "cmd": "go rift",
            "said": True, "item": None, "with": {"revolution"}, "broke": False, "check": True, "sl": cb._self_left}
b._waiting_for_party_through(now)
g.party_read_at = time.time() + 1            # the 'par' answer: Revolution's in
done = not b._waiting_for_party_through(time.time()) and b._bring is None
check(f"everyone through and in the party: carrying on ({sent})", done)
check("…and the '@party' window is over", not cb.moving_together())
b.walking = True
cb.feed_line("Revolution is no longer following you.")
check(f"a member who leaves after that is fetched ({cb.fetch and cb.fetch.get('name')})",
      cb.fetch is not None and cb.fetch.get("name") == "Revolution")
b.walking = False
cb.fetch = None
# someone else's hold (a disband you meant) isn't cut short
cb._self_left = time.time() + 25
b._bring = {"dest": (16, 10650), "names": ["Revolution"], "t": now, "from": (16, 10411), "cmd": "go rift",
            "said": True, "item": None, "with": {"revolution"}, "broke": False, "check": False, "sl": 123.0}
b._waiting_for_party_through(time.time())
check("a longer hold that isn't this '@party's is left alone", cb.moving_together())

# ---- 3. the escaped follower asks its leader to come back
st2 = config.Settings(); st2.save = lambda: None; st2.my_name = "Buddy"
s2 = Session(st2, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s2._no_log_file = True
s2.telnet.sock = object(); s2._connected_at = time.time() - 60; s2._entered = True
sent2 = []
s2.telnet.send_line = lambda c: sent2.append(c)
s2.state.party = {"Miserable": {}, "Revolution": {}, "Buddy": {}}
s2.bot.x.note_line("You are now following Miserable.")
s2.bot.x.leader_watch()
s2.state.candidates = [(15, 1189)]           # the fight's room: 'sys goto sil' sent, not landed yet
s2.safety._escape = {"t": time.time(), "room": (15, 1189), "name": "Narrow Ledge"}
s2.comeback.feed_line("You are no longer following Miserable.")
s2.bot.x.note_line("You are no longer following Miserable.")
check(f"party broke by our own escape, not landed: no '@comeback' naming the room we left ({sent2})",
      not any("@comeback 15/1189" in c for c in sent2))
s2.safety._escape["done"] = True
s2.state.candidates = [(1, 2189)]
s2.safety._escaped_tell_leader()
check(f"escaped follower out of the party (stale party list) asks its leader to come back ({sent2})",
      "/Miserable @comeback 1/2189" in sent2)
# still following (the game hasn't said otherwise), but an 'invite' we passed on for a member set _own_party
sent2.clear()
s2.safety.escape_told = None
s2.bot.x.note_line("You are now following Miserable.")
s2.bot.x.note_line("You have invited Revolution to follow you.")
s2.safety._escaped_tell_leader()
check(f"following, _own_party stale: still asks its leader ({sent2})", "/Miserable @comeback 1/2189" in sent2)
# a leader that escaped has nobody to ask
st3 = config.Settings(); st3.save = lambda: None; st3.my_name = "Miserable"
s3 = Session(st3, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s3._no_log_file = True
s3.telnet.sock = object(); s3._connected_at = time.time() - 60; s3._entered = True
sent3 = []
s3.telnet.send_line = lambda c: sent3.append(c)
s3.state.party = {"Miserable": {}, "Revolution": {}}
s3.bot.x.note_line("Revolution started to follow you.")
s3.state.candidates = [(1, 2189)]
s3.safety._escaped_tell_leader()
check(f"an escaped leader asks nobody ({sent3})", not any("@comeback" in c for c in sent3))

# ---- 4b. the follower's side
cb2 = s2.comeback
cb2.party_move()                             # '@party go forge' from the leader
cb2.feed_line("You are now following Miserable.")
check("following again before the crossing broke anything: still moving together", cb2.moving_together())
cb2.party_move()
cb2.feed_line("You are no longer following Miserable.")
check("the crossing broke the party: moving together", cb2.moving_together())
cb2.feed_line("You are now following Miserable.")
check("through and following again: the crossing's over", not cb2.moving_together())
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
