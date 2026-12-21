"""Learned ways (pathing_stock 12-20): a teleport that lands after some other command must not be learned as that
command's way. Live (Stock, 12-20 10:55): 'sys goto sil', then 'rest' / 'grhe' (a heal spell) before the teleport
came through -> "Map: learned 'grhe' from Steel Chamber, Stairwell (3/564) to Temple" — Go to could plan a heal as a
way to the temple. Also never ways: a '>name {ok}' reply (learned once on Paradigm), 'suicide' / 'reroll'."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
config.DATA_DIR = tempfile.mkdtemp()
from mudpilot.worlddb import WorldDB, clean_move
from mudpilot.session import Session
from mudpilot.ansi import Style
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True


def check(name, cond):
    global ok
    ok &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name)


st = config.Settings(); st.save = lambda: None; st.board = "Stock"
s = Session(st); s._no_log_file = True
s.world = WorldDB(os.path.join(here, "mudpilot", "bundled", "Stock.db")); s.state.world = s.world
learned = []
s.state.on_learn = [lambda a, c, b: learned.append((a, c, b))]
SRC, DST = (3, 564), (1, 2189)
FULL = {"N": "north", "S": "south", "E": "east", "W": "west", "NE": "northeast", "NW": "northwest",
        "SE": "southeast", "SW": "southwest", "U": "up", "D": "down"}


def show(k):
    r = s.world.room(k)
    s._line([(r.name, Style())])
    s._line([("Obvious exits: " + ", ".join(FULL.get(d, d) for d in r.exits if d in FULL), Style())])


def trial(cmds):
    learned.clear()
    s.state.candidates = [SRC]
    s.state._last_raw = None
    s.state._sys_sent = 0
    for c in cmds:
        s.state.note_command(c)
    show(DST)
    return list(learned)


check("set-up: 3/564 and the temple are rooms nothing else looks like",
      not s.world.look_alike(SRC) and not s.world.look_alike(DST))
got = trial(["crawl through crack"])
check(f"one typed command, then a room MME has no way to -> learned (control) {got}",
      got and got[0][1] == "crawl through crack")
got = trial(["sys goto sil", "grhe"])
check(f"'sys goto sil' then a heal, the teleport lands -> nothing learned {got}", not got)
learned.clear(); s.state.candidates = [SRC]; s.state._last_raw = None
s.state.note_command("sys goto sil"); s.state.note_command(""); show(SRC)      # the room shown again first
s.state.note_command("grhe"); show(DST)
check(f"...one heal alone after 'sys goto', room shown in between -> nothing learned {learned}", not learned)
got = trial(["rest", "grhe"])
check(f"two commands before the room came back -> nothing learned {got}", not got)
check("'>Miserable {ok}' is never a way", clean_move(">Miserable {ok}") == "")
check("'suicide' / 'reroll' are never ways", clean_move("suicide") == "" and clean_move("reroll") == "")
check("...and a saved one is not added", not s.world.add_learned((16, 12), "suicide", DST))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
