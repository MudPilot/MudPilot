"""Dan 12-25: Silvermere pier → Island, Beach Landing is one room of river (1/2342) — no raft for it."""
import os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
ok = True
def check(n, c):
    global ok
    print(("PASS " if c else "FAIL ") + n)
    ok = ok and bool(c)
from mudpilot.worlddb import WorldDB
from mudpilot import board_fixes
w = WorldDB(os.path.join(HERE, "mudpilot", "bundled", "Stock.db"))
check("Stock: the docks river room has its raft spell before the fix", (1, 2342) in w.room_spells)
w.route((1, 1813), (1, 1815))                                  # (caches built before the fix)
board_fixes.apply(w)
check("…dropped by the board fix", (1, 2342) not in w.room_spells)
rt = w.route((1, 1813), (1, 1815), have=frozenset())
check(f"pier → beach landing walks straight over ({[e.to for e in rt or []]})",
      rt and [e.to for e in rt] == [(1, 1814), (1, 2342), (1, 1815)])
steps, prev = [], (1, 1813)
for e in rt or []:
    steps.append((prev, e)); prev = e.to
check(f"no raft needed ({w.carry_needs(steps)})", w.carry_needs(steps) == [])
check("the rest of the river still needs one", any(k[0] == 1 and "Silver River" in (w.rooms[k].name or "")
                                                   for k in w.room_spells))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
