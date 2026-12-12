"""12-12 report side note: MON_HIT_RE only took the adverb before the verb ("savagely rips you"); "The large dire wolf
rips you savagely for 3 damage!" wasn't counted as damage taken. Both orders now, old matches unchanged."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot.combatlog import MON_HIT_RE, MON_SPELL_RE
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


cases = [
    ("The large dire wolf rips you savagely for 3 damage!", "large dire wolf", "3"),
    ("The large dire wolf savagely rips you for 3 damage!", "large dire wolf", "3"),
    ("The orc smashes you for 120 damage!", "orc", "120"),
    ("The guardsman lunges at you with his halberd for 12 damage!", "guardsman", "12"),
    ("A giant bat bites you viciously for 7 damage!", "giant bat", "7"),
    ("The cave bear claws you savagely with its paw for 15 damage!", "cave bear", "15"),
]
for line, who, dmg in cases:
    m = MON_HIT_RE.match(line)
    check(f"{line!r} → {m and (m.group(1), m.group(2))}", m and m.group(1) == who and m.group(2) == dmg)
check("a monster's spell still goes to MON_SPELL_RE",
      MON_SPELL_RE.match("The dark priest casts a lightning bolt at you for 20 damage!") is not None)
check("not our own hit", MON_HIT_RE.match("You slash the orc for 20 damage!") is None)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
