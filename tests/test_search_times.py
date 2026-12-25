"""Grimor, 2026-12-02: 'Search each room 2 times' searched only every 2nd room. A 2 s gap between searches meant the
next room (walked into within 2 s) got none, and the walk moved on before a room's 2nd search. Now every room gets
its first search straight away, the next goes when the last is answered (2 s at most), and the walk waits."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
st = config.Settings(); st.save = lambda: None; st.my_name = "Grimor"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
b, g, w = s.bot, s.state, s.world
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


plain = [k for k, r in w.rooms.items() if not any(e.kind == "hidden" for e in r.exits.values())][:3]
st.auto_search = True
st.search_count = 2
g.view = RoomView("River Street", {"E", "W"}, [], [], [], time.time())
NOTHING = "Your search revealed nothing."
for i, room in enumerate(plain):
    g.candidates = [room]
    sent.clear()
    held = b.misc_tick()
    check(f"room {i + 1}: first search at once, even right after the last room's ({sent})", held and sent == ["search"])
    sent.clear()
    check(f"room {i + 1}: …the walk waits for the answer", b.misc_tick() and sent == [])
    b._search_line(NOTHING)
    sent.clear()
    held = b.misc_tick()
    check(f"room {i + 1}: answered → 2nd search ({sent})", held and sent == ["search"])
    sent.clear()
    check(f"room {i + 1}: …the walk waits for its answer ({sent})", b.misc_tick() and sent == [])
    b._search_line(NOTHING)
    sent.clear()
    check(f"room {i + 1}: answered → a look ({sent})", b.misc_tick() and sent == [""])
    sent.clear()
    check(f"room {i + 1}: …and no 3rd: the walk goes on ({sent})", not b.misc_tick() and "search" not in sent)
# no answer at all: 2 s later it searches again anyway (never holds the walk for ever)
g.candidates = [plain[0]] if plain[0] != g.candidates[0] else [plain[1]]
sent.clear(); b.misc_tick()
b._cool["search"] = time.time() - 2.1
sent.clear()
check(f"no answer → 2nd search after 2 s ({sent})", b.misc_tick() and sent == ["search"])
b._search_look = time.time() - 3.1
sent.clear()
check(f"…no answer to that either → look after 3 s ({sent})", b.misc_tick() and sent == [""])
# found something on the 1st: the 2nd still goes, straight away (Dan, 2026-12-05: always all N)
g.candidates = [plain[2]] if g.candidates[0] != plain[2] else [plain[0]]
sent.clear(); b.misc_tick()
b._search_line("You notice copper amulet here.")
sent.clear()
check(f"found on the 1st → 2nd search anyway ({sent})", b.misc_tick() and sent == ["search"])
b._search_line("You notice 63 silver nobles, 381 copper farthings here.")
sent.clear()
check(f"…found on the 2nd → then the look ({sent})", b.misc_tick() and sent == [""])
# mode defaults never switch Search off (Dan, 2026-12-05: on until you turn it off)
st.mode_defaults = {"auto": {"auto_search": False, "auto_light": False}}   # (12-20: neither is a mode default)
st.auto_light = True
s.on_settings_changed = lambda: None
b._mode = "manual"; b.set_mode("auto")
check("walk starts: mode default leaves Search and Light on", st.auto_search is True and st.auto_light is True)
check("'Your search revealed nothing.' counts as a miss", b.SEARCH_NONE_RE.search(NOTHING))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
