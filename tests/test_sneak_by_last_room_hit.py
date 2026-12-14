"""(report 12-13) Sneak by: a monster's swings in the room we just left (inside the 6 s 'being hit' window) mustn't
count as being attacked in the next room — it backstabbed a whipvine it had sneaked in past. A hit in this room still
fights."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Rogue"; st.auto_combat = True
s = Session(st); s._no_log_file = True
b, g = s.bot, s.state
b.log = lambda m, *a, **k: None
b._held_now = lambda: False
b._bs_pending = lambda *a: False
vine = ("whipvine", {"name": "whipvine", "abils": {}, "exp": 6000, "hp": 300})
g.max_hp = g.hp = 600
st.sneak_by = True; b.walking = True; g.sneaking = True; g.in_combat = False
g.candidates = [(16, 1400)]
g.view_seq = 1
b._attacked_at = time.time() - 3
b._attacked_room = (16, 1399)                         # the dae asp lunged in the last room
check("hit in the last room: sneaks past", b._sneak_by_filter([vine], True) == [])
g.view_seq = 2
b._attacked_room = (16, 1400)
check("hit in this room: fights", b._sneak_by_filter([vine], True) == [vine])
g.view_seq = 3
b._attacked_room = (16, 1399); g.in_combat = True
check("in combat here: fights", b._sneak_by_filter([vine], True) == [vine])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
