"""Report 2026-12-30: a search turned up 1 gold crown, the walk stepped south, and 'get 1 gold crown' went out
before the next room showed — loot read the room we were leaving. While a move of ours is unanswered, loot waits."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
st = config.Settings(); st.save = lambda: None; st.my_name = "Grimor"; st.loot_cash = True; st.auto_loot = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet.sock = object()
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
b, g = s.bot, s.state
g.level = 1                                      # (silver is wanted at this level)
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


g.candidates = [(1, 1764)]
g.view = RoomView("Huge Cave", {"S", "NW"}, [], [(1, "gold crown"), (1, "black scimitar")], [], time.time())
g.view_seq += 1
# the walk sends 's' before loot got to the crown
b._expect_move(); b._step_sent_at = time.time()
g.candidates = [(1, 1763)]                       # (the tracker's typed-ahead guess)
sent.clear(); b.loot()
check(f"move unanswered: nothing picked up from the room we left ({sent})", not sent)
# the new room shows
g.view = RoomView("Huge Cave, Tunnel", {"N", "SE"}, [], [(10, "silver nobles")], [], time.time())
g.view_seq += 1
sent.clear(); b._loot_wait = None; b.loot()
check(f"new room: its own coins, not the crown ({sent})",
      "get 10 silver nobles" in sent and not any("crown" in c for c in sent))
# standing still (no move out): loot as before
g.view = RoomView("Huge Cave, Tunnel", {"N", "SE"}, [], [(2, "gold crowns")], [], time.time())
g.view_seq += 1
sent.clear(); b._loot_wait = None; b.loot()
check(f"no move out: picks up as before ({sent})", "get 2 gold crowns" in sent)
# a move that never got an answer doesn't hold loot forever
g.view = RoomView("Huge Cave, Tunnel", {"N", "SE"}, [], [(3, "gold crowns")], [], time.time())
g.view_seq += 1
b._expect_move(); b._step_sent_at = time.time() - 30
sent.clear(); b._loot_wait = None; b.loot()
check(f"a move unanswered for 30 s doesn't block loot ({sent})", "get 3 gold crowns" in sent)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
