"""Qzyphus 12-11 (0.8.227.90): 'Exp: 1316659610 Level: 47 Exp needed for next level: 0 (1094025463) [120%]' — the
Session stats said 17.8M to L49 (the stock table) while the game's table has L49 at 1236248773, already earned.
With 0 needed both tables say 'ready to train'; the '(1094025463)' (next level's total) picks the right one."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
ss, g = s.stats, s.state
s.bot.log = lambda *a, **k: None
ss.exp_rate = lambda w=None: 1_000_000
s.settings.exp_formula = "stock"
g.char_class, g.race = "Missionary", "Nekojin"
g._scan_status_lines("Exp: 1316659610 Level: 47 Exp needed for next level: 0 (1094025463) [120%]")
check(f"line read ({g.exp_total}, {g.level}, {g.exp_needed}, {g.exp_next_total})",
      (g.exp_total, g.level, g.exp_needed, g.exp_next_total) == (1316659610, 47, 0, 1094025463))
lp = ss.level_plan()
check(f"needed to L50, +3 — the game's table ({lp})", lp and lp[1] == 50 and lp[2] == 3
      and lp[0] == 1384598625 - 1316659610)
# a next-level total neither table has: the old pick (setting's table first) still answers
g.exp_next_total = 1_000_000_007
lp = ss.level_plan()
check(f"unknown next total: still answers ({lp})", lp is not None)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
