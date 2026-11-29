"""0.8.227.10 (Dan: the dangerous-boss curse sent "mist stone giant chieftain" — "that's a room curse not a targeted
curse so the correct response… is just mist"; and "multiples, 1 per round… Mist first round, stnk second round. If
the main boss resists the first cast, mist again the second round, ignoring whether any of the little guys resist").
"""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
st.danger_opener_spell = "mist, stnk"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
s.log = lambda m, *a, **k: None
chief = w.monster_names["stone giant chieftain"]
guard = next(m for m in w.monsters.values() if m.get("num") == 640)
g.view = RoomView("Stone Encampment, Chieftain's Tent", ["south"])
g.view.t = time.time()                              # (just looked: the AoE safety knows who's here)
g.view.monsters = [("stone giant guard", guard), ("stone giant guard", guard), ("stone giant chieftain", chief)]
g.candidates = [(16, 1095)]
g.level, g.cls = 63, 5
g.hp, g.max_hp, g.ma, g.max_ma = 900, 972, 580, 582
g.in_combat = True
b.spell_ok = lambda sp, n=1: True
b.s.spellbook.useless = lambda rec, sp: False
slot = {"free": True}
b.slot_free = lambda: slot["free"]
b._cool = {}; b._dopen = None
mobs = list(g.view.monsters)
def rnd():
    """one round: the slot frees, the opener gets a go"""
    slot["free"] = True
    b._cool.pop("dopen", None)
    if b._dopen and b._dopen.get("sent"):
        b._dopen["sent"] -= 2                       # (a round has passed)
    sent.clear()
    r = b._danger_opener(mobs, "a boss")
    slot["free"] = False
    return r, list(sent)
r, c = rnd()
check(f"round 1: just 'mist', no target ({c})", c == ["mist"])
b.note_line("The stone giant guard resists!")
r, c = rnd()
check(f"round 2: a guard resisted, the chief didn't — on to stnk ({c})", c == ["stnk"])
b.note_line("The stone giant chieftain resists!")
r, c = rnd()
check(f"round 3: the chief resisted stnk — stnk again ({c})", c == ["stnk"])
r, c = rnd()
check(f"round 4: done — the fight carries on as usual ({c}, {r})", c == [] and not r and b._danger_open_done)
# the same round twice: no second cast
b._dopen = None; b._danger_open_done = False
slot["free"] = True; b._cool.pop("dopen", None); sent.clear()
b._danger_opener(mobs, "a boss")
b._danger_opener(mobs, "a boss")
check(f"never two in one round ({sent})", sent == ["mist"])
# a targeted curse still names its target
st.danger_opener_spell = "slep"
b._dopen = None; b._danger_open_done = False
r, c = rnd()
check(f"a single-target spell keeps its target ({c})", len(c) == 1 and c[0].startswith("slep "))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
