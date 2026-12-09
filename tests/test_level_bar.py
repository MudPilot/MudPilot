"""Dan, 2026-12-09: the bottom bar shows exp still needed for the next level, short ('350k', '2.4m'), and about how
many hours that is at the current rate."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot.stats import level_text, short_exp, short_hours
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
check("350k", short_exp(350_000) == "350k")
check("2.4m", short_exp(2_412_345) == "2.4m")
check("9.5k", short_exp(9_500) == "9.5k")
check("12m", short_exp(12_000_000) == "12m")
check("850", short_exp(850) == "850")
check("3.2h", short_hours(3.2 * 3600) == "3.2h")
check("25m", short_hours(1500) == "25m")
check("40h", short_hours(40 * 3600) == "40h")
check("full text", level_text(350_000, 0, 3.2 * 3600) == "350k to lvl · 3.2h")
check("exp gained since the 'exp' answer comes off", level_text(2_412_345, 12_345, None) == "2.4m to lvl")
check("not known yet: blank", level_text(0, 0, None) == "")
check("enough: ready to train", level_text(1000, 1000, 10) == "Ready to train!")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
