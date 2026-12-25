"""12-12 report ("doesn't search some rooms"): Search each room only searched with no monsters in view, so rooms whose
monsters are never fought (the Nekojin village tent: elder and guardians; shopkeepers) were never searched. Now those
don't count — only a monster we'd fight, one attacking us, or one that attacks on sight holds the search (said once a
room in the log). And a due search goes out before a quest-flag 'abil' re-read."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_search_npcs"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
st = config.Settings(); st.save = lambda: None; st.my_name = "Cleric"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent, logs = [], []
s.send = lambda c, from_bot=False: sent.append(c)
b, g, w = s.bot, s.state, s.world
b.log = lambda m, *a, **k: logs.append(m)
b._aggr_set = {}
b._aggr_file = lambda: os.path.join(tempfile.gettempdir(), "mudpilot_test_search_npcs_aggr.json")
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


elder = w.monster_names.get("nekojin elder")
shop = w.monster_names.get("shopkeeper")
bandit = w.monster_names.get("bandit")
check("nekojin elder (good) and shopkeeper (neutral) aren't fought; bandit is",
      elder and shop and bandit and not b.hostile(elder) and not b.hostile(shop) and b.hostile(bandit))
st.auto_search = True
st.search_count = 2
rooms = [k for k, r in w.rooms.items() if not any(e.kind == "hidden" for e in r.exits.values())][:6]


def enter(room, mons):
    g.candidates = [room]
    g.view = RoomView("Ornate Tent", {"N"}, [], [], [], time.time())
    g.view.monsters = mons
    sent.clear()
    b._cool.pop("search", None)


enter(rooms[0], [("nekojin elder", elder), ("shopkeeper", shop)])
b.misc_tick()
check(f"only NPCs we never fight: searched ({sent})", sent[:1] == ["search"])

enter(rooms[1], [("bandit", bandit)])
logs.clear()
b.misc_tick()
check(f"a bandit we'd fight: not searched ({sent})", "search" not in sent)
check(f"…and the log says why ({logs})", any("not searching here yet" in l and "bandit" in l for l in logs))
logs.clear()
b.misc_tick()
check("…said once a room", not any("not searching" in l for l in logs))

# not walking, bandit set not to be attacked: harmless
st.ignore_mobs = ["bandit"]
enter(rooms[2], [("bandit", bandit)])
b.misc_tick()
check(f"a monster set not to be attacked: searched ({sent})", sent[:1] == ["search"])

# …but not if it's swinging at us
enter(rooms[3], [("bandit", bandit)])
b._note_aggro("The bandit swings at you with a club!")
b.misc_tick()
check(f"…unless it's attacking us ({sent})", "search" not in sent)
getattr(b, "_aggro", {}).clear()

# …or it's learned to attack on sight
b._aggr_set = {"bandit": 1}
enter(rooms[4], [("bandit", bandit)])
b.misc_tick()
check(f"…or attacks on sight ({sent})", "search" not in sent)
b._aggr_set = {}
st.ignore_mobs = []

# Eco walking past a bandit: not searched — clear the room first (Dan, 12-12)
st.eco_travel = True; b.walking = True; b.loop = False
b.path = type("P", (), {"steps": [], "title": "Go to x"})()
real_limits = b.eco_limits
b.eco_limits = lambda: (10 ** 9, 10 ** 6)
g.max_hp, g.hp = 100, 100
enter(rooms[4], [("bandit", bandit)])
b._searched_room = None
b.misc_tick()
check(f"Eco walking past a bandit: not searched ({sent})", "search" not in sent)
b._aggr_set = {"bandit": 1}
enter(rooms[3], [("bandit", bandit)])
b.misc_tick()
check(f"…nor one that attacks on sight ({sent})", "search" not in sent)
b._aggr_set = {}
st.eco_travel = False; b.walking = False; b.path = None; b.eco_limits = real_limits

# a due search holds the quest-flag re-read
enter(rooms[5], [])
g.last_prompt = time.time()
g.max_hp, g.hp = 100, 100
check(f"search due → abil waits ({b._quiet_for_abil(time.time())!r})", b._quiet_for_abil(time.time()) == "searching first")
b.misc_tick(); b._search_answered = True; b._cool.pop("search", None); b.misc_tick()
b._search_answered = True; b.misc_tick()
check(f"…both searches sent ({sent})", sent.count("search") == 2)
g.last_prompt = time.time()
check(f"…then abil may go ({b._quiet_for_abil(time.time())!r})", b._quiet_for_abil(time.time()) != "searching first")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
