"""Dan, 2026-12-06: "Mudpilot even if sneaking by should turn on combat when it begins to loop." Sneak by gets you
somewhere; once a loop starts the Combat button goes back to Fight. A Go to (errand, boss trip, walking to the loop)
keeps sneaking."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import path_from_route
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_level = 50
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.send = lambda c, from_bot=False: None
s.on_alert = lambda m: None
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
g, b, w = s.state, s.bot, s.world
logs = []
_log = b.log
b.log = lambda m, *a, **k: (logs.append(m), _log(m, *a, **k))

seq = [503, 496, 497, 498, 505]
exits = []
for a, c in zip(seq, seq[1:]):
    r = w.room((13, a))
    exits.append(next(e for e in r.exits.values() if tuple(e.to) == (13, c)))
path = path_from_route(w, (13, 503), exits, name="Tidepool bit")
goto = path_from_route(w, (13, 503), exits, name="Go to 13/505")

def at(room):
    g.candidates = [(13, room)]
    g.pending.clear()

st.auto_combat, st.sneak_by = True, True
b.stop("test"); at(503)
b.start_path(goto, loop=False, checked=True)
check("a Go to keeps Sneak by", b.combat_mode() == "sneak")
b.stop("test"); at(503)
b.start_path(path, loop=False, checked=True)
check("a plain path keeps Sneak by", b.combat_mode() == "sneak")
b.stop("test"); at(503)
b.start_path(path, loop=True, checked=True)
check("a loop starting: Fight", b.combat_mode() == "fight" and st.auto_combat and not st.sneak_by)
check("…and says why", any("the loop is starting" in m for m in logs))
n = sum("the loop is starting" in m for m in logs)
b.stop("test"); at(503)
b.start_path(path, loop=True, checked=True)
check("already Fight: nothing said again", sum("the loop is starting" in m for m in logs) == n)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
