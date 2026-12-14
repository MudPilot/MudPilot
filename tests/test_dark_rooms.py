"""Bug hunt 2026-12-06 (dark_rooms). Stock boards (and the practice server) show a dark room as
"The room is very dark - you can't see anything" + "Obvious exits: ...". Two ways that display wiped our own room:
1. a peek ('l d' on "You hear movement to the down") into a dark room replaced our room's view with "(dark)" — the
   monsters we were about to fight were gone from the list;
2. Enter in our own dark room, mid-fight: the monster we can't see (put on the list from "The X swings at you") was
   dropped at every look, so the fight logic forgot it until it hit us again.
Paradigm's "pitch black" shows no exits line — that form is checked too (it never touched the view)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Buddy"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.send = lambda c, *a, **k: None
g = s.state

def rx(data):
    for segs in s.ansi.feed(data):
        s._line(segs)
    g.feed_partial(s.ansi.partial_text())

E = "\u001b"
P = "[HP=45/MA=10]:"
UP = (f"\r\n{E}[1;36mNewhaven, Arena{E}[0m\r\n    This huge room  has been carved into the earth with crude work- manship.\r\n"
      f"Also here: big giant rat.\r\nObvious exits: closed door north, up, down\r\n" + P)
DARK_STOCK = f"\r\nThe room is very dark - you can't see anything\r\n{E}[0;32mObvious exits: up{E}[0m\r\n" + P
DARK_PARA = f"\r\nThe room is pitch black - you can't see anything\r\n" + P

def setup():
    g.pending.clear()
    g.candidates = [(1, 2150)]
    rx(UP)
    g.candidates = [(1, 2150)]
    g.peek_view = None

# 1. peek into a dark room (stock form): our room stays ours
setup()
check("setup: the rat is in our room", any("rat" in w for w, _r in g.view.monsters))
g.note_command("l d")
rx(DARK_STOCK)
check(f"dark peek (stock): our room's view kept ({g.view.name}, {[w for w, _r in g.view.monsters]})",
      g.view.name == "Newhaven, Arena" and any("rat" in w for w, _r in g.view.monsters))
check(f"…still in 1/2150 ({g.candidates})", g.candidates == [(1, 2150)])
check("…the peek is kept apart", g.peek_view is not None and g.peek_view.name == "(dark)")
check(f"…nothing left waiting ({list(g.pending)})", not g.pending)

# 1b. Paradigm form: same
setup()
g.note_command("l d")
rx(DARK_PARA)
check(f"dark peek (Paradigm): our room's view kept ({g.view.name})",
      g.view.name == "Newhaven, Arena" and any("rat" in w for w, _r in g.view.monsters) and not g.pending)

# 1c. a move into a dark room still shows the dark (not taken for a peek)
setup()
g.note_command("d")
rx(DARK_STOCK)
check(f"move into the dark: view is the dark room ({g.view.name}, {[w for w, _r in g.view.monsters]}, {g.candidates})",
      g.view.name == "(dark)" and not g.view.monsters and g.candidates != [(1, 2150)])

# 2. fighting in our own dark room (stock form): Enter doesn't drop the monster we can't see
g.pending.clear()
g.party = {"Revolution": {}, "Buddy": {}}
g.candidates = [(8, 470)]
g.note_command("")
rx(DARK_STOCK)
rx("\r\nThe angry dark-elf sentry swings at you with their falchion!\r\n" + P)
check(f"unseen attacker on the list ({[w for w, _r in g.view.monsters]})", any("sentry" in w for w, _r in g.view.monsters))
g.note_command("")
rx(DARK_STOCK)
check(f"…Enter in the same dark room keeps it ({[w for w, _r in g.view.monsters]})", any("sentry" in w for w, _r in g.view.monsters))
rx("\r\n*Combat Off*\r\n" + P)
g.note_command("")
rx(DARK_STOCK)
# (sim_1213: in the dark *Combat Off* no longer wipes the list — the realm prints it on every re-attack, and a look can't
#  show what's still here. The dead one goes on its death line or the game's "You don't see X here!")
check(f"…after Combat Off in the dark it stays listed ({[w for w, _r in g.view.monsters]})",
      any("sentry" in w for w, _r in g.view.monsters))
rx("\r\nYou don't see angry dark-elf sentry here!\r\n" + P)
check(f"…until the game says it isn't here ({[w for w, _r in g.view.monsters]})",
      not any("sentry" in w for w, _r in g.view.monsters))
g.note_command("u")
rx(DARK_STOCK)
check(f"moving on to another dark room: empty list ({[w for w, _r in g.view.monsters]})", not g.view.monsters)

print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
