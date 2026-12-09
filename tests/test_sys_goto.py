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
check("in a party: not used (it would leave them behind)", R.shortcut(ARLYSIA, nb, walk) is None)
g.party = {}
# learning a new one
st.sys_goto_cmds = "sil, khaz"
g.set_room(ARLYSIA)
b.note_line("sys goto khaz")
seq = g.view_seq
g.set_room((1, 2150)); g.view_seq = seq + 1
b.note_line("[HP=100/MA=50]:")
check(f"'sys goto khaz' learned from where it landed ({R.sys_dests()})", R.sys_dests().get("khaz") == (1, 2150))
check(f"…and said so ({[l for l in logs if 'remembered' in l]})", any("sys goto khaz" in l and "remembered" in l for l in logs))
check("…never learned as an exit of the room it was used in", not w.add_learned(ARLYSIA, "sys goto sil", TEMPLE))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
