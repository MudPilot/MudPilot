"""Remote @commands, bug hunt 2026-12-20 (remote_cmds):
1. Two members' '@invite' in the same second off an old room view (omniv1 12-19 15:36:58: both followers fell through
   'go hole' and asked at once) — the second ask took the first one's place: Tommy got no invite and no answer.
2. A say aimed at someone else ('Miserable says (to Tommy) "@stop"', seen by the whole room) was run as our own
   command, and an answer said to someone else could be read as an answer to us.
4. Two members' '@comeback' to the same room at once (omniv1 12-20 09:15:49): the second got "busy working out another
   route - try again" though the trip being worked out went to its room too.
5. A follower restarting for an update sends '@stop' by itself; a second one (two followers updating, or one after a
   hand Stop) counted as "a second @stop clears Rego" — back from the update, the loop was gone (omniv1 12-18 12:03).
6. Three '@have' asks in one second sent 'i' three times (Dimebag 12-19 15:07:53); one listing answers them all.
3. Answers lost their '·' / '—' (the game takes ASCII only): "in 3.7 hours  made 32.1k", "following X  nothing…"."""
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
st.remote_enabled = True
st.remote_channels = {"telepath": True, "say": True, "gangpath": True, "broadcast": False}
st.remote_players = {"Dan": ["query", "location", "move", "invite"]}
st.trust_my_characters = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet.sock = object(); s._connected_at = time.time() - 60
sent, replies = [], []
s.telnet.send_line = lambda c: sent.append(c)
r = s.remote
r.reply = lambda ch, who, text: replies.append((ch, who, text))
g = s.state

def view(players):
    g.view = RoomView("Stone Tunnel", {"W"}, [], [], players, time.time()); g.view_seq += 1

# ---- 1. two @invites at once, neither in the old view
view([])
r._channel = "telepath"
a = r.c_invite("Tommy", "")
b = r.c_invite("Dimebag", "")
check(f"both asks wait for the look ({a}, {b})", a is None and b is None)
check(f"…one look for both ({sent})", sent.count("") == 1)
view(["Tommy", "Dimebag"])
sent.clear(); r._invite_tick()
check(f"Tommy invited after the look ({sent})", "invite Tommy" in sent)
check(f"Dimebag invited after the look ({sent})", "invite Dimebag" in sent)
check(f"…both told ({replies})", {w for _c, w, t in replies if t.startswith("inviting")} == {"Tommy", "Dimebag"})
# the same member asking twice is one wait, not two invites
replies.clear(); sent.clear()
view([])
r.c_invite("Tommy", ""); r.c_invite("Tommy", "")
w_ = getattr(r, "_invite_waits", None) or []
check(f"same member twice: one wait ({w_})", len(w_) == 1)
view([])
r._invite_tick()
check(f"…one 'not in my room' ({replies})", len(replies) == 1 and "not in my room" in replies[0][2])

# ---- 2. directed says
replies.clear(); sent.clear()
s.bot.stop = lambda *a, **k: None
handled = r.feed_line('Dan says (to Tommy) "@where"')
check(f"a say to someone else isn't our command ({handled}, {replies})", not handled and not replies)
handled = r.feed_line('Dan says (to you) "@version"')
check(f"a say to us is ({replies})", handled and replies and "MudPilot" in replies[-1][2])
replies.clear()
handled = r.feed_line('Dan says (to Miserable) "@version"')
check(f"…to us by name too ({replies})", handled and replies)
replies.clear()
handled = r.feed_line('Dan says "@version"')
check(f"a plain room say is for everyone, as before ({replies})", handled and replies)
# an answer said to someone else isn't an answer to our question
seen = []
s.bot.errands.have_answer = lambda who, msg: seen.append((who, msg)) or True
r.feed_line('Tommy says (to Dimebag) "{yes: log raft}"')
check(f"someone else's answer isn't read as ours ({seen})", not seen)
r.feed_line('Tommy says (to you) "{yes: log raft}"')
check(f"…an answer to us still is ({seen})", seen == [("Tommy", "{yes: log raft}")])

