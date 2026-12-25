"""(report 12-25, 0.8.312) An update restarted the moment the first of three dark-elf soldiers died: *Combat Off*
empties the room's monster list until the next look, so the control folder's 'hostile monster here?' check saw an
empty room and closed. Now a restart waits for the look that follows a fight (up to POST_FIGHT_LOOK_SECS)."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, control
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda *a, **k: None; st.my_name = "Grimor"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
s.log = lambda m, *a, **k: None
s.send = lambda c, from_bot=False: None
line = lambda t: g.feed_line([(t, None)])
soldier = w.monster_names.get("dark-elf soldier")
check("dark-elf soldier is in the map data and hostile", soldier is not None and b.hostile(soldier))

tmp = tempfile.mkdtemp()
box = control.ControlBox(s, folder=os.path.join(tmp, "control"))
fired = []
box.on_restart = lambda: fired.append(1)
os.environ["MUDPILOT_LAUNCHER"] = "1"
req = os.path.join(box.dir, "restart.request")
open(req, "w").close()

g.view = RoomView("Town Gates, Archway", ["north", "south"])
g.view.monsters = [("fierce dark-elf soldier", soldier), ("angry dark-elf soldier", soldier),
                   ("tall dark-elf soldier", soldier)]
g.view_seq += 1
line("*Combat Engaged*")
box._next_check = 0; box.tick()
check("fighting: restart waits", not fired)
for t in ("You slam fierce dark-elf soldier for 81 damage!",
          "The dark-elf takes one last swing at you, and dies with a growl.",
          "You gain 1200 experience.", "*Combat Off*"):
    line(t)
check(f"out of combat, the list emptied until the next look ({g.view.monsters})",
      not g.in_combat and not g.view.monsters and g.need_refresh)
box._next_check = 0; box.tick()
check("just after the first kill, before the look: restart waits", not fired and os.path.exists(req))

# the look shows two soldiers still here: the hostile check holds it
g.view = RoomView("Town Gates, Archway", ["north", "south"])
g.view.monsters = [("angry dark-elf soldier", soldier), ("tall dark-elf soldier", soldier)]
g.view_seq += 1; g.need_refresh = False
box._next_check = 0; box.tick()
check("the look shows two soldiers: still waits", not fired)

# all dead, looked again: restarts
g.view = RoomView("Town Gates, Archway", ["north", "south"]); g.view_seq += 1
line("*Combat Off*")
box._next_check = 0; box.tick()
check("last one dead, no look yet: waits", not fired)
g.need_refresh = False
box._next_check = 0; box.tick()
check("room looked at and clear: restarts", fired == [1])

# a look that never comes doesn't hold it for ever
fired.clear(); open(req, "w").close(); box._asked_at = 0
line("*Combat Off*")
g.combat_off_at = time.time() - control.POST_FIGHT_LOOK_SECS - 1
box._next_check = 0; box.tick()
check("no look 10 s after the fight: restarts anyway", fired == [1])
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
