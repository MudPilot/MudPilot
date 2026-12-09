"""Dan, 2026-12-09: "Doesn't look like I have an option to only cast if above 80% mana" — a healer (Dimebag) blew all
his mana on harm/agony instead of keeping it for heals. 'Only cast attack spells above N% mana'."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

cfg = config.Settings(); cfg.save = lambda: None
s = Session(cfg); s._no_log_file = True
b, g = s.bot, s.state
g.max_ma, g.ma = 50, 50
check("off by default (points box only)", cfg.spell_mana_reserve_pct == 0 and b._spell_reserve() == 0)
cfg.spell_mana_reserve_pct = 80
check(f"80% of 50 mana = 40 kept back ({b._spell_reserve()})", b._spell_reserve() == 40)
cfg.spell_mana_reserve = 45
check("both set: the one that keeps more wins", b._spell_reserve() == 45)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
