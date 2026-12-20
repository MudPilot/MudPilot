"""12-19 (the plain game's map): the pack lists a two-hander as "blades of balance (Two handed)" — no hyphen — and
wielded() didn't count it: every fang on the floor was "Upgrade here: red fang (Weapon) — damage/round +21 (nothing
wielded)", and anything that puts the weapon back after a swap (item spells, a bless's item, the weapon-taken-off
check) saw an empty hand."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot.gamestate import wielded
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
inv = ("4 platinum pieces, phoenix feather (Neck), wyvernhide helm (Head), emerald emblem (Worn), "
       "blades of balance (Two handed), icy scroll, emerald-hilted rapier, white fang")
check(f"'(Two handed)' is in hand ({wielded(inv)!r})", wielded(inv) == "blades of balance")
for tag in ("Weapon Hand", "Wielded", "Two-Handed", "Two Hands"):
    check(f"'({tag})' still in hand", wielded(f"rope, vortex staff ({tag})") == "vortex staff")
check("nothing in hand: nothing", wielded("rope, phoenix feather (Neck)") == "")
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
