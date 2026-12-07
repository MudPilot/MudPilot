"""Dan, 2026-12-06 (PVE Miserable): "Mist is an instant spell and mudpilot should immediately nuke or cast a combat
spell immediately after" — it waited for the next round (1-4.6 s). Built on test_danger_opener_seq.
0.8.227.10 (Dan: the dangerous-boss curse sent "mist stone giant chieftain" — "that's a room curse not a targeted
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

st.danger_opener_spell = "mist"
b._dopen = None; b._danger_open_done = False
r, c = rnd()
check(f"mist goes out ({c})", c == ["mist"] and r)
slot["free"] = False                                # (the round clock says a spell went this round)
check("0.1 s later: still waiting for a resist line", b._danger_opener(mobs, "a boss") is True)
b._dopen["sent"] -= 0.5
r2 = b._danger_opener(mobs, "a boss")
check(f"0.5 s later, not resisted: the attack goes now, not next round ({r2})", r2 is False and b._danger_open_done)
check("…and the attack isn't held by its cooldown", b._cool.get("cast", 0) == 0)
# the main monster resisted the mist: it goes again next round, the attack waits
b._dopen = None; b._danger_open_done = False
r, c = rnd()
b.note_line("The stone giant chieftain resists!")
b._dopen["sent"] -= 0.5
check("chief resisted: waits for the next round to mist again", b._danger_opener(mobs, "a boss") is True
      and not b._danger_open_done)
# two curses: the second still waits for its own round
st.danger_opener_spell = "mist, stnk"
b._dopen = None; b._danger_open_done = False
r, c = rnd()
b._dopen["sent"] -= 0.5
check("'mist, stnk': stnk still waits for the next round", b._danger_opener(mobs, "a boss") is True
      and not b._danger_open_done)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
