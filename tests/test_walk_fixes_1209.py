"""Bug hunt DECISIONS_1130 walk items:
- stops N4: "You are too heavy to move!" with no weakness — drop cheap coins (not stash coins), never say "a weakness
  wears off"; weakened — wait for it, and say so.
- pathfiles #6: an imported loop with the room unsure prefers a step whose own room is a candidate over a hash match.
- simwalk N1: a loop passing the same room twice doesn't flip between the two steps on every tick.
- simwalk N2: digging with the room too dark to see after every dig stops after a few digs."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_walk_1209"))
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
logs, sent = [], []
s.log = lambda m, *a, **k: logs.append(m)
s.send = lambda c, from_bot=False, **k: sent.append(c)
s.on_alert = lambda m: None
b, g, w = s.bot, s.state, s.world
stopped = []
b.stop = lambda why="", *a, **k: stopped.append(why)
b.route_around = lambda *a, **k: True

# ---------------------------------------------------------------- too heavy to move (stops N4)
st.drop_small_coins = True
st.stash_coins = ["gold crown", "platinum piece", "runic coin"]
st.item_rules = ""
st.drop_default_junk = False
g.enc = (5100, 5040, "Heavy", 101)
g.coins = {"copper farthing": 300, "silver noble": 40, "gold crown": 500}
g.party = {}
s.msgrules.conditions.pop("held", None)
b.x.ailments.pop("held", None)
here_ = (14, 5290)
g.candidates = [here_]
b._resends = ((here_, "nw"), 1)
b._heavy_move_at = b._heavy_move_at_prev = b._heavy_since = time.time()
b._step_sent_at = 0
b._resend_guard(here_, "nw")
check(f"heavy, not weak: drops cheap coins ({sent})", any(c.startswith("drop 183 copper farthing") for c in sent))
check("…and reads the pack again", "i" in sent)
check(f"…never says a weakness wears off ({logs})", not [l for l in logs if "weakness wears off" in l])
check("…logs why it's dropping", [l for l in logs if "Too heavy to move" in l and "dropping 183 copper" in l])
check("…won't pick them straight back up", (here_, "copper farthing") in getattr(b, "_no_coin", {}))
g.coins = {"gold crown": 500}
sent.clear(); logs.clear()
orig_ready = b.ready
b.ready = lambda key, secs: True if "heavy" in key else orig_ready(key, secs)
b._heavy_move_at = time.time()
b._resend_guard(here_, "nw")
check(f"only stash coins and no party here: gold kept ({sent})", not [c for c in sent if "gold" in c])
check(f"…says there's nothing cheap to drop ({logs})", [l for l in logs if "nothing cheap to drop" in l])
# Dan, 12-18: two full followers telepathed '@do get 2 gold crowns' to the leader in every room. A party MudPilot here:
# still drop to get moving, but never ask it to pick them up (each MudPilot decides for itself)
from mudpilot.gamestate import RoomView
g.party = {"Miserable": {}, "Dimebag": {}}
g.view = RoomView("Huge Cavern", {"n", "s"}, players=["Dimebag"], t=time.time())
try:
    s.partysync.peers["Dimebag"] = {"rest": 0, "hp": 100, "ma": 100, "t": time.time()}
except TypeError:
    s.partysync.peers.add("dimebag")
sent.clear(); logs.clear()
b._heavy_move_at = time.time()
b._resend_guard(here_, "nw")
check(f"party member here: drops gold to move ({sent})", [c for c in sent if c.startswith("drop") and "gold" in c])
check(f"…but never asks them to pick it up ({sent})", not [c for c in sent if "@do" in c])
g.party = {}; g.view = None; g.enc = (5100, 5040, "Heavy", 101)
sent.clear(); logs.clear()
s.msgrules.conditions["held"] = {"since": time.time(), "start": "You feel weak and powerless!"}
b._heavy_move_at = time.time()
b._resend_guard(here_, "nw")
check(f"weakened: waits for it to wear off ({logs})", [l for l in logs if "weakened" in l] and not
      [c for c in sent if c.startswith("drop")])
s.msgrules.conditions.pop("held", None)
b.ready = orig_ready

# ---------------------------------------------------------------- loop resync (pathfiles #6, simwalk N1)
def step(room, move, h="AAAA0001"):
    class S: pass
    x = S(); x.room = room; x.hash = h; x.move = move; x.pre = []; x.dest = None
    return x
class MP: pass
mp = MP(); mp.title = "test loop"; mp.resolve_note = ""; mp.resolved = True
ra, rb, rc = (13, 781), (13, 782), (13, 783)
hb = w.room(rb).mega_hash if w.room(rb) else "B"
mp.steps = [step(ra, "e", "X1"), step(rb, "sw", hb), step(rc, "ne", "X3"), step(rb, "w", hb)]
b.path = mp
g.candidates = [rb, (13, 9998)]
# a step far away with a matching hash vs. the step whose own room is the candidate
mp.steps[0].hash = hb; mp.steps[0].room = (13, 9999)
j = b._index_for_current(0)
check(f"room unsure: the step whose own room is a candidate wins over a nearer hash-only match ({j})", j in (1, 3))
mp.steps[0].hash = "X1"; mp.steps[0].room = ra

# N1: here = 13/782 (steps 2 and 4); from idx 2 the nearest alternates 2 <-> 4 with each step
g.candidates = [rb]
b._last_resync = None
now = time.time()
picks = []
idx = 1
for i in range(8):
    j = b._index_for_current(idx)
    j = b._resync_hysteresis(mp, rb, j, now + i * 0.1)
    picks.append(j)
    idx = (j + 1) % 4                                 # the move was sent: the walker moves on a step
check(f"same room twice in a loop: resync stays on one step ({picks})", len(set(picks)) == 1)
j = b._resync_hysteresis(mp, rb, 3, now + b.RESYNC_STICK_SECS + 1)
check(f"…for a while, not for ever ({j})", j == 3)
j = b._resync_hysteresis(mp, rc, 2, now + 20)
check("another room: no stickiness", j == 2)

# ---------------------------------------------------------------- dig in the dark (simwalk N2)
dig = step((13, 211), None, "D")
dig.pre = ["dig treasure"]
stopped.clear()
b._dig_at = 0
b._dig_dark = 0
b._dig_check = None
t = time.time()
for i in range(5):
    b._stay_sent = None
    g.dark_at = 0 if i == 0 else (b._dig_at or 0) + 0.5      # dark after every dig
    if stopped:
        break
    b._stay_step(dig, t + i * 5)
    if b._dig_at:
        b._dig_at = t + i * 5
check(f"too dark after every dig: stopped after a few ({stopped})", stopped and "too dark" in stopped[-1])
stopped.clear(); b._dig_dark = 0; b._dig_at = 0
for i in range(5):
    b._stay_sent = None
    g.dark_at = 0
    b._stay_step(dig, t + 100 + i * 5)
check("lit: digs on", not stopped)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
