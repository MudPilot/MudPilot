"""Grimor, 2026-12-09: "pick up gold after combat is too slow - loses to megamud". Dan: "if mudpilot sees gold hit
the ground g g will grab it all". The drop line itself sends the get — no waiting for the look."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

cfg = config.Settings(); cfg.save = lambda: None; cfg.my_name = "Grimor"
s = Session(cfg); s._no_log_file = True
b, g = s.bot, s.state
sent = []
b.send = lambda c, *a, **k: sent.append(c)
g.set_room((1, 866)); g.level, g.enc = 30, None
cfg.loot_cash = True
b.note_line("[HP=198/198,MA=94/94]: 1 gold drops to the ground.")
check(f"gold hits the ground: 'g gold crown' at once — never 'g g', which takes trash ({sent})", sent == ["g gold crown"])
sent.clear(); b.note_line("1 gold drops to the ground.")
check("…not twice in the same second", sent == [])
sent.clear(); cfg.loot_cash = False; b._ready = {}
b.__dict__.get("_ready_at", {}).clear() if isinstance(b.__dict__.get("_ready_at"), dict) else None
b.note_line("5 gold drops to the ground.")
check("cash pickup off: nothing", sent == [])
cfg.loot_cash = True
sent.clear(); b.note_line("Bob says: 9 gold drops to the ground.")
check("someone saying it doesn't count", sent == [])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
