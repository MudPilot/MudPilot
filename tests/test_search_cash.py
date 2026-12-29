"""Grimor, 2026-12-02: 'search' answered 'You notice 356 silver nobles here.' with Get cash on, but the look after it
doesn't list hidden coins (they stay hidden), so loot() never saw them. A search answer now counts as items in that
room for loot()."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
from mudpilot.ansi import Style
st = config.Settings(); st.save = lambda: None; st.my_name = "Grimor"; st.loot_cash = True; st.auto_loot = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet.sock = object()
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
b, g = s.bot, s.state
g.level = 1
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


def line(t):
    g.feed_line([(t, Style())])


g.candidates = [(1, 33)]
g.view = RoomView("Docks", {"N", "S", "E", "W"}, [], [], [], time.time())
g.view_seq += 1
sent.clear(); b.loot()
check(f"nothing in view: nothing asked ({sent})", not sent)
# the search answer, then the next prompt, then the re-look that doesn't list the coins
line("[HP=38/MA=8]:search")
line("You notice 356 silver nobles here.")
g.feed_partial("[HP=38/MA=8]:")
check(f"search find noted ({getattr(g, 'search_found', None)})",
      (getattr(g, "search_found", None) or {}).get("items") == [(356, "silver nobles")])
g.view = RoomView("Docks", {"N", "S", "E", "W"}, [], [], [], time.time())
g.view_seq += 1
sent.clear(); b.loot()
check(f"picks up the silver the search found ({sent})", "get 356 silver nobles" in sent)
g.view_seq += 1
sent.clear(); b._loot_wait = None; b.loot()
check(f"asked once, not every look ({sent})", not any("silver" in c for c in sent))
# 'search north' misses and room displays aren't finds
g.search_found = None
line("[HP=38/MA=8]:search north")
line("You notice nothing different.")
g.feed_partial("[HP=38/MA=8]:")
check("'You notice nothing different.' isn't a find", not g.search_found)
# another room: an old find there is not picked up here
line("You notice 5 copper farthings here.")
g.feed_partial("[HP=38/MA=8]:")
g.candidates = [(1, 34)]
g.view = RoomView("Docks", {"N", "S"}, [], [], [], time.time())
g.view_seq += 1
sent.clear(); b._loot_wait = None; b.loot()
check(f"a find in another room isn't asked for here ({sent})", not any("copper" in c for c in sent))
# Get cash off: left alone
st.loot_cash = False
g.candidates = [(1, 33)]
line("You notice 9 silver nobles here.")
g.feed_partial("[HP=38/MA=8]:")
g.view_seq += 1
sent.clear(); b._loot_wait = None; b.loot()
check(f"Get cash off: left ({sent})", not any("silver" in c for c in sent))
# report 12-29: two searches answered before the 'get'; the crowns already picked up were asked for again
st.loot_cash = True
g.candidates = [(1, 311)]
g.search_found = None; b._search_taken = 0
line("[HP=104/104]:search")
line("You notice 3 gold crowns, 61 silver nobles, icy scroll here.")
g.feed_partial("[HP=104/104]:")
g.view = RoomView("Common Room", {"N", "S"}, [], [], [], time.time()); g.view_seq += 1
sent.clear(); b._loot_wait = None; b.loot()
check(f"crowns asked for ({sent})", "get 3 gold crowns" in sent)
line("[HP=104/104]:search")
line("You notice 3 gold crowns, 61 silver nobles, icy scroll, hooded mask here.")
g.feed_partial("[HP=104/104]:")
line("You picked up 3 gold crowns")
g.feed_partial("[HP=104/104]:")
g.view = RoomView("Common Room", {"N", "S"}, [], [], [], time.time()); g.view_seq += 1
sent.clear(); b._loot_wait = None; b.loot()
check(f"crowns not asked for again after the pickup ({sent})", not any("crowns" in c for c in sent))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
