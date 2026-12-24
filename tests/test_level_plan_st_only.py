"""Qzyphus 12-24 (0.8.310): the Session stats' "L.. ready to train" showed the wrong level once 2-3 levels were banked,
until 'exp' was typed. With no 'exp' line yet, 'st' fills the numbers (session._exp_from_st, GreaterMUD's table on
Paradigm) but level_plan picked the stock table first (the setting says stock) because, at 0 still to earn, both tables
say 'ready'. It now starts from the same table pick as _exp_from_st / training (expcalc.greatermud_for)."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, expcalc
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
s.settings.board = "Paradigm"
g.char_class, g.race = "Missionary", "Nekojin"
g.level = 52
chart = expcalc.chart_for(s.world, "Missionary", "Nekojin")
l55, l56 = expcalc.exp_needed(55, chart, True), expcalc.exp_needed(56, chart, True)
# the report's own numbers: 2,418,755,766 exp at level 52 — GreaterMUD's L55 (2,418,348,942) earned, stock's L55 not
g.st_exp, g.exp_line_at, g.exp_next_total = 2418755766, 0, 0
s._exp_from_st()
check(f"st fills total/needed ({g.exp_total}, {g.exp_needed})", (g.exp_total, g.exp_needed) == (2418755766, 0))
lp = ss.level_plan()
check(f"st only: needed to L56, +4, L55 ready ({lp})", lp and lp[1] == 56 and lp[2] == 4 and lp[0] == l56 - 2418755766)
# same numbers once 'exp' is typed: the same answer
g._scan_status_lines("Exp: 2418755766 Level: 52 Exp needed for next level: 0 (1945261376) [124%]")
lp2 = ss.level_plan()
check(f"after 'exp': same answer ({lp2})", lp2 and lp2[:3] == lp[:3])
# kills since the line still count on
g._exp_since_line = l56 - 2418755766 + 10
lp3 = ss.level_plan()
check(f"kills since: now L56 ready, on to L57 ({lp3})", lp3 and lp3[1] == 57 and lp3[2] == 5)
# a non-Paradigm board with the stock setting keeps the stock table
s.settings.board, g._exp_since_line = "Main", 0
g.exp_line_at, g.exp_next_total, g._exp_line_level = 0, 0, None
s._exp_from_st()
lp4 = ss.level_plan()
check(f"stock board: stock table ({lp4})", lp4 and lp4[1] == 55 and lp4[2] == 3)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
