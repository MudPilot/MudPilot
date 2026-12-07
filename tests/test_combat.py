"""Combat bug hunt 2026-11-29: (1) mid-fight blesses wait for the round that's due to actually land; (2) a swing as we
step out of a room isn't answered with an attack in the room we're leaving; (3) the stall watchdog counts the attack
we just sent."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
b, g, clock = s.bot, s.state, s.clock
real_time = time.time
now = [real_time()]
time.time = lambda: now[0]

# ---- 1. the round beat
T = now[0]
clock.period, clock.learned, clock.anchor = 5.0, True, T
clock.last_round = clock.last_line = T
now[0] = T + 5.05
check("predicted beat just passed, round not in yet: no bless", not b.just_after_round())
check("…and no heal window either", not b.early_in_round())
clock.feed("The scorpion crab lunges at you!", now=T + 5.2)
clock.anchor = T                                 # (12-06: every round re-anchors — keep the beat at T + n × 5 below)
now[0] = T + 5.4
check("the round landed: bless ok", b.just_after_round())
check("…heal window open", b.early_in_round())
now[0] = T + 8.5
check("last 1.6 s before the next round: no bless (late-cast guard)", not b.just_after_round())
now[0] = T + 11.05
clock.last_round = T + 9.8                       # (the round came a little early, inside RESYNC)
check("round landed just before the beat: bless ok", b.just_after_round())
clock.last_round = T + 5.2
now[0] = T + 10.5
check("a beat where nothing lands: waits…", not b.just_after_round())
now[0] = T + 11.1
check("…then goes 1 s into the round", b.just_after_round())
time.time = real_time

# ---- 2. leaving the room
sent = []
s.send = lambda c, *a, **k: sent.append(c)
b.send = lambda c, *a, **k: sent.append(c)
b.x.send = lambda c, *a, **k: sent.append(c)
crab = {"num": 1, "name": "ironshell crab", "exp": 500, "hp": 50, "align": 2, "type": 0}
st.min_mobs = 3
st.defend_out_of_range = True
st.auto_combat = True
b.paused = False
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = Tel(); s._entered = True
calls = []
b.attackable = lambda *a, **k: [("ironshell crab", crab)]
b.x.rank_tick = lambda *a, **k: False
b.party_tick = lambda *a, **k: False
b.fight = lambda mobs: calls.append(list(mobs)) or True
b._entry_attack = lambda *a: (calls.append("entry") or True) if a[0] else False
room = g.candidates[:] if g.candidates else []
g.view = RoomView("Rugged Shoreline", {"west"}, monsters=[("ironshell crab", crab)], t=time.time())
g.need_refresh = False
g.in_combat = False
g.pending.clear()
g.note_command("w")
b._attacked_at = time.time()
b.status = ""
try:
    b.tick()
except Exception as e:
    print("tick raised", repr(e))
check(f"step in flight, crab swings: no attack in the old room ({calls}, {b.status})", not calls)
check("status says why", "Moving on" in (b.status or ""))
g.pending.clear()
g.view = RoomView("Shoreline, Sandy Beach", {"east"}, monsters=[("ironshell crab", crab)], t=time.time())
b._attacked_at = time.time()
try:
    b.tick()
except Exception as e:
    print("tick raised", repr(e))
check(f"it followed us in: fought in the new room ({calls}, {b.status})", bool(calls))

# ---- 3. stall watchdog
logs = []
b.log = lambda m, *a, **k: logs.append(m)
t = real_time()
g.in_combat = True
b._attacked_at = t
b._own_attack_at = t - 30
b._cast_sent_at = t - 30
b._area_armed = 0
b._last_hit_at = t - 30
b._attack_sent_at = t - 1
b._attack_cmd = ("smash big feral ogre", t - 1)
b._cool["cast"] = 123
b._stall_check(t)
check(f"melee attack sent 1 s ago: no stall ({logs})", not logs and b._cool["cast"] == 123)
b._attack_sent_at = 0
b._attack_cmd = ("hsto", t - 1)
b._stall_check(t)
check(f"area cast sent 1 s ago (armed flag zeroed by a laggy *Combat Off*): no stall ({logs})", not logs)
b._attack_cmd = ("smash big feral ogre", t - 10)
b._stall_check(t)
check(f"attack 10 s old, still being hit: watchdog fires ({logs})", logs and b._cool["cast"] == 0)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
