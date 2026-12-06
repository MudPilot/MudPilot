"""Spell round clock (Dan, 2026-12-05): spell rounds (3 s) are separate from combat rounds (5 s) — a second countdown
bar. Learned from wear-off lines; replaying Miserable's 12-05 trace put 270 wear-offs a median 0.25 s off its beat."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot.spellclock import SpellClock
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


T0 = 1796500000.4            # beat: rounds at T0 + 3n
c = SpellClock(None)
check("nothing seen: no bar", c.left(T0) is None)
c.feed("The mana flux dissipates rapidly.", now=T0 + 0.2)
check("one wear-off: not sure yet", c.left(T0 + 1) is None)
c.feed("[HP=789/MA=502]:The effects of blur wear off.", now=T0 + 30.1)
r = c.left(T0 + 31.0)
check(f"two agree: counting down ({r})", r and abs(r[0] - 2.0) < 0.3 and 0 < r[1] <= 1)
c.feed("[HP=789/MA=502]:The effects of blur wear off.", now=T0 + 30.3)
check("same round twice: counted once", len(c.events) == 2)
for x in ("Revolution is no longer following you.", "Bob telepaths: the blur wears off", "The elemental dissipates as water crashes to the ground",
          "You attack the orc!", "Revolution moves to attack the orc."):
    n = len(c.events); c.feed(x, now=T0 + 60.5)
    check(f"not a wear-off: '{x[:40]}'", len(c.events) == n)
# server restarted: beat moves by 1.5 s; three wear-offs on the new beat take over
for k in (100, 130, 160):
    c.feed("The effects of fear wear off!", now=T0 + 1.5 + 3 * k)
r = c.left(T0 + 1.5 + 3 * 170 + 1.0)
check(f"new beat taken after three ({r})", r and abs(r[0] - 2.0) < 0.3)
# a bless's own end text (off_msg) / Messages end rule
c2 = SpellClock(None)
c2.note(T0 + 3.1); c2.note(T0 + 9.0)
r = c2.left(T0 + 10.0)
check(f"note() from bless/Messages end lines works ({r})", r and abs(r[0] - 2.0) < 0.3)
check("stale after hours: no bar", c2.left(T0 + 4 * 3600) is None)
# wired into the session
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None
s = Session(st); s._no_log_file = True
check("session has a spell clock", hasattr(s, "spellclock") and s.spellclock.path is None)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
