"""Report 12-08 (0.8.227.49): 'combat was re-enabled while running'. Run turns Combat off for the trip, but the
Manual/Auto mode defaults (Bot.set_mode, on every walk start/stop) wrote auto_combat=True straight back — picking Run
again mid-walk (stop -> manual, start -> auto) put Combat on and it fought a giant war dog. A Run / Sneak trip now pins
Combat until the trip is over; without one, the mode defaults work as before."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.app import App
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.on_settings_changed = lambda: None
b = s.bot
st.ignore_mode_defaults = False
st.mode_defaults = {"manual": {"auto_combat": True, "auto_heal": True}, "auto": {"auto_combat": True, "auto_heal": True}}

# no Run trip: the mode defaults still switch Combat on (unchanged behaviour)
st.auto_combat = False; b._mode = "manual"
b.set_mode("auto")
check("no Run trip: auto mode default turns Combat on", st.auto_combat is True)

# a Run trip: stop/start mid-walk leaves Combat off, other defaults still apply
class Root:
    def __init__(self): self.q = []
    def after(self, ms, fn): self.q.append(fn)
class Fake:
    def __init__(self):
        self.root = Root(); self.s = s
    def combat_mode(self):
        return "run" if not st.auto_combat else "sneak" if st.sneak_by else "fight"
    def set_combat_mode(self, m, why=""):
        st.auto_combat = m != "run"; st.sneak_by = m == "sneak"
    def goto_room(self, key): b.walking = True
for name in ("run_to_room", "_run_trip_watch"):
    setattr(Fake, name, getattr(App, name))
a = Fake()
st.auto_combat = True; st.sneak_by = False; st.auto_heal = False
a.run_to_room((16, 1743))
check("Run: Combat off", st.auto_combat is False)
b._mode = "auto"
b.set_mode("manual"); b.set_mode("auto")          # Run picked again mid-walk: stop + start
check("Run trip: walk stop/start keeps Combat off", st.auto_combat is False)
check("Run trip: other mode defaults still apply", st.auto_heal is True)
a._run_trip["t"] -= 10
a.root.q.pop(0)()
check("still walking: Run trip still on", a._run_trip and st.auto_combat is False)
b.walking = False; b.set_mode("manual")            # trip over (stop sets manual first)
check("trip end's stop: Combat left for the trip to put back", st.auto_combat is False)
a.root.q.pop(0)()
check("trip over: Combat back to Fight, pin off", st.auto_combat is True and not getattr(b, "run_pin", False))
st.auto_combat = False; b._mode = "manual"
b.set_mode("auto")
check("after the trip: mode defaults work again", st.auto_combat is True)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
