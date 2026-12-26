"""Dan 12-25, the lady of the dark (15/290, pitch black): "Soon as you walk into a boss's room if you can't see you
should try to engage it, not wait a round for it to engage you … everybody should engage it, not just the leader.
Everybody should know that's the room we're walking into even if it is dark." A boss whose own room it is goes on the
dark room's list (so the fight logic attacks it by name) — not when its timer says it's still dead."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
import tempfile
from mudpilot import config
config.DATA_DIR = os.path.join(tempfile.mkdtemp(), "data"); os.makedirs(config.DATA_DIR)
from mudpilot import bosses as _bosses
_bosses.BOSS_FILE_OVERRIDE = os.path.join(config.DATA_DIR, "bosses.json")
from mudpilot.session import Session
from mudpilot.ansi import Style
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Tank"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
g = s.state
lady = s.world.monster_names["lady of the dark"]
def walk_in():
    g.set_room((15, 283)); g.view = None
    g.pending.append(("move", "SW", [(15, 283)]))
    s._line([("The room is pitch black - you can't see anything", Style())])
    return [n.lower() for n, _r in (g.view.monsters if g.view else [])]
mons = walk_in()
check(f"dark boss room: the lady is on the list ({mons}, room {g.candidates})", "lady of the dark" in mons)
s.bosses.record_kill(lady)
mons = walk_in()
check(f"…not when its timer says it's dead ({mons})", "lady of the dark" not in mons)
check("a dark guess doesn't count as seeing it alive", s.bosses.data[str(lady["num"])].get("dead_since"))
# a follower walked in by its leader (no move of its own)
s.bosses.data.pop(str(lady["num"]), None)
g.set_room((15, 283)); g.view = None
g.candidates = [(15, 290)]
g.pending.append(("look", None, None))
s._line([("The room is pitch black - you can't see anything", Style())])
mons = [n.lower() for n, _r in (g.view.monsters if g.view else [])]
check(f"a follower led in: the lady is on its list too ({mons})", "lady of the dark" in mons)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
