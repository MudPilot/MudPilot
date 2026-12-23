"""Dan, 2026-12-23: "if theres 1 person in the party a race and class that doesn't have any stealth combat should just
go straight to off and skip sneakby alltogether" — the Combat button goes Fight <-> Combat off with such a member."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.app import App
cfg = config.Settings(); cfg.save = lambda: None; cfg.my_name = "Miserable"
s = Session(cfg); s._no_log_file = True
s.log = lambda m, *a, **k: None
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

w = s.world
if not w.classes:
    s._open_world() if hasattr(s, "_open_world") else None
w = s.world
check("world has classes and races", bool(w.classes) and bool(w.races))
b, st = s.bot, s.state
pl = s.players
def member(name, cls, race):
    p = pl.get(name)
    p["class"], p["race"] = cls, race

check("class: Ranger has stealth", b._stealth_kind("classes", "Ranger") is True)
check("class: Warrior hasn't", b._stealth_kind("classes", "Warrior") is False)
check("race: Halfling has", b._stealth_kind("races", "Halfling") is True)
check("race: Half-Ogre hasn't (dash or space)", b._stealth_kind("races", "Half Ogre") is False)
check("unknown name: None", b._stealth_kind("classes", "") is None)

st.party = {}
check("no party: nobody", b.party_non_sneaker() is None)
member("Tommy", "Mystic", "Dwarf")
member("Tank", "Warrior", "Half-Ogre")
member("Pip", "Warrior", "Halfling")
member("Quinn", "Priest", "")
st.party = {"Miserable": {}, "Tommy": {}}
check("Mystic (class stealth): can sneak", b.party_non_sneaker() is None)
st.party = {"Miserable": {}, "Pip": {}}
check("Warrior but Halfling (race stealth): can sneak", b.party_non_sneaker() is None)
st.party = {"Miserable": {}, "Quinn": {}}
check("race unknown: counted as able", b.party_non_sneaker() is None)
st.party = {"Miserable": {}, "Tommy": {}, "Tank": {}}
check("Warrior Half-Ogre in the party: Tank", b.party_non_sneaker() == "Tank")

# the Combat button (App methods on a stand-in — no window)
class A:
    pass
a = A(); a.s = s; logs = []
a.add_log = lambda m: logs.append(m)
a.combat_mode = lambda: App.combat_mode(a)
a.set_combat_mode = lambda mode, why="clicked": (setattr(cfg, "auto_combat", mode != "run"),
                                                 setattr(cfg, "sneak_by", mode == "sneak"))
a.can_sneak = lambda: App.can_sneak(a)
cfg.known_stealth, cfg.auto_combat, cfg.sneak_by = 40, True, False
App.combat_cycle(a)
check("Fight -> Combat off (Sneak by skipped)", a.combat_mode() == "run")
check("said why once", any("Tank" in m for m in logs))
App.combat_cycle(a)
check("Combat off -> Fight", a.combat_mode() == "fight")
st.party = {"Miserable": {}, "Tommy": {}}
App.combat_cycle(a)
check("all can sneak: Fight -> Sneak by as before", a.combat_mode() == "sneak")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
