"""(Dan 12-21) All characters window + phone cards: exp to the next level and how long, from status.json."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import overview as ov
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

d = ov.clean({"name": "Tommy", "exp_need": 3530000, "exp_to": 18, "lvl_secs": 4 * 3600, "can_train": 17, "junk": 1})
check(f"fields kept ({d})", d.get("exp_need") == 3530000 and d.get("exp_to") == 18 and "junk" not in d)
check(f"to level: {ov.fmt_to_level(d)}", ov.fmt_to_level(d) == "train 17 · 3.53M to 18")
check(f"eta: {ov.fmt_eta(d['lvl_secs'])}", ov.fmt_eta(d["lvl_secs"]) == "4 h")
check("eta minutes", ov.fmt_eta(25 * 60) == "25 min")
check("eta days", ov.fmt_eta(72 * 3600) == "3 days")
check("no exp read yet: dashes", ov.fmt_to_level({}) == "—" and ov.fmt_eta(None) == "—")
row = {"d": d, "name": "Tommy", "doing": "", "age": 3}
cols = ov.columns(row)
check(f"columns line up with COLS ({len(cols)} vs {len(ov.COLS)})", len(cols) == len(ov.COLS))
i = [c[0] for c in ov.COLS].index("tolvl")
check("To level column holds it", cols[i] == "train 17 · 3.53M to 18" and cols[i + 1] == "4 h")

# the status writer's numbers come from @exp's (remote.level_numbers)
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Tommy"
s = Session(st); s._no_log_file = True
s.state.level, s.state.exp_needed, s.state.exp_line_at, s.state.exp_total = 25, 2000000, 1.0, 9000000
s.stats.exp_rate = lambda *a: 500000.0
lvl, can, to, need, rate = s.remote.level_numbers()
check(f"level_numbers owed ({lvl},{can},{to},{need})", (lvl, can, to, need) == (25, None, 26, 2000000))
f = s.control._overview_fields() if hasattr(s, "control") else None
if f is not None:
    check(f"status fields ({ {k: f.get(k) for k in ('exp_need','exp_to','lvl_secs')} })",
          f.get("exp_need") == 2000000 and f.get("exp_to") == 26 and f.get("lvl_secs") == 4 * 3600)
check(f"@exp text unchanged: {s.remote._level_text()}", s.remote._level_text() == "Level 25, 2.00M to 26 in 4 hours")
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
