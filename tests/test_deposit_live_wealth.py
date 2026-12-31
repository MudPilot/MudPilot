"""Report 2026-12-29: auto-deposit at 6,000 copper never went to the bank — it read only the 'Wealth:' line from
the last 'i', and after a fresh login nothing sent 'i' again, so the coins picked up on the loop never counted.
Coins picked up / dropped since that 'Wealth:' count now."""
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
s = Session(cfg, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
g = s.state
line = lambda t: g.feed_line([(t, None)])
check("never read: wealth_now is None", g.wealth_now() is None)
line("You are carrying 20 silver nobles, 300 copper farthings, club (Weapon Hand)")
line("Wealth: 500 copper farthings")
line("Encumbrance: 900/4800 - Light [18%]")
check(f"after 'i': {g.wealth_now()}", g.wealth_now() == 500)
line("You picked up 500 silver nobles.")
line("You picked up 2 gold crowns.")
check(f"pickups count: {g.wealth_now()} (500 + 5000 + 200)", g.wealth_now() == 5700)
line("You dropped 100 copper farthings.")
check(f"drops count: {g.wealth_now()}", g.wealth_now() == 5600)

cfg.auto_deposit_on, cfg.deposit_at_copper, cfg.bank_room = True, 6000, "1/297"
cfg.auto_sell_on = cfg.auto_buy_on = False
check("5,600 carried: no deposit trip yet", s.trips.next_trip() is None)
line("You picked up 61 silver nobles.")
t = s.trips.next_trip()
check(f"6,210 carried (stale 'Wealth:' 500): deposit trip due ({t})",
      t is not None and t[0] == "deposit" and t[2] == ["deposit 6210"])
line("Wealth: 6210 copper farthings")
check(f"a fresh 'Wealth:' resets the count: {g.wealth_now()}", g.wealth_now() == 6210 and g.wealth_change == 0)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
