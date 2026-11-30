"""Settings save: a file another program holds for a moment ("[WinError 5] Access is denied" on the swap) is retried,
not lost; one that stays locked still fails (and save_quietly logs it). Revolution's box 11-28/29, tracebacks hunt 11-30."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

d = tempfile.mkdtemp()
p = os.path.join(d, "Miserable.json")
with open(p, "w", encoding="utf-8") as f:
    f.write("old")
real = os.replace
fails = {"n": 2}
def flaky(a, b):
    if fails["n"] > 0:
        fails["n"] -= 1
        raise PermissionError(5, "Access is denied", b)
    return real(a, b)
config.os.replace = flaky
try:
    t0 = time.time()
    config._write_safely(p, "new")
    check(f"locked twice, then saved ({time.time() - t0:.2f} s)", open(p, encoding="utf-8").read() == "new")
    check("no .tmp left behind", not os.path.exists(p + ".tmp"))
    fails["n"] = 99
    try:
        config._write_safely(p, "newer")
        check("stays locked: raises", False)
    except PermissionError:
        check("stays locked: still raises (save_quietly logs it)", True)
    check("…old content kept", open(p, encoding="utf-8").read() == "new")
    check("…gives up quickly (< 1 s)", time.time() - t0 < 1.5)
finally:
    config.os.replace = real
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
