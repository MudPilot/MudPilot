"""Dan, 2026-12-09: hunted bosses at the top of the Bosses list; when we last killed or checked on each; a hover with
the last kill times so a missed kill can still be worked out."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

cfg = config.Settings(); cfg.save = lambda: None; cfg.my_name = "Miserable"
s = Session(cfg); s._no_log_file = True
B = s.bosses
B.save = lambda: None
mon = next(m for m in s.world.monsters.values() if m.get("name") == "flesh golem")
num, now = mon["num"], time.time()
r = B.rec(mon)
check("never: —", B.last_contact(num) == (None, "—"))
r["last_kill"] = now - 7200
r["kills"] = [{"t": now - 7200 - 3600 * k, "by": "me"} for k in (2, 1, 0)]
check(f"killed 2 h ago ({B.last_contact(num, now)[1]})", B.last_contact(num, now)[1].endswith("ago: killed"))
r["last_hunt"] = {"t": now - 700, "end": now - 600, "result": "wasn't there (someone got it first?)"}
t, txt = B.last_contact(num, now)
check(f"a hunt checked on it since: that's the latest ({txt})", t == now - 600 and "checked — wasn't there" in txt)
h = B.history_text(num, now)
check(f"hover: the last kills with the gaps, the last hunt, and when it's due ({h!r})",
      "Last kills:" in h and "(+1h" in h and "Last hunt:" in h and "Due back" in h and "\n" in h)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
