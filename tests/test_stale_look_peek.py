"""Dan, 12-16 (Omni, Dimebag in the nanati maze): a look the game never answered sat at the front of the queue; a peek
('l e', on "You hear movement to the east") went in behind it, the room next door came back and was taken as ours —
'aa thin nanati shadow' / 'aa small nanati bladesman' for minutes, "Your command had no effect." each time, and the
real room (Enter) read as the peek. A look / peek unanswered after 8 s is dropped."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
import mudpilot.gamestate as gs
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

CLOCK = [1_000_000.0]
class _T:
    def __getattr__(self, k): return getattr(time, k)
    def time(self): return CLOCK[0]
gs.time = _T()

st = config.Settings(); st.save = lambda: None; st.my_name = "Dimebag"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
s.log = lambda m, *a, **k: None
g = s.state

def show(lines):
    data = "\x1b[1;36m" + lines[0] + "\x1b[0;37m\r\n" + "".join(l + "\r\n" for l in lines[1:-1]) + lines[-1]
    for segs in s.ansi.feed(data):
        s._line(segs)

ours = ["White Corridor", "Also here: Tommy, Miserable.", "Obvious exits: west, northeast, southeast"]
next_door = ["White Corridor", "Also here: thin nanati shadow, nanati.", "Obvious exits: north, south, east, west"]

g.note_command("")
show(ours + ["[HP=199/MA=95]:"])
check("our room", g.view and not g.view.monsters)
# a look whose answer never comes (read with something else)
g.note_command("")
CLOCK[0] += 20
# the peek
g.note_command("l e")
show(next_door + ["[HP=199/MA=95]:"])
check(f"the room next door isn't taken as ours ({[m[0] for m in g.view.monsters]})", not g.view.monsters)
check("…it's the peek", g.peek_view and any("shadow" in m[0] for m in g.peek_view.monsters))
check("…and nothing's left waiting", not g.pending)

# a fresh look is still answered as a look (not dropped)
g.note_command("")
CLOCK[0] += 1
show(ours + ["[HP=199/MA=95]:"])
check("a look answered within a second still counts", not g.pending and g.view.name == "White Corridor")

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
