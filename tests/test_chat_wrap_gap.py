"""Hunt 12-20 (sim_regress): a long chat line opens 'a wrapped piece may follow' (no ESC[K on it), and the next
non-fresh line was eaten as its second half however much later it came. Stock-board party sim (dark rooms): the
member's @where answer 'Miserable telepaths: {Silver Street, Western End - map 1 room 254; exits: …}' (85 chars),
then 3 s later the leader's look answer "[HP=..]:The room is very dark - you can't see anything" — eaten, so the
exits line came alone, was read as a nameless room, and the leader 'moved' to 15/867 on another map (Go to from
there: 'needs gold key', stopped for good). A wrapped piece comes in the same burst as its chat line."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
config.DATA_DIR = tempfile.mkdtemp(); config.BOARDS_DIR = os.path.join(config.DATA_DIR, "boards")
from mudpilot.session import Session
from mudpilot.ansi import Style, Line
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.board = "Main"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
g = s.state
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
def line(t, st_=None, fresh=False):
    ln = Line([(t, st_ or Style())]); ln.fresh = fresh
    s._line(ln)
TELE = "Miserable telepaths: {Silver Street, Western End - map 1 room 254; exits: east, north, south, west}"
DARK = "[HP=715/MA=400]:The room is very dark - you can't see anything"

# in the dark at 1/254 Silver Street, Western End (N S E W — so are the nameless 15/867 and 15/879)
g.candidates = [(1, 254)]
line(TELE)
g._chat_open_at = time.time() - 3                         # (the look's answer comes 3 s later)
g.note_command("")
line(DARK)
line("Obvious exits: north, south, east, west", Style(2))
check(f"the dark look answer 3 s after a long telepath isn't its second half: still 1/254 ({g.candidates[:3]})",
      g.candidates == [(1, 254)])
check(f"...and the view is the dark room ({g.view.name if g.view else None})", g.view and g.view.name == "(dark)")

# a real wrapped piece (same burst) is still the chat's, not game text
g.candidates = [(1, 254)]
line("Bob gossips: " + "x" * 66, fresh=True)
line("Revolution telepaths: @do drop all")
check(f"a wrapped piece in the same burst is still a continuation ({g.continuation})", g.continuation is True)
line("You are following Dimebag.", fresh=True)
check("a fresh line after it is game text again", g.continuation is False)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
