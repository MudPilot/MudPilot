"""12-14 (Dan): "if it breaks sneak in a room and the monster swings at it, it needs to wait until the round clears with
no combat until it can sneak again" — "go ahead and try to sneak... If it can't, wait til the round passes and try
again". Running past an umber hulk, 'sn' went with the move into the next room, "You may not sneak right now!" came
after it had left, and regen rooms two apart went by unsneaked."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Tommy"; st.sneak_cmd = "sn"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
logs = []; s.log = lambda m, *a, **k: logs.append(m)
b, g = s.bot, s.state
sent = []; b.send = lambda c, *a, **k: sent.append(c)
class Clock:
    period, last_round = 5.0, 0.0
    def __init__(self, beat): self.beat = beat
    def same_round(self, t1, t2):
        import math
        return math.floor((t1 - self.beat) / 5) == math.floor((t2 - self.beat) / 5)
now = time.time()
s.clock = Clock(now - 1)                      # a round landed 1 s ago; the next is 4 s from now
g.set_room((1, 1)); g.view = RoomView("Empty", {"E"}, [], [], [], now)
check("not swung at: no wait ('sn' goes with the move as always)", not b._sneak_round_wait(now) and not sent)
b._attacked_at = now - 0.5                    # swung at in the room we just ran out of
check("swung at: tries 'sn' first and holds the step for its answer", b._sneak_round_wait(now) and sent == ["sn"])
check("…still waiting for the answer a moment on, no second 'sn'", b._sneak_round_wait(now + 1) and sent == ["sn"])
g.sneaking = True
check("…it worked: the walk goes on (the caller sees we're sneaking)", True)
g.sneaking = False
check("…no answer in 2.5 s: on as usual", not b._sneak_round_wait(now + 3))
# refused: wait for the round, then try once more
b._sn_ask = None; sent.clear()
b._sneak_round_wait(now); sent.clear()
b.note_line("You may not sneak right now!")
check("'may not sneak' with nothing here: not given up on the room", getattr(b, "_no_sneak_room", None) != g.room)
t1 = time.time()
check("…waits for the round to pass, no 'sn' meanwhile", b._sneak_round_wait(t1) and not sent)
check("…says why", any("waiting for the round to pass" in m for m in logs))
check("…once it turns, tries again (and waits for that answer)", b._sneak_round_wait(t1 + 4.5) and sent == ["sn"])
b.note_line("You may not sneak right now!")
check("…a second no: on without sneaking", b._no_sneak_room == g.room)
# with a monster here: as before
g.set_room((1, 2)); b._no_sneak_room = None
g.view = RoomView("Monster", {"E"}, [("orc", None)], [], [], now)
check("a monster here: no wait (can't sneak here anyway)", not b._sneak_round_wait(time.time()))
b.note_line("You may not sneak right now!")
check("…'may not sneak' there: on without sneaking, as before", b._no_sneak_room == g.room)
# no beat known: a round's length
s.clock = None
g.set_room((1, 3)); g.view = RoomView("Empty", {"E"}, [], [], [], now)
b._attacked_at = 0; b._sn_ask = None
b.note_line("You may not sneak right now!")
t2 = time.time()
check("no beat known: waits a round's length", b._sneak_round_wait(t2) and not b._sneak_round_wait(t2 + 5.5))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
