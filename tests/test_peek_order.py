"""Grimor (0.8.227.20, report 2026-12-02): "Hears movement to the down - looks down - then tries to attack mob in room
that was looked in, but it is of course not present in the current room". The bot's Enter and the sound's 'l d' were
both waiting; the room below (Newhaven, Arena 1/2155: Bemir, big giant rat; exits up) came back first, was taken as
ours, and the bot sent 'a big giant rat' twice ('Your command had no effect.'), while our real room (1/2150) went down
as the peek. Which answer is which is now told by name + exits, not just by the order sent."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Grimor"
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
      f"Obvious exits: closed door north, up, down\r\n" + P)
DOWN = (f"\r\n{E}[1;36mNewhaven, Arena{E}[0m\r\n    This huge room  has been carved into the earth in a crude-like fashion.\r\n"
        f"You notice 704 silver nobles, 1894 copper farthings here.\r\n"
        f"Also here: Bemir, big giant rat.\r\nObvious exits: up\r\n" + P)

def setup():
    g.pending.clear()
    g.candidates = [(1, 2150)]
    rx(UP)                                       # an unasked display of where we are
    g.candidates = [(1, 2150)]

# 1. Grimor's order: Enter + 'l d' sent, the room below answers first
setup()
g.note_command("")
g.note_command("l d")
rx(DOWN)
check(f"room below first: not taken as ours (view {g.view.name} {sorted(g.view.exits)}, {g.view.monsters})",
      not any("rat" in w for w, _r in g.view.monsters) and g.view.exits == {"N", "U", "D"})
check("…it's the peek", g.peek_view is not None and any("rat" in w for w, _r in g.peek_view.monsters))
check(f"…still in 1/2150 ({g.candidates})", g.candidates == [(1, 2150)])
rx(UP)
check(f"our room after it: taken as ours, pending empty ({list(g.pending)})",
      g.view.exits == {"N", "U", "D"} and not g.view.monsters and not g.pending)

# 2. the usual order still works
setup()
g.peek_view = None
g.note_command("")
g.note_command("l d")
rx(UP)
check("Enter answered first: our room", g.view.exits == {"N", "U", "D"} and not g.view.monsters)
rx(DOWN)
check("…then the peek", any("rat" in w for w, _r in g.peek_view.monsters) and not g.view.monsters
      and g.candidates == [(1, 2150)])

# 3. a peek alone: unchanged
setup()
g.peek_view = None
g.note_command("l d")
rx(DOWN)
check("peek alone: kept apart", g.peek_view is not None and not g.view.monsters and g.candidates == [(1, 2150)])

print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
