"""Dan 12-25: "The moat in Dark-Elf City should just run or sneak past everything … that area shouldn't be a fight area
unless you're looping." Black Moat rooms count as deadly on a trip: no fighting (even at low HP), no stopping."""
import os, sys
from types import SimpleNamespace
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
from mudpilot.automation import Automation
b = Automation.__new__(Automation)
view = SimpleNamespace(name="Black Moat")
st = SimpleNamespace(view=view, view_seq=1, max_hp=393, hp=150, party={}, hp_pct=lambda: 38)
cfg = SimpleNamespace(deadly_rooms=["Muddy Underwater Passage"], eco_hp_pct=60, no_wait=False)
b.s = SimpleNamespace(settings=cfg, state=st)
b.x = SimpleNamespace(_following=None)
b.hurrying = lambda: False
logs = []
b.log = logs.append
b.loop, b.path = False, SimpleNamespace(title="Go to 8/689 Guest Quarters")
mobs = [("slime serpent", {"name": "slime serpent"})] * 8
check("Go to through the moat: deadly", b.in_deadly())
check(f"…runs past the serpents even at 38% HP ({logs})", b._eco_filter(mobs) == [] and "Black Moat" in logs[-1])
b.loop, b.path = True, SimpleNamespace(title="Moat serpents loop")
check("looping in the moat: fight as usual", not b.in_deadly() and not b.in_run_through())
b.loop, b.path = True, SimpleNamespace(title="Go to 8/600")
check("a Go to on the way to a loop: still runs through", b.in_run_through())
view.name = "Dark-Elf City, Moatside"
check("Moatside (dry land) isn't the moat", not b.in_run_through())
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
