"""Dan, 2026-12-04: "I don't see the sneak by button anywhere on the toolbar". His toolbar order was saved before
Sneak by existed, so it went on the far end (past the window's edge) — and it had no icon. A new button now goes
right after its neighbour in the usual order, and Sneak by has an icon."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import app
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

class S: pass
class Dummy:
    pass
d = Dummy(); d.s = S(); d.s.settings = S()
keys = lambda order: (setattr(d.s.settings, "toolbar_order", order), app.App._toolbar_keys(d))[1]
default = [k for k, _l, _t in app.QUICK_BUTTONS]

# Miserable's saved order (mini PC), from before Sneak by
mis = ['auto_combat', 'auto_preattack', 'auto_nuke', 'auto_heal', 'auto_rest', 'auto_bless', 'auto_light', 'loot_cash',
       'auto_loot', 'eco_travel', 'auto_sneak', 'auto_hide', 'auto_search', 'look_on_sound', 'hangup_on_pvp',
       'hangup_on_player', 'no_hang', 'no_wait', 'hands_off']
k = keys(mis)
check(f"Sneak by right after Sneak ({k[k.index('auto_sneak'):k.index('auto_sneak') + 2]})",
      k[k.index("auto_sneak") + 1] == "sneak_by")
check("every button there once", sorted(k) == sorted(default))
check("no saved order: the usual order", keys([]) == default)
# a dragged order keeps its own places
moved = ["hands_off"] + [x for x in mis if x != "hands_off"]
k = keys(moved)
check("dragged buttons stay where you put them", k[0] == "hands_off" and k[-1] == "no_wait")
# the very first button new: goes first
k = keys([x for x in default if x != "auto_combat"])
check("a new first button goes first", k[0] == "auto_combat")
icons = os.path.join(os.path.dirname(app.__file__), "assets", "icons")
check("Sneak by has on/off icons", all(os.path.exists(os.path.join(icons, f)) for f in ("sneak_by.png", "sneak_by_off.png")))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
