"""Hunt 12-20 (gear): Miserable PVE (Mage) meditated in the regen set ~150-580 times a trace, and every time the plan
put on the enigma sandals (MME: Mystic only, +50 mana regen): "You may not wear that item!", then 'eq simple sandals'
on getting up: "You do not have simple sandals left unequipped." (2,049 in the 12-18..20 traces). Auto regen gear
leaves out gear your class (or race) can't wear."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"; st.char_level = 60
st.auto_regen_gear = True; st.char_class = "Mage"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
b.log = lambda *a, **k: None
sent = []
b.send = lambda c, *a, **k: sent.append(c)
g.char_class = "Mage"
g.carrying = ("130 runic coins, golden headdress (Head), crimson earrings (Ears), mask of the farseer (Face), phoenix "
              "feather (Neck), runed cape (Back), shining metallic robes (Torso), silver-threaded armwraps (Arms), "
              "sunstone wristband (Wrist), ivory bracelet (Wrist), silversilk gloves (Hands), platinum ring (Finger), "
              "tarnished band (Finger), sash of the arch wizard (Waist), runed silversilk trousers (Legs), simple "
              "sandals (Feet), severed head of Goru-Nezar (Worn), rift staff (Weapon Hand), magical quartz rod, "
              "white gold ring, sparkling pendant, rainbow stone, braided silver bracelet, silver-runed mitts, onyx "
              "earrings, diamond-studded ring, faded shawl, enigma sandals, emerald-studded bracelet")
g.max_hp, g.hp, g.max_ma, g.ma = 1064, 1014, 650, 300
b._swap = None
b._begin_swap("med")
check(f"meditate: the mana set goes on ({sent})", "eq faded shawl" in sent and "eq rainbow stone" in sent)
check("…but not the Mystic-only enigma sandals", "eq enigma sandals" not in sent)
sent.clear()
b.end_swap("done")
check(f"getting up: simple sandals weren't taken off, so no 'eq simple sandals' ({sent})",
      "eq simple sandals" not in sent and "eq runed cape" in sent)
# a Mystic does get them
st.char_class = g.char_class = "Mystic"
b._swap = None; b._inv_stale = False; sent.clear()
b._begin_swap("med")
check(f"a Mystic: enigma sandals go on ({sent})", "eq enigma sandals" in sent)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
