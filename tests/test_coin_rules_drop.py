"""Grimor, 2026-12-10 (two reports): "looting silver and dropping it again when set not to loot silver coins" and
"tried to drop more silver coins than holding".
1. The drop line's 'silver' ("1 silver drops to the ground.") is looked up as 'silver noble' in the coin rules —
   'get' off means no 'get silver'.
2. A coin get/drop not answered yet: 'Drop coins I've stopped collecting' waits for it instead of dropping a count
   that's already out of date ('drop 7' with 4 left)."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

cfg = config.Settings(); cfg.save = lambda: None; cfg.my_name = "Grimor"
cfg.cash_rules = {"copper farthing": {"get": False, "skip_at": 3}, "silver noble": {"get": False, "skip_at": 10},
                  "gold crown": {"get": True, "skip_at": 0}, "platinum piece": {"get": True, "skip_at": 0},
                  "runic coin": {"get": True, "skip_at": 0}}
cfg.drop_unwanted_coins = True
cfg.loot_cash = True
s = Session(cfg); s._no_log_file = True
b, g = s.bot, s.state
sent = []
s.send = lambda c, *a, **k: sent.append(c)
g.set_room((6, 924)); g.level, g.enc = 21, None

# 1. silver the rules say not to get
b.note_line("1 silver drops to the ground.")
check(f"silver noble 'get' off: no 'get silver' ({sent})", not any("silver" in c for c in sent))
sent.clear(); b.note_line("3 gold drop to the ground.")
check(f"gold still grabbed at once, by its full name ({sent})", sent == ["g gold crown"])
cfg.cash_rules["silver noble"]["get"] = True; cfg.cash_rules["silver noble"]["skip_at"] = 0
sent.clear(); b._cool.pop("fast_coin_silver", None); b.note_line("1 silver drops to the ground.")
check(f"silver wanted: 'get silver' ({sent})", sent == ["get silver"])
cfg.cash_rules["silver noble"] = {"get": False, "skip_at": 10}

# 2. stale count: 7 picked up, 'drop 3' sent but not answered yet
g._scan_status_lines("You picked up 7 silver nobles")
sent.clear(); b.send("drop 3 silver nobles")
sent.clear(); b._cool.pop("dropcoin_silver noble", None)
b.x.drop_unwanted()
check(f"drop still unanswered: no 'drop 7' ({sent})", not sent)
g._scan_status_lines("You dropped 3 silver nobles")
b.x.drop_unwanted()
check(f"answered: drops the 4 left ({sent})", sent == ["drop 4 silver nobles"])
# an unanswered command doesn't block forever
g._scan_status_lines("You dropped 4 silver nobles")
g._scan_status_lines("You picked up 2 silver nobles")
b._cool.pop("dropcoin_silver noble", None)
sent.clear(); b._coin_cmd_at = time.time() - 9
b.x.drop_unwanted()
check(f"after 8 s it goes ahead ({sent})", sent == ["drop 2 silver nobles"])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
