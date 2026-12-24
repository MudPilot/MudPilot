"""Dan, 12-24: every character picks up a black star key, up to 2, unless their own item rule says otherwise."""
import os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", tempfile.mkdtemp(prefix="mudpilot_shiprules_"))
from mudpilot import config, gamerules
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
r = gamerules.eff(st, "item_rules")
check(f"default: black star key get, max 2 ({r})", "black star key: get, max 2" in r)
check("…the loot code reads it as get + max 2", s.bot.item_rule("black star key") == {"get": True, "max": 2})
st.item_rules = ["black star key: max 5"]
r = gamerules.eff(st, "item_rules")
check(f"your own rule wins ({r})", r == ["black star key: max 5"])
st.item_rules = ["black star key: normal"]
check("'normal' takes it away", not any("black star" in x for x in gamerules.eff(st, "item_rules")))
st.item_rules = ["rope and grapple: max 1"]
r = gamerules.eff(st, "item_rules")
check(f"other rules alongside ({r})", "rope and grapple: max 1" in r and "black star key: get, max 2" in r)
check("nothing written to your settings", st.item_rules == ["rope and grapple: max 1"])
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
