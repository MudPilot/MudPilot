"""Quest guide, phoenix feather quest (flag 133) on Paradigm — 12-12, Dan: "missing some steps" against the tutorial
everybody uses. MME's '<monster> text' death spells are kill steps (dread mystic 1→2, smuggler boss 2→3) and item
sources ('Textblock #…' = kill the white jelly, 'get roots' at 9/500 …), plus the tutorial's keys/items for the way."""
import os, sys
from types import SimpleNamespace
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot.worlddb import WorldDB
from mudpilot import panes2, gearcalc as G

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
w = WorldDB(os.path.join(here, "mudpilot", "bundled", "Paradigm.db"))
st = SimpleNamespace(abil_rows={("total", 133): (1,)}, abil_names={133: "PhoenixQuest"}, level=50)
cfg = SimpleNamespace(known_abils={}, char_level=50)
g = panes2.quest_guide(w, st, cfg, 133)
txt = [x["how"] for x in g]
for line in txt:
    print("   ", line)
check("kill the dread mystic (1 → 2)", any(x["how"] == "kill the dread mystic" and x["from"] == 1 and x["to"] == 2
                                         for x in g))
check("kill the smuggler boss (2 → 3)", any(x["how"] == "kill the smuggler boss" and x["to"] == 3 for x in g))
check("skeleton key from the Thieves' Guild, before the dread mystic",
      any("skeleton key" in h and "Thieve" in h for h in txt)
      and txt.index(next(h for h in txt if "skeleton key" in h)) < txt.index("kill the dread mystic"))
check("wire key from the flesh golem", any("wire key" in h and "flesh golem" in h for h in txt))
check("potion, fork, barrier, golden egg", all(any(k in h for h in txt) for k in
      ("potion of levitation", "titanium fork", "destroy barrier", "golden egg")))
check("next step is the dread mystic part (flag 1)", [x for x in g if x["state"] == "now"][0]["from"] == 1)
comp = next(x for x in g if x["to"] == 6 and not x.get("extra"))
need = " ".join(comp["needs"])
print("    components needs:", need)
check("components say where they come from", all(k in need for k in
      ("white jelly", "queen ant", "Leo the Quick", "'get roots' at 9/500")) and "quest / scripted" not in need)
egg = next(x for x in g if x["to"] == 9)
check("golden egg: kill the necromancer", any("necromancer" in n for n in egg["needs"]))
src = G.sources(w, w.gear[998])
check("item sources: golden egg", src[0][0] == "kill: necromancer")
# another board's flag 133 isn't the phoenix quest: no tutorial lines
st2 = SimpleNamespace(abil_rows={}, abil_names={133: "SomethingElse"}, level=50)
check("other quest name: no extras", not any(x.get("extra") for x in panes2.quest_guide(w, st2, cfg, 133)))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
