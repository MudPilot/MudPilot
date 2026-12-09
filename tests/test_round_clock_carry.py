"""Dan, 2026-12-09: "I spammed illu and it didn't go off well after the timer cycled back to full." Paradigm's rounds
come ~5.06 s apart with every ~16th ~1 s early (a 5.000 s beat); the clock threw the early ones out, learned ~5.04,
and two minutes after a fight the bar was ~1.5-2 s off. Now: the early ones count, and between fights the beat is
fitted over the last half hour of rounds."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot.combatclock import CombatClock
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

c = CombatClock(None)
t = 1000.0
rounds = []
for n in range(240):          # 20 minutes of fighting: rounds 5.064 s apart, each 16th lands ~1 s early
    k, r = divmod(n, 16)
    tt = 1000.0 + n * 5.0 + 0.064 * r        # 15 gaps of 5.064 s, then one of 4.04 s (the early round)
    rounds.append(tt)
    c.feed("The orc swings at you, but misses!", tt)
    c.feed("Your blades slash orc for 8 damage!", tt + 0.3)
check(f"length learned close to 5.000 ({c.period:.4f})", abs(c.period - 5.0) < 0.02)
last = rounds[-1]
for quiet in (30, 120, 360):
    now = last + quiet + 0.01
    true_next = 1000.0 + (int((now - 1000.0) / 5.0) + 1) * 5.0 + 0.48   # the beat (mean of a 16-round cycle's offsets)
    rem = c.left(now)[0]
    err = abs(((now + rem) - true_next + 2.5) % 5.0 - 2.5)
    check(f"{quiet} s after the fight: next round within 0.6 s of the beat (off {err:.2f} s)", err < 0.6)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
