"""Bug hunt 2026-11-29, stops/stalls:
F1 - Dark Pit: every short pit lap waited 15 s for the next 'pro' (the room was known since the last one).
F2 - party dig loop: the 'came through - inviting back' invite after 'climb out' was dropped as a repeat of the invite
     Revolution had already taken (+15 s on 16 of 27 laps).
F3 - after following Revolution's loop, Miserable led a Go to with Revolution in tow but still named him leader:
     "Not inviting Revolution - they lead" on both sides, party split ~50 min.
F4 - "Step 26 goes southwest ... can't tell which room this is" 0.6 s after 'pro' confirmed 13/530.
Review #5 - the pilot's unanswered 'pro' counted a 'You are stunned!' answer as a miss."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
from mudpilot.gamestate import RoomView
from mudpilot.megamud_files import Step
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.locate_cmd = "pro"; st.char_level = 55
st.auto_spells = st.auto_bless = st.auto_rest = st.auto_heal = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = Tel(); s._entered = True
b, g, x = s.bot, s.state, s.bot.x
feed = lambda *ls: [s._line([(l, Style())]) for l in ls]
logs = []
b.log = lambda m, *a, **k: logs.append(m)

# ---- F1: the room was known since the last 'pro' -> the next one after ~3 s, not 15 s
bsent = []
real_send = b.send
b.send = lambda c, *a, **k: bsent.append(c)
b.in_deadly = lambda: False
b.x.stunned = lambda: False
g.in_combat = False
g.locate_ok += 1
b._locate_at = time.time() - 4; b._locate_seen = g.locate_ok
g.located = ((13, 322), time.time() - 4)
g.candidates = [(13, 211)]                      # climbed out, dug: the room was known after the last 'pro'
g.view = RoomView("Jungle Trail", {"N", "S"}, [], [], [], time.time()); g.view_seq += 1
check("room known: no 'pro'", not b.maybe_locate())
g.candidates = []
g.view = RoomView("Dark Pit", {"U"}, [], [], [], time.time()); g.view_seq += 1
b._unsure_since = time.time() - 3
check(f"in the next pit 4 s after the last 'pro': asks again ({bsent})", b.maybe_locate() and bsent == ["pro"])
bsent.clear()
g.locate_ok += 1                                # answered
b._unsure_since = time.time() - 3; b._locate_at = time.time() - 4
check("never known since the last 'pro': still the 15 s wait", not b.maybe_locate() and not bsent)
g.candidates = [(13, 322)]                       # the room 'pro' itself answered isn't "moved on"
b.maybe_locate(); g.candidates = []
b._unsure_since = time.time() - 3
check("known only as the room 'pro' answered: still the 15 s wait", not b.maybe_locate() and not bsent)

# ---- Review #5: the pilot doesn't ask while stunned, and a stunned answer isn't a miss
b.x.stunned = lambda: True
check("pilot: no 'pro' while stunned", not b.pilot._can_ask())
check("locate_now: no 'pro' while stunned", not b.locate_now("test"))
b.x.stunned = lambda: False
b._locate_failed = 0
b._stun_seen = time.time() - 2
b.pilot.asked = {"t": time.time() - 60, "ok": g.locate_ok}
g.candidates = [(13, 211)]
try:
    b.pilot._where(time.time())
except Exception as ex:
    print("  (pilot._where:", ex, ")")
check(f"pilot: an unanswered 'pro' just after a stun isn't a miss (failed={b._locate_failed})", b._locate_failed == 0)
b._stun_seen = 0
b.pilot.asked = {"t": time.time() - 60, "ok": g.locate_ok}
try:
    b.pilot._where(time.time())
except Exception as ex:
    print("  (pilot._where:", ex, ")")
check(f"pilot: …but one otherwise is (failed={b._locate_failed})", b._locate_failed == 1)
b._locate_failed = 3; b.resume = None
b.rego()
check("Rego with nothing to carry on still gives 'pro' another go", b._locate_failed == 0)
b.send = real_send

# ---- F2: an invite that was taken / a party that broke isn't a repeat
sent.clear()
s.send("invite Revolution", from_bot=True)
feed("Revolution started to follow you.", "Revolution is no longer following you.", "Your party has been disbanded.")
s.send("invite Revolution", from_bot=True)
check(f"invite again 2 s after the party broke: goes out ({sent})", sent.count("invite Revolution") == 2)
sent.clear()
s.send("invite Evolution", from_bot=True); s.send("invite Evolution", from_bot=True)
check(f"a plain repeat (nothing happened) is still dropped ({sent})", sent.count("invite Evolution") == 1)
s._party_sent = {}

# ---- F3: someone following us means we lead, whoever we followed before
s._party_hold_until = 0
feed("You are now following Revolution.", "You are no longer following Revolution.")
check(f"after following Revolution: he's remembered as leader ({s.my_leader()})", s.my_leader().lower() == "revolution")
feed("Revolution started to follow you.")
check(f"Revolution follows us: nobody leads us ({s.my_leader()!r})", s.my_leader() == "")
s._party_sent = {}; s._party_hold_until = 0
sent.clear()
s.send("invite Revolution", from_bot=True)
check(f"…so inviting him goes out ({sent})", "invite Revolution" in sent)

# ---- F4: 'pro' confirmed the room the step starts in -> plan again, don't count redraws to a stop
stops, plans = [], []
b.stop = lambda why="", *a, **k: stops.append(why)
b.goto_bg = lambda tgt, then=None, **k: plans.append(tgt)
b.back_route = lambda *a, **k: None
b.send = lambda c, *a, **k: None
b.in_deadly = lambda: False
here_ = (13, 530)
step = Step("", 0, "SW", [], here_, (13, 531))
b.path = type("P", (), {"title": "Go to 13/785", "steps": [step], "is_loop": False})()
b.idx = 0; b.walking = True
b._goto_target = (13, 785); b._regoto_at = 0; b._wall = None; b._wall_replan = None
g.candidates = [here_]
g.located = (here_, time.time() - 1)
b._locate_at = time.time() - 1                 # 'pro' a second ago: locate_now says no
g.locate_until = 0
def redraw():
    g.view = RoomView("Path", {"E", "N", "SE"}, [], [], [], time.time()); g.view_seq += 1
redraw()
r = [b._no_such_exit(step, here_)]
for _ in range(3):
    redraw(); r.append(b._no_such_exit(step, here_))
check(f"room confirmed by 'pro': plans the Go to again ({plans})", plans == [(13, 785)])
check(f"…and doesn't stop ({stops})", not stops)
# not sure where we are and no Go to: three quick redraws aren't a stop any more (needs 8 s)
plans.clear(); b._wall = None
g.located = None
b.path = type("P", (), {"title": "Loop", "steps": [step], "is_loop": True})()
for _ in range(4):
    redraw(); b._no_such_exit(step, here_)
check(f"three quick redraws (well under 8 s): no stop yet ({stops})", not stops)
b._wall[1] -= 9; b._wall[4] -= 9
redraw(); b._no_such_exit(step, here_)
# (report 12-31: a loop doesn't stop there any more — it feels its way out, then goes on with the loop)
check(f"…3 tries and 8 s: a loop feels its way out ({stops[:1]})", stops and "lost on the loop" in stops[0]
      and b.feelout.active)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
