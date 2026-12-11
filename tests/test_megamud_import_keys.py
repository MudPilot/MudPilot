"""A ranger's report (2026-12-11, 0.8.227.87): "megamud ini import did not import lots of settings (auto sneak, bs
weapon, …)". MegaMUD's real keys — [MegaMud] AutoSneak / AutoHide, [Combat] BsWeapon / NrmWeapon — now map across;
the [Toolbar] section's AutoSneak / AutoHide (whether the button shows) don't."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.megamud_profile import plan_import, apply_import
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

rows = [("MegaMud", "AutoSneak", "1"), ("MegaMud", "AutoHide", "0"), ("Toolbar", "AutoSneak", "1"),
        ("Toolbar", "AutoHide", "1"), ("Display", "AutoHideParty", "1"),
        ("Combat", "BsWeapon", "heartseeker"), ("Combat", "NrmWeapon", "deathcoil"), ("Combat", "AltWeapon", ""),
        ("Combat.P1", "BsWeapon", "heartseeker")]
maps, extra = plan_import(rows)
got = {(m[0], m[1]): (m[3], m[4]) for m in maps}
print(got)
check("MegaMud/AutoSneak → auto_sneak True", got.get(("MegaMud", "AutoSneak")) == ("auto_sneak", True))
check("MegaMud/AutoHide → auto_hide False", got.get(("MegaMud", "AutoHide")) == ("auto_hide", False))
check("Combat/BsWeapon → backstab_weapon", got.get(("Combat", "BsWeapon")) == ("backstab_weapon", "heartseeker"))
check("Combat/NrmWeapon → main_weapon", got.get(("Combat", "NrmWeapon")) == ("main_weapon", "deathcoil"))
check("Toolbar/AutoHide not taken as a setting", ("Toolbar", "AutoHide") not in got and "Toolbar/AutoHide" in extra)
check("Display/AutoHideParty not taken", ("Display", "AutoHideParty") not in got)
s = config.Settings(); s.save = lambda: None
apply_import(s, maps, extra)
check(f"applied: sneak on, hide off, weapons set ({s.auto_sneak}, {s.auto_hide}, {s.backstab_weapon}, {s.main_weapon})",
      s.auto_sneak is True and s.auto_hide is False and s.backstab_weapon == "heartseeker" and s.main_weapon == "deathcoil")
# the old guessed rules still work
maps2, _ = plan_import([("", "AutoCombat", "1"), ("", "ManaRest%", "40")])
check("old rules still match", {m[3] for m in maps2} == {"auto_combat", "rest_below_ma"})
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
