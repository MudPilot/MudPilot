"""Dan, 12-24: 'st' read Stealth 0 with a wooden skiff in the pack; he dropped the skiff and MudPilot never sneaked again.
A Stealth read with a boat aboard is the boat's: once the boat's gone, 'st' is read again and sneaking is back on."""
import os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.mkdtemp(), "data"))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
sent = []
s.send = lambda t, *a, **k: sent.append(t)
s.bot.send = lambda t, *a, **k: sent.append(t)
b, g = s.bot, s.state
g.carrying = "icehammer (Two handed), mine pass, wooden skiff, rope and grapple"
g.stealth_max = -999
g._scan_status_lines("Class: Ranger     Level: 30            Stealth:         0")
check(f"Stealth 0 read with the skiff aboard (boat={getattr(g, 'stealth_boat', None)})", g.stealth_read and g.stealth == 0
      and g.stealth_boat)
check(f"not counted as your best Stealth ({getattr(g, 'stealth_max', None)})", getattr(g, "stealth_max", -999) <= -999)
check("with the skiff: no sneaking", b._sneak_hopeless())
g.carrying = "icehammer (Two handed), mine pass, rope and grapple"
b._held_cache = None
sent.clear()
r = b._sneak_hopeless()
check(f"skiff dropped: sneaking again, 'st' read again ({sent})", not r and "st" in sent and not g.stealth_read)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
