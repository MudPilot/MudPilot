"""12-12 report ("not always attacking when hostiles in room"): Eco travel walked past monsters that then swung at the
party. MME has no attacks-on-sight flag, so MudPilot learns it: a monster that swings at us or a party member before
any of us went for it attacks on sight (kept per board). Since 12-30 (Dan) that alone doesn't stop Eco: the list grew to
nearly every hostile monster on a stock board; one swinging at us right now still does. Ones that only swing back after
we hit them aren't learned; monsters that never attack are still walked past."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_eco_aggressive"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


st = config.Settings(); st.save = lambda: None; st.my_name = "Ranger"; st.char_level = 50
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
logs = []
b.log = lambda m, *a, **k: logs.append(m)
try:
    os.remove(b._aggr_file())
except OSError:
    pass
b._aggr_set = None
st.eco_travel = True; b.walking = True; b.loop = False
b.path = type("P", (), {"steps": [], "title": "Go to x"})()
b.eco_limits = lambda: (2500, 53)
g.max_hp, g.hp = 673, 673
g.party = {"Ranger": {}, "Cleric": {}}

bat = dict(w.monster_names.get("giant bat") or {"name": "giant bat", "exp": 20})
spider = dict(w.monster_names.get("grey spider") or {"name": "grey spider", "exp": 20})
for r in (bat, spider):
    r["attack_data"] = {}
room = (12, 100)
g.candidates = [room]
g.view = RoomView("Cave", ["north", "south"]); g.view.monsters = [("giant bat", bat), ("grey spider", spider)]
mobs = list(g.view.monsters)
check("nothing learned yet: Eco walks past both", b._eco_filter(mobs) == [])

# the bat swings at a party member nobody had gone for: it attacks on sight
b.note_line("The giant bat snaps at Cleric with its teeth!")
check("giant bat learned as attacking on sight", b.is_aggressive(bat))
check(f"…logged ({logs[-1:]})", any("attacks on sight" in l for l in logs))
getattr(b, "_aggro", {}).clear()                      # (the fight's over: only the learned flag is left)
b._eco_said = None
kept = [sh for sh, _r in b._eco_filter(mobs)]
# (Dan, 12-30: on a stock board nearly everything hostile attacks on sight, so that alone kept every room and Eco did
#  nothing. Learned, but walked past unless it's swinging at us right now, hits harder than the limit or is worth it)
check(f"Eco: attacks on sight alone no longer stops the walk ({kept})", kept == [])

# only the spider: it hasn't attacked → still walked past
g.view.monsters = [("grey spider", spider)]
check("a lone grey spider (never attacked) is still walked past", b._eco_filter(list(g.view.monsters)) == [])

# a spider that swings back after we hit it isn't 'on sight'
b.note_line("You swing at grey spider!")
b.note_line("The grey spider bites at you!")
check("swinging back after our swing isn't learned", not b.is_aggressive(spider))
# nor after a party member moved to attack it
g.candidates = [(12, 101)]
g.view = RoomView("Cave", ["north"]); g.view.monsters = [("grey spider", spider)]
b.note_line("Cleric moves to attack grey spider.")
b.note_line("The grey spider bites Cleric for 3 damage!")
check("…nor after a party member went for it", not b.is_aggressive(spider))

# kept for the next session
b._aggr_set = None
check("persisted per board", b.is_aggressive(bat) and not b.is_aggressive(spider))
try:
    os.remove(b._aggr_file())
except OSError:
    pass

# the 14:45 report's screen ("wouldn't attack"): fighting a dark paladin, two dark cultists lunge at us; the paladin dies,
# *Combat Off* — the cultists are still here and must not be walked past
cult = dict(w.monster_names.get("large dark cultist") or {"name": "large dark cultist", "exp": 100})
pal = dict(w.monster_names.get("small dark paladin") or {"name": "small dark paladin", "exp": 100})
for r in (cult, pal):
    r["attack_data"] = {}
room2 = (1, 1461)
g.candidates = [room2]
g.view = RoomView("Dark Cavern", ["northeast", "southwest"])
g.view.monsters = [("small dark paladin", pal), ("large dark cultist", cult)]
b._room_at = (room2, time.time() - 5)            # (the tick's 'in this room since')
b.send("a small dark paladin")
b.note_line("You lash small dark paladin for 26 damage!")
b.note_line("The large dark cultist lunges at you with their shortsword!")
g.view.monsters = [("large dark cultist", cult)]
b.note_line("*Combat Off*")
b._eco_said = None
kept = [sh for sh, _r in b._eco_filter(list(g.view.monsters))]
check(f"report case: the cultist that lunged at us is fought after the paladin dies ({kept})", kept == ["large dark cultist"])
# …but walking into the next room, the same learned cultist is walked past (Dan, 12-30)
room3 = (1, 1462)
g.candidates = [room3]
b._room_at = (room3, time.time())
b._eco_said = None
kept = [sh for sh, _r in b._eco_filter(list(g.view.monsters))]
check(f"next room: a cultist that attacks on sight is walked past ({kept})", kept == [])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
