"""(Dan 12-21) Equipment window: every slot with what's worn (Empty where nothing is), a drop-down per slot, totals
that follow the picks, Fill best."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot.worlddb import WorldDB
from mudpilot import equipment as E, gearcalc as G
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
w = WorldDB(os.path.join(HERE, "mudpilot", "bundled", "Stock.db"))
inv = ("2 runic coin, phoenix feather (Neck), wyvernhide helm (Head), wyvernhide pants (Legs), pearl ring (Finger), "
       "serpent armbands (Arms), skull mask (Face), golden snake earrings (Ears), sapphire ring (Finger), "
       "hard leather gauntlets (Hands), elven boots (Feet), elven cloak (Back), belt of might (Waist), "
       "emerald-studded bracelet (Wrist), icehammer (Two handed), lantern")
mage = next(k for k, v in w.classes.items() if v["Name"] == "Mage")
ch = G.Char(cls=mage, level=47, strength=60)
worn = E.worn_by_slot(w, inv)
check("the game's slot wins: skull mask in Face (MME says Ears)", worn.get("Face", {}).get("name") == "skull mask"
      and worn.get("Ears", {}).get("name") == "golden snake earrings")
check("two rings", worn.get("Finger 1") and worn.get("Finger 2"))
check("icehammer is the two-handed weapon", E.two_handed(worn.get("Weapon")))
check("no torso, no second wrist", "Torso" not in worn and "Wrist 2" not in worn)
goal = G.GOALS["Armour class (AC)"]
torsos = E.choices(w, "Torso", ch, goal)
check(f"torso choices, usable, best AC first ({[g['name'] for g in torsos[:3]]})",
      torsos and all(G.usable(w, g, ch)[0] for g in torsos) and G.ac(torsos[0]) >= G.ac(torsos[-1]))
picks = dict(worn); picks["Torso"] = torsos[0]
a, b = E.totals(worn), E.totals(picks)
check(f"picking a torso adds its AC ({a['ac']} -> {b['ac']})", abs(b["ac"] - a["ac"] - G.ac(torsos[0])) < 1e-6)
best = E.best_picks(w, ch, "Armour class (AC)", worn)
check(f"fill best: AC up ({a['ac']} -> {E.totals(best)['ac']})", E.totals(best)["ac"] >= a["ac"] and best.get("Torso"))
check("fill best keeps the weapon; off-hand stays empty with a two-hander",
      best.get("Weapon") is worn["Weapon"] and "Off-Hand" not in best)
check("fill best never moves a worn piece to another slot (skull mask stays on the face)",
      all(not (sl != "Face" and g and g["name"] == "skull mask") for sl, g in best.items()))
rm = E.board_slots(w, worn)
check(f"learned: masks are Face here ({rm})", rm.get("mask") == "Face")
check(f"best never puts a mask on the ears here ({best.get('Ears') and best['Ears']['name']})",
      not (best.get("Ears") and "mask" in best["Ears"]["name"]))
check("Face list has masks", any("mask" in g["name"] for g in E.choices(w, "Face", ch, goal, None, True, (), rm)))
stock = E.board_slots(w, {"Ears": worn["Face"]})
check("worn on the ears (stock): no remap", stock == {})
ears = E.choices(w, "Ears", ch, goal, worn.get("Ears"))
check("what you wear is always in its slot's list", any(g["num"] == worn["Ears"]["num"] for g in ears))
check("enc words", E.enc_word(20) == "None" and E.enc_word(38) == "Medium" and E.enc_word(70) == "Heavy")
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
