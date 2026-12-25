"""12-23 report (a follower, Search each room on): it searched the moment it walked in behind the leader while the
game kept saying 'Why don't you slow down for a few seconds?' — the search queued ahead of its attack and the fight
was over before the attack went. Now: Search each room holds 4 s after the game says we're too fast, and a follower
lets a room settle 1.2 s before searching (its monsters show and a fight goes first). Leading/walking: unchanged."""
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


plain = [k for k, r in w.rooms.items() if not any(e.kind == "hidden" for e in r.exits.values())][:4]
st.auto_search = True
st.search_count = 1
g.view = RoomView("Elder Darkwood Grove", {"N", "S"}, [], [], [], time.time())

# leading / solo: first search straight away, as before
g.candidates = [plain[0]]
sent.clear()
check(f"solo: searches at once", b.misc_tick() and sent == ["search"])
b._search_line("Your search revealed nothing.")
sent.clear(); b.misc_tick()

# the game says we're too fast: the next room's search waits 4 s
b.note_line("Why don't you slow down for a few seconds?")
g.candidates = [plain[1]]
sent.clear()
check(f"'slow down' → no search yet, the walk waits ({sent})", b.misc_tick() and "search" not in sent)
b._too_fast_at = time.time() - 4.1
sent.clear()
check(f"…4 s later the search goes", b.misc_tick() and sent == ["search"])
b._search_line("Your search revealed nothing.")
sent.clear(); b.misc_tick()
b.note_line("You are typing too quickly - command ignored")
check("'typing too quickly' also holds it", time.time() - b._too_fast_at < 1)
b._too_fast_at = 0

# following the party leader: a fresh room settles 1.2 s first, and nothing waits on it
g.party = {"Dimebag": {}, "Mayhem": {}}
b.x.leading = lambda: False
g.candidates = [plain[2]]
b._room_at = (g.room, time.time())
sent.clear()
check(f"following: just in → no search yet, the tick goes on ({sent})", not b.misc_tick() and "search" not in sent)
b._room_at = (g.room, time.time() - 1.3)
sent.clear()
check(f"following: 1.2 s later it searches", b.misc_tick() and sent == ["search"])
b._search_line("Your search revealed nothing.")
sent.clear()
check(f"following: …then a look ({sent})", b.misc_tick() and sent == [""])
sent.clear()
check(f"following: still once a room ({sent})", not b.misc_tick() and "search" not in sent)

# a monster we'd fight walked in meanwhile: no search (the blocker check sees it once the room has settled)
g.candidates = [plain[3]]
b._room_at = (g.room, time.time())
sent.clear(); b.misc_tick()
check("following: the settle wait sends nothing", "search" not in sent)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
