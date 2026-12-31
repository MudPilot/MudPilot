"""0.8.331 (player report "running past the monster I'm supposed to be scripting"): on the CaveWorm loop, running from
the cave worm twice marked it too strong for 30 minutes, so every lap walked past it. A room of the loop you're running
is never marked; a room off the loop (or a Go to) still is."""
import os, sys, time, types
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
b = s.bot
worm = s.world.monster_names.get("cave worm") or {"name": "cave worm"}
room = (1, 866)
b.st.view = types.SimpleNamespace(monsters=[("fierce cave worm", worm)], name="Dark Cave")

def two_runs(at):
    b._too_strong, b._runs = {}, {}
    s.world.user_avoid = None
    b._note_run(at); b._note_run(at)

step = lambda r: types.SimpleNamespace(room=r)
loop = types.SimpleNamespace(title="CaveWorm-1 866", steps=[step((1, 865)), step(room)])

b.loop, b.path = True, loop
two_runs(room)
check("looping: the worm in a loop room isn't marked too strong", not b._too_strong_mob(worm))
check("…its room isn't gone round", room not in (s.world.user_avoid or ()))
check("…and the log says why", any("it's on your loop" in l for l in logs))

two_runs((1, 900))
check("looping: a room off the loop still gets marked", b._too_strong_mob(worm) and (1, 900) in s.world.user_avoid)

b.loop, b.path = False, types.SimpleNamespace(title="Go to Dark Cave", steps=[step(room)])
two_runs(room)
check("a Go to: still marked (dockhands, the Chrono Lord)", b._too_strong_mob(worm))

b.loop, b.path = True, types.SimpleNamespace(title="CaveWorm-1 866", steps=[step(None)])
two_runs(room)
check("a loop whose rooms aren't known yet: not marked", not b._too_strong_mob(worm))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
