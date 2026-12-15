"""Dan, 2026-12-09: "should be a check box in moving section for has goto's... Some realms allow goto's, particularly
PVE realms... sys goto sil, sys goto khaz, sys goto rhud, sys goto lost". Omni lands 'sys goto sil' in Temple, Halls
of the Dead (1/2189), instantly, even resting. Go to uses them like a token that never runs out (solo); where an
unknown one lands is learned the first time it's used."""
import os, sys, tempfile, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", tempfile.mkdtemp(prefix="mudpilot_sysgoto_"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
from mudpilot.tokens import router
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.char_level = 55
check("off by default", st.sys_gotos is False)
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
b, w, g = s.bot, s.world, s.state
TEMPLE, ARLYSIA = (1, 2189), (17, 2259)
nb = next(e.to for e in w.room(TEMPLE).exits.values() if e.to)
g.set_room(ARLYSIA); g.carrying, g.level, g.wealth, g.party, g.in_combat = "", 55, 0, {}, False
g.view = RoomView(w.room(ARLYSIA).name, set(), [("orc", None)], [], [], time.time())
walk = w.route(ARLYSIA, nb)
R = router(b)
check("checkbox off: no sys goto", R.shortcut(ARLYSIA, nb, walk) is None)
st.sys_gotos = True
check(f"on: 'sil' known to land in the Temple ({R.sys_dests()})", R.sys_dests().get("sil") == TEMPLE)
sc = R.shortcut(ARLYSIA, nb, walk)
check(f"Go to across the map: sys goto sil, even with a monster here ({sc and sc[1]['cmd']})",
      sc and sc[1]["cmd"] == "sys goto sil" and sc[1]["to"] == TEMPLE)
step = R.step(ARLYSIA, sc[0], sc[1])
check(f"…the step sends it ({step.cmd if hasattr(step, 'cmd') else step})", "sys goto sil" in str(vars(step)))
check("…no waiting for a clear room or a spell round", R.hold(step, ARLYSIA) == "")
check("…never 'used up'", not R.spent(sc[0], sc[1]))
g.party = {"Tester": {}, "Buddy": {}}
b.x.leading = lambda: False
check("following in a party: not used (the leader plans)", R.shortcut(ARLYSIA, nb, walk) is None)
# (Dan 12-14: a leading party uses sys goto's too — '@party sys goto …', then regroup where it lands)
b.x.leading = lambda: True
sc2 = R.shortcut(ARLYSIA, nb, walk)
check(f"leading a party: sys goto used ({sc2 and sc2[1]['cmd']})", sc2 and sc2[1]["cmd"] == "sys goto sil")
sent = []
_send0 = b.send
b.send = lambda c, *a, **k: sent.append(c)
from types import SimpleNamespace
stp = SimpleNamespace(dir=0, dest=TEMPLE, room=ARLYSIA)
b._bring_party(stp, "sys goto sil")
check(f"…walk waits for the party at the landing ({b._bring and b._bring.get('sysg')})",
      bool(b._bring and b._bring.get("sysg") and b._bring["broke"]))
check(f"…no '@party' from the walker itself (comeback says it as the goto goes out) ({sent})",
      not any(c.startswith("@party") for c in sent))
import time as _t
g.set_room(TEMPLE); g.view = RoomView("Temple", {"N"}, [], players=[])
b._bring["t"] = _t.time() - 11
check("…someone not there after 10 s: waiting", b._waiting_for_party_through(_t.time()))
check(f"…and asked to use it too ({sent})", any(c == "/Buddy @do sys goto sil" for c in sent))
b._bring["t"] = _t.time() - 61
stops = []
b.stop = lambda m=None, *a, **k: stops.append(m)
b._waiting_for_party_through(_t.time())
check(f"…a minute: stops, never walks back for them ({stops})", stops and "didn't arrive" in stops[0])
b.send = _send0
del b.x.leading
g.party = {}
g.set_room(ARLYSIA)
# learning a new one
st.sys_goto_cmds = "sil, rhud"
g.set_room(ARLYSIA)
b.note_line("sys goto rhud")
seq = g.view_seq
g.set_room((1, 2150)); g.view_seq = seq + 1
b.note_line("[HP=100/MA=50]:")
check(f"'sys goto rhud' learned from where it landed ({R.sys_dests()})", R.sys_dests().get("rhud") == (1, 2150))
check(f"…and said so ({[l for l in logs if 'remembered' in l]})", any("sys goto rhud" in l and "remembered" in l for l in logs))
check("…never learned as an exit of the room it was used in", not w.add_learned(ARLYSIA, "sys goto sil", TEMPLE))
# (Dan 12-14: "farm necromancer — sys goto sil saves hundreds of rooms round trip") — boss hunts, errands and the
# walk back to the loop are all Go to's the bot starts itself: the same planner, so they use the goto's too
st.sys_goto_cmds = "sil, khaz"
g.set_room(ARLYSIA); g.party = {}
b.pilot.target = nb
plan = b.pilot._build(ARLYSIA)
check(f"a Go to the bot plans itself (hunt / errand / back to the loop) starts with the goto "
      f"({plan[0].move if plan else plan})", plan and plan[0].move == "sys goto sil")

# --- 12-14: 'kha' typed, 'khaz' listed; a follower's learned landing was the room it was walked into after
import json
R._sys_loaded = None; R._sys_healed = False
ENTRY = (6, 1249)
json.dump({"sil": [1, 527], "kha": [6, 1252]}, open(R._sys_file(), "w"))
R._sys_loaded = None
st.sys_goto_cmds = "sil, khaz, rhud, lost"
d = R.sys_dests()
check(f"wrong learned landings forgotten, known ones used ({d})", d.get("sil") == TEMPLE and d.get("khaz") == ENTRY)
check("…and the file fixed", json.load(open(R._sys_file())) == {})
R._sys_learn("kha", ENTRY)
d = R.sys_dests()
check(f"'kha' learned counts for the listed 'khaz' (sent as 'kha') ({d})", d.get("kha") == ENTRY and "khaz" not in d)
R._sys_learn("sil", (1, 527))
check("never learns a landing whose name is known and doesn't match", R.sys_dests().get("sil") == TEMPLE)
g.set_room(ENTRY); g.view = RoomView("Khazarad, Entry Arch", {"E"}, [], players=[])
R.note_line("sys goto kha")
R.note_line("-- Following your Party leader east --")
g.set_room((6, 1252)); g.view_seq += 1
R.note_line("Khazarad, Mithril Way")
check("the leader walking us on after a sys goto isn't learned", R.sys_dests().get("kha") == ENTRY)
R._sys_learn("lost", (1, 1))
check("a typed sys goto that isn't listed is planned with too", "lost" in R.sys_dests())
R._sys_learn("rhudaur", (1, 2))
check("…a longer spelling of a listed one replaces it ('rhudaur' for 'rhud')", R.sys_dests().get("rhudaur") == (1, 2)
      and "rhud" not in R.sys_dests())
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
