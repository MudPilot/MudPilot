"""12-25 report (Search each room on): the look went out with the search, came back before the search's answer
('You notice 63 silver nobles, 381 copper farthings, orange potion here.') and the walk moved on without picking any
of it up. Now the walk waits for the last search's answer (3 s at most), then looks, so loot sees what it found."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
st = config.Settings(); st.save = lambda: None; st.my_name = "Mayhem"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
b, g, w = s.bot, s.state, s.world
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


plain = [k for k, r in w.rooms.items() if not any(e.kind == "hidden" for e in r.exits.values())][:3]
st.auto_search = True
st.search_count = 1
g.view = RoomView("Darkwood Forest", {"N", "NW", "SE"}, [], [], [], time.time())
g.candidates = [plain[0]]
check(f"search goes, no look with it", b.misc_tick() and sent == ["search"])
sent.clear()
check(f"…the walk waits for the answer ({sent})", b.misc_tick() and sent == [])
check("…and a quest-flag read waits too", b._search_due())
b._search_line("You notice 63 silver nobles, 381 copper farthings, orange potion here.")
sent.clear()
check(f"found → look now ({sent})", b.misc_tick() and sent == [""])
sent.clear()
check(f"…then the walk goes on ({sent})", not b.misc_tick() and sent == [])
check("…nothing more due here", not b._search_due())
# nothing found: look and move on
g.candidates = [plain[1]]
sent.clear(); b.misc_tick()
b._search_line("Your search revealed nothing.")
sent.clear()
check(f"nothing found → look, then on ({sent})", b.misc_tick() and sent == [""] and not b.misc_tick())
# no answer at all: never holds more than 3 s
g.candidates = [plain[2]]
sent.clear(); b.misc_tick()
sent.clear()
check("no answer → still waiting under 3 s", b.misc_tick() and sent == [])
b._search_look = time.time() - 3.1
check(f"…3 s later it looks and goes on ({sent})", b.misc_tick() and sent == [""] and not b.misc_tick())
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
