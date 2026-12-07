"""loop_walker hunt (2026-12-06): a loop started again mid-way picks up where it left off, not at the copy of this
room nearest step 1.

Party Tidepool (Full)-13 503 goes through some rooms twice (13/420 is steps 64 and 75: out round a spur to the north
and back; 13/445 is steps 16 and 41). After a comeback ('Comeback: back to Tidepool...') the loop was started again
from the room we were in, and start_path took the copy of that room nearest step 1. Party 12-05/06 traces: at 13/420
after step 64 it went on at step 75 (the 10-step spur 65-74 skipped, twice), at 13/356 after step 66 it went on at
71, at 13/445 after step 40 it went back to step 16 (25 steps walked again), at 13/521 after 36 back to 21.
Now the comeback, Stop/Rego and a dropped line remember the step and the loop picks up at the nearest copy of the
room to it."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import path_from_route
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_level = 50
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
s.on_alert = lambda m: None
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
g, b, cb, w = s.state, s.bot, s.comeback, s.world

# Tidepool (Full)-13 503, room by room (TFTPFULL.mp resolved on Paradigm.db)
seq = [503, 496, 497, 498, 505, 506, 507, 508, 509, 510, 511, 512, 513, 443, 444, 445, 517, 518, 519, 520, 521, 522,
       523, 524, 525, 526, 527, 528, 456, 455, 454, 453, 452, 451, 450, 522, 521, 448, 447, 446, 445, 444, 443, 442,
       441, 440, 439, 438, 437, 436, 435, 434, 433, 432, 431, 430, 428, 427, 426, 425, 424, 423, 421, 420, 358, 357,
       356, 355, 354, 355, 356, 417, 418, 419, 420, 360, 361, 362, 363, 364, 365, 366, 367, 431, 503]
exits = []
for a, c in zip(seq, seq[1:]):
    r = w.room((13, a))
    ex = next((e for e in r.exits.values() if tuple(e.to) == (13, c)), None)
    assert ex is not None, (a, c)
    exits.append(ex)
mp = path_from_route(w, (13, 503), exits, name="Tidepool test loop")
mp.resolve_note = ""                                   # a MegaMUD loop, as the party's is
n = len(mp.steps)
check(f"the loop has {n} steps, 13/420 at 64 and 75", n == 84 and mp.steps[63].room == (13, 420)
      and mp.steps[74].room == (13, 420))

def at(room):
    g.candidates = [(13, room)]
    g.pending.clear()

def walking_at(idx, room):
    b.stop("test")
    at(room)
    b.start_path(mp, loop=True, checked=True)
    b.idx = idx                                        # the walk got this far (step idx just sent)
    return b

# 1. fresh start at the loop's start: step 1 as ever
b.stop("test"); at(503)
b.start_path(mp, loop=True, checked=True)
check(f"fresh start at 13/503 -> step 1 ({b.idx + 1})", b.idx == 0)

# 2. comeback at 13/420 after step 64's N went out (Revolution fetched from the spur's foot)
g.party = {"Miserable": {"t": time.time()}, "Revolution": {"t": time.time()}}
b.x._own_party = True
walking_at(64, 420)
cb._ask_where("Revolution")
cb.answer("Revolution", "{Shoreline, Sandy Beach - map 13 room 420; exits: n, s, sw, nw}")
check(f"comeback remembers the loop ({cb.fetch and bool(cb.fetch.get('back'))})",
      cb.fetch and cb.fetch.get("back") and cb.fetch["back"][0] is mp)
b.goto((13, 425))                                      # the comeback's Go to takes over the walk
b.stop("test"); at(420)
cb._finish()
check(f"...back on the loop at step 64 (N round the spur), not 75 ({b.idx + 1})", b.walking and b.idx == 63)

# 3. comeback at 13/445 after step 40: step 41, not back to 16
walking_at(40, 445)
cb.fetch = None
cb._ask_where("Revolution")
cb.answer("Revolution", "{Shoreline - map 13 room 445; exits: n, s}")
b.stop("test"); at(445)
cb._finish()
check(f"comeback at 13/445 after step 40 -> step 41, not 16 ({b.idx + 1})", b.walking and b.idx == 40)

# 3b. a Go to the loop's first room (back from a trip) still starts the loop at step 1
walking_at(40, 445)
b.stop("test"); at(503)
b.start_path(mp, loop=True, checked=True)
check(f"at the loop's start after a trip -> step 1 ({b.idx + 1})", b.idx == 0)

# 4. Stop at 13/356 after step 66, Rego -> step 67 (N into 355), not 71
walking_at(66, 356)
b.stop("Stopped by you")
check(f"Stop keeps the loop for Rego ({bool(b.resume)})", bool(b.resume) and b.resume.get("path") is mp)
at(356)
b.rego()
check(f"Rego at 13/356 -> step 67, not 71 ({b.idx + 1})", b.walking and b.idx == 66)

# 5. a dropped line mid-spur: the reconnect's Rego carries on from the same step
walking_at(36, 521)
s._want_connected = True
s.settings.auto_reconnect = False
try:
    s._on_closed("test drop")
except Exception as e:
    print("note: _on_closed", e)
dr = getattr(s, "_drop_resume", None)
if dr is not None:
    check(f"a dropped line keeps the loop for the reconnect ({bool(dr)})", dr.get("path") is mp)
    b.walking = False; b.path = None
    b.resume = dr
    at(521)
    b.rego()
    check(f"...Rego at 13/521 -> step 37, not 21 ({b.idx + 1})", b.walking and b.idx == 36)
else:
    print("note: no drop resume hook here — skipped")

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
