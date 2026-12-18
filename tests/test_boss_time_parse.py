"""Dan, 12-17: 'can i set it for 1.25h ago? or do i need to do 75m?' — '1.25h' was read as 25 hours."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot.bosses import _parse_hm
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
for txt, want in [("1.25h", 4500), ("1.25h ago", 4500), ("75m", 4500), ("1h 15m", 4500), ("1:15", 4500),
                  (".5h", 1800), ("0.5h", 1800), ("2d 3h", 183600), ("now", 0), ("90", 5400), ("1.5d", 129600),
                  ("2h 15m.", 8100)]:
    got = _parse_hm(txt)
    check(f"{txt!r} → {got} (want {want})", got is not None and abs(got - want) < 1)
check("'abc' → None", _parse_hm("abc") is None)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
