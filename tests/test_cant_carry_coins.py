"""(report 12-29) "You cannot carry that much!" to a coin 'get': the encumbrance from the last 'i' said Medium, so every
look asked for the same two piles again for 6 hours and the loop never walked on. Now the pile is left for 5 minutes and
the inventory is read again."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
from mudpilot.ansi import Style
st = config.Settings(); st.save = lambda: None; st.my_name = "Rage"; st.loot_cash = True; st.auto_loot = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet.sock = object()
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
b, g = s.bot, s.state
b.log = lambda m, *a, **k: None
g.level = 3
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


def line(t):
    g.feed_line([(t, Style())])
    b.note_line(t)


def look():
    g.view = RoomView("Warehouse Loft", {"N", "W"}, [], [(88, "silver nobles"), (147, "copper farthings")], [],
                      time.time())
    g.view_seq += 1


g.candidates = [(1, 1327)]
g.enc = (2500, 4800, "Medium", 52)
look()
sent.clear(); b._loot_wait = None; b.loot()
check(f"asks for both piles ({sent})", "get 88 silver nobles" in sent and "get 147 copper farthings" in sent)
sent.clear()
line("You cannot carry that much!")
line("You cannot carry that much!")
check(f"inventory read again ({sent})", sent.count("i") == 1)
look()
sent.clear(); b._loot_wait = None; b.loot()
check(f"next look: not asked again ({sent})", not any(c.startswith("get") for c in sent))
# a pickup that works is unaffected
g.candidates = [(1, 1328)]
look()
sent.clear(); b._loot_wait = None; b.loot()
line("You picked up 88 silver nobles")
check(f"another room: asked ({sent})", "get 88 silver nobles" in sent)
check("a pickup leaves nothing marked", (g.room, "silver") not in b._no_coin)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
