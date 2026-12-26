"""Dan 12-25, 3rd good: Tommy at GoodQuest 14 — "MME has no step … at 14". MME's death spell is spelled 'gulguthra death'
(the monster is Gulgulthra) and it casts 'gulguthra portal', which moves 14 → 15. Near-miss names and chained death
spells now find the monster."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot.worlddb import WorldDB
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
w = WorldDB(os.path.join(here, "mudpilot", "bundled", "Stock.db"))
st = [s for s in w.quest_steps.get(126) or [] if s["value"] == 15]
check(f"GoodQuest 14 → 15 = kill Gulgulthra ({[s['how'] for s in st]})", any(s.get("kill") == 463 for s in st))
check("'gulguthra death' is Gulgulthra's", (w._spell_monster(560) or {}).get("name") == "Gulgulthra")
check("'pharaoh death' still Pharaoh Rastep", any((w._spell_monster(n) or {}).get("name") == "Pharaoh Rastep"
                                                  for n, sp in w.spells.items() if sp.get("Name") == "pharaoh death"))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
