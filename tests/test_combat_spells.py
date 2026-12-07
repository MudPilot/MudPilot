"""Bug hunt 2026-12-06, combat_spells: (1) Paradigm's own cast lines for comet / chain lightning / hellstorm / death
touch say whose damage follows, so a comet that's landing isn't re-sent every 9.9 s mid-fight; (2) the round clock
re-anchors on every round, so Paradigm's ~5.06 s rounds don't drift the prediction until it's 0.8 s off."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
from mudpilot.combatclock import CombatClock
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
sent = []
s.telnet = Tel(); s._entered = True
b, g, t = s.bot, s.state, s.spelltune
g.party = {"Miserable": {}, "Buddy": {}}

# ---- 1. whose damage (real lines, Miserable's traces 12-05)
cases = [("You move your hands about in an intricate pattern!", "A blazing comet strikes scorpion crab for 295 damage!"),
         ("You move your hands in a mystical pattern!", "Blue lightning streaks out and sears ironshell crab for 211 damage!"),
         ("You scatter some ashes in a sweeping motion!",
          "A hellish storm of fire and brimstone scorches ironshell crab for 436 damage!"),
         ("You reach out and touch scorpion crab!", "Dark energy drains scorpion crab of life for 120 damage!")]
for cast, dmg in cases:
    b._last_hit_at = 0
    t._fight = None
    b._cast_target = "scorpion crab"
    s._line([(cast, Style())])
    s._line([(dmg, Style())])
    f = t._fight
    check(f"'{cast[:40]}' → the damage is ours ({f and f['dmg']})",
          f and list(f["dmg"]) == ["miserable"] and time.time() - b._last_hit_at < 2)
b._last_hit_at = 0
t._fight = None
s._line([("Buddy moves to attack scorpion crab.", Style())])
s._line([("A blazing comet strikes scorpion crab for 200 damage!", Style())])
check("'Buddy moves to attack' doesn't make Buddy the caster", not (t._fight and t._fight["dmg"].get("buddy")))

# ---- 1b. a landing comet isn't re-sent (PVE 12-05 01:45:28: cast, hit 4.9 s later, re-sent 9.9 s after the cast)
sp = s.spellbook.find("come")
crab = {"num": 1, "name": "scorpion crab", "exp": 500, "hp": 50, "align": 2, "type": 0}
g.view = RoomView("Shoreline, Sandy Beach", {"west"}, monsters=[("scorpion crab", crab)], t=time.time())
g.in_combat = True
st.spell_round_secs = 4.5
b.send = lambda c, *a, **k: sent.append(c)
b._last_spell, b._cast_target, b._cast_area = sp["Number"], "scorpion crab", False
b._cast_sent_at = time.time() - 10.0
b._cool["cast"] = 0
b._last_hit_at = 0
s._line([("You move your hands about in an intricate pattern!", Style())])
s._line([("A blazing comet strikes scorpion crab for 128 damage!", Style())])
sent.clear()
b._cast_pick(sp, 606, 0.88, "your attack spell", ("scorpion crab", crab), crab, "scorpion crab", 1)
check(f"comet landed last round: not re-sent 10 s after the cast ({sent})", not sent)
b._last_hit_at = time.time() - 12
b._cast_sent_at = time.time() - 12
b._cool["cast"] = 0
sent.clear()
b._cast_pick(sp, 606, 0.88, "your attack spell", ("scorpion crab", crab), crab, "scorpion crab", 1)
check(f"…but nothing of ours for 12 s: re-sent ({sent})", sent == ["come scorpion crab"])

# ---- 2. round clock: Paradigm's beat (rounds 5.06 s apart, every 16th ~1 s early), and a fight that starts off the
#         phase carried from the last one (by less than the old 0.8 s re-sync)
c = CombatClock(None)
T = 2_000_000.0
times, x = [], T
for i in range(40):
    times.append(x)
    x += 4.04 if i % 16 == 15 else 5.06
for tt in times:
    c.feed("The scorpion crab lunges at you!", tt)
gap = 300.0                                         # five quiet minutes
carried = c.left(times[-1] + gap)[0]                # the beat the clock carries across them
start = times[-1] + gap + carried + 0.5             # the next fight's rounds land 0.5 s after it
errs = []
for i in range(8):
    tt = start + i * 5.06
    if i:
        rem, _ = c.left(tt - 0.001)
        errs.append(min(rem, c.period - rem))
    c.feed("The ironshell crab lunges at you!", tt)
bad = sum(1 for e in errs if e > 0.15)
check(f"a fight 0.5 s off the carried beat: rounds predicted within 0.15 s ({bad} of {len(errs)} off, worst "
      f"{max(errs):.2f} s)", bad == 0)
check("left() still known after a quiet spell", c.left(start + 600) is not None)
# ---- 3. one spell a round when the beat isn't known (party 12-05, held in the Negative Power Plane for hours: flux
#         rerolls 4.05 s apart — 'You have already cast a spell this round!' 45 times)
real_time = time.time
now = [real_time()]
time.time = lambda: now[0]
s.clock.last_round, s.clock.anchor, s.clock.learned, s.clock.period = now[0] - 3600, now[0] - 3600, True, 5.06
st.spell_round_secs = 4.5
b._last_spell_at = now[0]
now[0] += 4.1
check("no fight for an hour: a 2nd spell 4.1 s after the 1st waits (a round is 5.06 s)", not b.may_cast())
now[0] += 1.1
check("…and goes a whole round after it", b.may_cast())
T2 = now[0]
s.clock.last_round = s.clock.anchor = T2 - 0.3            # a round just landed (fighting)
b._last_spell_at = T2 - 0.2
now[0] = T2 + 4.1
check("in a fight the beat decides: 4.3 s on is still this round, wait", not b.may_cast())
now[0] = T2 + 4.9
check("…past the beat: go", b.may_cast())
time.time = real_time
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