# ---- 3. plain ASCII answers
del r.reply                                   # the real reply → _pieces
p = r._pieces("telepath", "Dan", "Level 24, 286.3k to 25 in 3.7 hours · made 32.1k at 76.8k/hr")
check(f"'·' kept as a separator ({p})", p == ["/Dan {Level 24, 286.3k to 25 in 3.7 hours - made 32.1k at 76.8k/hr}"])
p = r._pieces("telepath", "Dan", "following Miserable — nothing of my own to carry on")
check(f"'—' kept as a separator ({p})", p == ["/Dan {following Miserable - nothing of my own to carry on}"])
p = r._pieces("say", "Dan", "walking to  (15/923)")
check(f"no double spaces ({p})", p == [">Dan {walking to (15/923)}"])

# ---- 4. two members' @comeback to the same room in the same second (omniv1 12-20 09:15:49)
r.reply = lambda ch, who, text: replies.append((ch, who, text))
replies.clear()
b, cb = s.bot, s.comeback
g.set_room((1, 1)); g.party = {"Tommy": {"t": time.time()}, "Dimebag": {"t": time.time()}}
cb.meet_outside_toll = lambda f, room, ts=False: False
planned = []
def fake_bg(sender, key, where):
    planned.append(key); b._planning = True
    return f"working out the route to {where} - one moment"
r._goto_bg = fake_bg
r._channel = "telepath"
first = r.c_comeback("Tommy", "1/2189")
second = r.c_comeback("Dimebag", "1/2189")
check(f"first one plans the trip ({first}, {planned})", planned == [(1, 2189)] and "working out" in (first or ""))
check(f"second one: on the same trip, not 'busy' ({second})", second == "on my way to 1/2189")
check(f"…fetching Dimebag, Tommy queued behind ({cb.fetch and cb.fetch.get('name')}, {getattr(cb, 'queued', None)})",
      cb.fetch and cb.fetch.get("name") == "Dimebag" and cb.fetch.get("room") == (1, 2189) and
      "Tommy" in (getattr(cb, "queued", None) or []))
b._planning = False

# ---- 5. a follower's restart '@stop' doesn't wipe Rego (omniv1 12-18 12:02:58 Tommy + 12:03:04 Dimebag, both updating)
from mudpilot.megamud_files import MPath
del b.stop                                    # (stubbed in 2.)
cb.fetch, cb.missing, cb.queued = None, {}, []
def walking():
    trip = MPath(name="Go to 13/825 Pirate Galleon", author="", start_hash="a", end_hash="b")
    b.path, b.walking, b.loop = trip, True, False
    b._goto_target = (13, 825)
g.party = {"Tommy": {"t": time.time()}, "Dimebag": {"t": time.time()}}
walking()
out = r.c_stop("Tommy", "")
check(f"Tommy's @stop stops the walk, Rego kept ({out}, {bool(b.resume)})", not b.walking and bool(b.resume))
out = r.c_stop("Dimebag", "")
check(f"Dimebag's @stop a moment later keeps Rego ({out})", bool(b.resume) and "cleared" not in out)
out = r.c_stop("Tommy", "")
check(f"the same member's second @stop still clears it (0.8.185) ({out})", not b.resume and "Rego cleared" in out)
walking()
b.stop("Stopped by you")
check("stopped by hand: Rego there", bool(b.resume))
out = r.c_stop("Tommy", "")
check(f"…a member's restart @stop after that keeps it ({out})", bool(b.resume))
out = r.c_stop("Evolution", "")
check(f"…someone outside the party still clears it ({out})", not b.resume and "Rego cleared" in out)

# ---- 6. three '@have' asks at once read the pack once (Dimebag 12-19 15:07:53: 'i' went three times)
replies.clear(); sent.clear()
g.carrying = ""
r._inv_ask = []
for item in ("wooden skiff", "log raft", "silverbark canoe"):
    r._channel = "telepath"
    r.c_have("Miserable", item)
check(f"one 'i' for three asks ({sent})", sent.count("i") == 1)
g.carrying = "log raft, 3 silver nobles"
r.inv_answer()
check(f"…and all three answered ({replies})", [t for _c, _w, t in replies] ==
      ["no wooden skiff", "yes: log raft", "no silverbark canoe"])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
