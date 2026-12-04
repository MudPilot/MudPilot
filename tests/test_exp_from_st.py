"""Grimor, 2026-12-04: "mudpilot should get exp data automatically as needed, not wait for me to type exp".
Exp needed for the next level comes from 'st' (total exp + level) and the class/race exp chart, with no 'exp' command.
A real 'exp' line at the same level wins; training still waits for a real 'exp' line."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

cfg = config.Settings(); cfg.save = lambda: None; cfg.my_name = "Grimor"; cfg.board = "Paradigm"
s = Session(cfg); s._no_log_file = True
s.log = lambda *a, **k: None
if not s.world.loaded:
    from mudpilot.worlddb import WorldDB
    s.world = WorldDB(os.path.join(config.BUNDLED_DIR, "Paradigm.db"))
st = s.state
sent = []
s.send = lambda c, *a, **k: sent.append(c)

ST = ["     Name: Grimor                         Lives/CP:      9/0",
      "     Race: Dwarf       Exp: 153412          Perception:     54",
      "    Class: Cleric      Level: 7             Stealth:         0"]
for ln in ST:
    st._scan_status_lines(ln)
check("st read: exp and level", st.st_exp == 153412 and st.level == 7)
check("no real exp line yet", not getattr(st, "exp_line_at", 0))
s._exp_from_st() if st.st_exp_new else None
st.st_exp_new = False
# the game's own line for this character: "Exp: 153412 Level: 7 Exp needed for next level: 61661 (215073)"
check(f"exp needed worked out from the chart ({st.exp_needed:,})", st.exp_needed == 61661)
check("training still waits for a real 'exp' line", not getattr(st, "exp_line_at", 0))
s.stats.exp_rate = lambda *a: 100000.0
ttl = s.stats.time_to_level()
check(f"time to level known ({ttl and round(ttl)} s)", ttl and abs(ttl - 61661 / 100000 * 3600) < 1)
check("no 'exp' command sent", "exp" not in sent)

# a real exp line at this level wins over a later 'st'
st._scan_status_lines("Exp: 154267 Level: 7 Exp needed for next level: 60806 (215073) [71%]")
st.st_exp = 999999
s._exp_from_st()
check(f"real exp line at the same level kept ({st.exp_needed:,})", st.exp_needed == 60806)

# after levelling (st shows level 8), st takes over again
for ln in (ST[1].replace("153412", "220000"), ST[2].replace("Level: 7", "Level: 8")):
    st._scan_status_lines(ln)
s._exp_from_st()
from mudpilot.expcalc import chart_for, exp_needed
want = exp_needed(9, chart_for(s.world, "Cleric", "Dwarf")) - 220000
check(f"new level: worked out again ({st.exp_needed:,} = {want:,})", st.exp_needed == want)

# unknown class/race: left alone
st2_need = st.exp_needed
st.race = "Nobody"; cfg.char_race = ""
st.st_exp = 1; st.level = 9
s._exp_from_st()
check("no chart: left as it was", st.exp_needed == st2_need)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
