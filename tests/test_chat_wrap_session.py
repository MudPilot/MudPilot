"""Report 12-25: "gangpath sent by me is cut off ... in conversation history". The game wraps a long gangpath onto a
second line; GameState marks that piece a continuation (no ESC[K before it) and Session._line returned before the
convo box saw it, so Conversations showed only the first line (the 0.8.311 chat-wrap fix only worked in unit tests).
Through the real Session line path: the wrapped piece joins the entry; game text after it doesn't."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
config.DATA_DIR = tempfile.mkdtemp(); config.BOARDS_DIR = os.path.join(config.DATA_DIR, "boards")
from mudpilot import chat as C
C.ChatLog._write = lambda self, *a: None
from mudpilot.session import Session
from mudpilot.ansi import Style, Line
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.board = "Main"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
try:
    s.telnet.connected = True
except Exception:
    type(s.telnet).connected = property(lambda self: True)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print((("PASS " if c else "FAIL ") + n).encode("ascii", "replace").decode())
def line(t, fresh=False):
    ln = Line([(t, Style())]); ln.fresh = fresh
    s._line(ln)
def last():
    return s.chat.entries[-1] if s.chat.entries else None

line("Mayhem gangpaths: heading back to the crypt now, wait for me at the entrance... then we", fresh=True)
line("can do the tomb loop together")
check(f"the wrapped piece was a continuation ({s.state.continuation})", s.state.continuation is True)
line("[HP=186/MA=105]:", fresh=True)
e = last()
check(f"gangpath shows whole ({e and e[3]!r})", e and e[1] == "gangpath" and e[2] == "Mayhem"
      and e[3].endswith("tomb loop together") and "entrance... then we" in e[3])
n = len(s.chat.entries)

line("Bob gossips: a three line gossip one two three four five six seven eight nine ten eleven", fresh=True)
line("twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty twenty-one twenty")
line("the end")
e = last()
check(f"three-line gossip shows whole ({e and e[3]!r})", len(s.chat.entries) == n + 1 and e[3].endswith("the end"))

# a long line, then a fresh game line: nothing glued on
line("Ann gangpaths: adding passive as an option, it'll be ready in twenty minutes or so ok", fresh=True)
line("The big baby red dragon breathes dragonfire on Tommy for 52 damage!", fresh=True)
time.sleep(0.9); s.chat.flush_stale()
e = last()
check(f"a fresh game line isn't glued on ({e and e[3]!r})", e and e[2] == "Ann" and e[3].endswith("or so ok"))

# a continuation with nothing open in the convo box (a short chat line opened by ESC[K) isn't a new entry
n = len(s.chat.entries)
line("Zed gangpaths: hi", fresh=True)
line("Revolution telepaths: @do drop all")
check(f"a padded piece isn't read as its own telepath ({[x[2] for x in s.chat.entries[n:]]})",
      [x[2] for x in s.chat.entries[n:]] == ["Zed"])

print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
