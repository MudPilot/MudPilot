"""(Dan 12-21) Bosses tab: Remove (button or right-click) keeps a boss off the list — a later kill doesn't put it
back; its kill history stays; search + Add brings it back."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.worlddb import WorldDB
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None
s = Session(st); s._no_log_file = True
s.world = WorldDB(os.path.join(HERE, "mudpilot", "bundled", "Stock.db"))
b = s.bosses
b.save = lambda: None
mon = s.world.monsters[178]
b.record_kill(mon, by="marked")
check("killed boss is listed", mon in b.tracked())
b.rec(mon)["hunt"] = True
b.forget(178)
check("removed: off the list", mon not in b.tracked())
check("removed: hunt off, history kept", not b.data["178"].get("hunt") and b.data["178"].get("last_kill"))
b.record_kill(mon, by="marked")
check("killed again: stays off", mon not in b.tracked())
b.track(mon)
check("search + Add brings it back", mon in b.tracked())
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
