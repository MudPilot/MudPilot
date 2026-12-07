"""Dan, 2026-12-07: MegaMUD's Monsters box (Killed, RTK, RTC, Had to run, Health low, Mana low) and its exp rows
('Exp. needed: 53,161,654 (L50)', 'Will level in: +2 in 13-14 hours') on Game Data → Session stats."""
import os, sys, time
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
ss.reset()
t = [1000.0]
def rnd():
    t[0] += 5
    s.clock.last_round = t[0]
    ss._count_rounds()
# fight 1: one round, one kill (a one-shot)
g.in_combat = True; rnd(); ss.on_exp(10)
g.in_combat = False; ss._fight_track(time.time()); ss._fight_track(time.time() + 4)
# fight 2: two monsters, 2 rounds then 1 round
g.in_combat = True; rnd(); rnd(); ss.on_exp(10); rnd(); ss.on_exp(10)
g.in_combat = False; ss._fight_track(time.time() + 10); ss._fight_track(time.time() + 14)
check(f"RTK avg = (1+2+1)/3 ({ss.rtk()})", ss.rtk_n == 3 and abs(ss.rtk() - 4 / 3) < 1e-9)
check(f"RTC avg = (1+3)/2 ({ss.rtc()})", ss.rtc_n == 2 and ss.rtc() == 2.0)
# a re-attack's *Combat Off* / *Engaged* (under 3 s) doesn't split a fight
g.in_combat = True; rnd(); ss.on_exp(10)
g.in_combat = False; ss._fight_track(time.time() + 20)
g.in_combat = True; ss._fight_track(time.time() + 21); rnd(); ss.on_exp(10)
g.in_combat = False; ss._fight_track(time.time() + 30); ss._fight_track(time.time() + 34)
check(f"a quick re-attack stays one fight ({ss.rtc_n} fights)", ss.rtc_n == 3 and ss.rtc_sum == 6)
# lows
g.max_hp, g.hp, g.max_ma, g.ma = 400, 300, 100, 80; ss._low_track()
g.hp, g.ma = 228, 46; ss._low_track()
g.hp, g.ma = 390, 90; ss._low_track()
check(f"health / mana low ({ss.hp_low}, {ss.ma_low})", ss.hp_low == (228, 400) and ss.ma_low == (46, 100))
# runs
s.bot.st.view = None
n0 = ss.runs
try:
    s.bot.flee()
except Exception:
    pass
check(f"a run counts ({ss.runs - n0})", ss.runs == n0 + 1)
# level plan: a class/race the map knows
w = s.world
cls = next(v["Name"] for v in w.classes.values() if v.get("Name"))
race = next(v["Name"] for v in w.races.values() if v.get("Name"))
chart = expcalc.chart_for(w, cls, race)
tot = expcalc._stock_table(60, chart)
g.char_class, g.race, g.level = cls, race, 48
# level 49 already earned (banked): the game says 0 needed
g.exp_total, g.exp_needed, g._exp_since_line = tot[48] + 1000, 0, 0
ss.exp_rate = lambda w=None: 4_031_000
lp = ss.level_plan()
check(f"banked a level: needed to L50, +2 ({lp})", lp and lp[1] == 50 and lp[2] == 2 and lp[0] == tot[49] - tot[48] - 1000
      and abs(lp[3] - lp[0] / 4_031_000 * 3600) < 1)
# not banked: needed to L49, +1, and matches the game's own number
g.exp_total = tot[47] + 5; g.exp_needed = tot[48] - g.exp_total
lp = ss.level_plan()
check(f"normal: L49, +1, same as the game ({lp})", lp and lp[1] == 49 and lp[2] == 1 and lp[0] == g.exp_needed)
# a board whose table isn't the formula's: no guess
g.exp_needed += 10_000_000
check("table doesn't match the game: falls back", ss.level_plan() is None)
# Paradigm: GreaterMUD's formula, with the setting left on stock — Miserable's real 'exp' line (Nekojin Mage L56)
g.char_class, g.race, g.level = "Mage", "Nekojin", 56
g.exp_total, g.exp_needed, g._exp_since_line = 3323566307, 103031678, 0
s.settings.exp_formula = "stock"
lp = ss.level_plan()
check(f"Paradigm (GreaterMUD table, setting stock): matches the game ({lp})", lp and lp[1] == 57 and lp[0] == 103031678)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
