"""Hunt 12-20 (roomid_twins): Omniverse Dragon Nest, omniv1 12-20 00:00:44 (trace Stock-Miserable-20261219-170805).
Every nest room is 'Magma River, Dragon Nest'. Step 13 'w' 7/1372 -> 7/1371; the board then showed 7/1371 twice more
by itself, the second time just after step 14's 'se' went out but BEFORE the board echoed 'se' back. That display was
read as the answer to 'se' (7/1370 expected, didn't fit -> 'stayed in 7/1371'), the walker said "Resynced to step 14/19"
and sent 'se' a second time ('There is no exit in that direction!'). On a board that echoes what we type, a room shown
before our move's echo can't be that move's answer: the move stays queued for the room that comes after the echo."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
config.DATA_DIR = tempfile.mkdtemp(); config.BOARDS_DIR = os.path.join(config.DATA_DIR, "boards")
from mudpilot.session import Session
from mudpilot.ansi import Style
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.board = "Main"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
g = s.state
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
CY, PR = Style(6, True), Style()
NEST = "Magma River, Dragon Nest"
def room(exits, extra=()):
    s._line([(NEST, CY)])
    for e in extra:
        s._line([(e, Style(5))])
    s._line([("Obvious exits: " + exits, Style(2))])
    s._line([("[HP=288/MA=62]:", PR)])
def echo(cmd):
    s._line([(cmd, PR)])
def moves():
    return [e for e in g.pending if e[0] == "move"]

# the board echoes our commands (seen a few times first)
g.candidates = [(7, 1374)]
g.note_command("sw"); echo("sw"); room("south, northeast")
g.note_command("s"); echo("s"); room("north, west", ["Also here: baby red dragon."])
check(f"walked 7/1374 -> 1373 -> 1372 ({g.candidates})", g.candidates == [(7, 1372)])
g.note_command("par"); echo("par")
g.note_command("w"); echo("w")
room("east, southeast")                       # the move's answer
check(f"W -> 7/1371 ({g.candidates})", g.candidates == [(7, 1371)])
room("east, southeast")                       # shown again by itself
check(f"...a repeat display keeps 7/1371 ({g.candidates})", g.candidates == [(7, 1371)])
g.note_command("se")                          # step 14 goes out...
room("east, southeast", ["Also here: Tommy, Dimebag."])   # ...and 7/1371 shows once more before the board echoes 'se'
check(f"the display before 'se' is echoed isn't its answer: still 7/1371 ({g.candidates})", g.candidates == [(7, 1371)])
check(f"...and 'se' is still waiting for its room ({moves()})", len(moves()) == 1 and moves()[0][1] == "SE")
echo("se")
room("south, northeast, northwest")
check(f"the real answer -> 7/1370 ({g.candidates})", g.candidates == [(7, 1370)])
check(f"...nothing left waiting ({list(g.pending)})", not moves())

# a move whose answer really is the same room (after the echo) still reads as 'stayed', as before
g.candidates = [(7, 1371)]
g.pending.clear()
g.note_command("se"); echo("se")
room("east, southeast")
check(f"after the echo: the move's answer, stayed in 7/1371 ({g.candidates})", g.candidates == [(7, 1371)])
check(f"...and the move isn't kept waiting ({list(g.pending)})", not moves())

# a board that never echoes: unchanged (the display is the move's answer)
s2 = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s2._no_log_file = True
g2 = s2.state
g2.candidates = [(7, 1371)]
g2.note_command("se")
s2._line([(NEST, CY)]); s2._line([("Obvious exits: east, southeast", Style(2))]); s2._line([("[HP=288/MA=62]:", PR)])
check(f"no-echo board: the move is answered as before ({list(g2.pending)})", not [e for e in g2.pending if e[0] == "move"])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
