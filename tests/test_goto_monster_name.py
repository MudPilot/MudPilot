"""12-13: '@goto necromancer' walked to a Catacombs room (9/1129) that an imported Rooms.md line called "Necromancer",
not to the necromancer (9/1431). Dan: the monster's exact name goes to the monster, not a room named after it."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
s.send = lambda c, from_bot=False: None
r = s.remote
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


went = []
r._goto_bg = lambda who, key, label: went.append(key) or "ok"
s.known_rooms = lambda: [("Catacombs", "Necromancer", (9, 1129))]
s.state.candidates = [(9, 1010)]
w = s.world
check("Stock map has the necromancer at 9/1431", any(k == (9, 1431) for m in w.search_monsters("necromancer")
                                                      for k, _h in w.monster_rooms(m["num"])))
r.c_goto("Dimebag", "necromancer")
check(f"'@goto necromancer' goes to the monster, not the room named after it ({went})", went == [(9, 1431)])
went.clear()
r.c_goto("Dimebag", "Necromancer")
check(f"…any case ({went})", went == [(9, 1431)])
went.clear()
s.known_rooms = lambda: [("Town", "Bank of Godfrey", (1, 100))] if w.room((1, 100)) else []
r.c_goto("Dimebag", "catacombs, crumbling hole")
check(f"a room name still goes to the room ({went})", went and w.room(went[0]).name.lower().startswith("catacombs"))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
