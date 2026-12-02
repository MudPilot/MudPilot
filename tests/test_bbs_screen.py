"""Terminal emulation for other BBS front ends (2026-12-01 bbs_screen hunt). Streams a real terminal would show one way
are rendered into the screen model / line stream and compared: the ESC[6n logon check gets its answer, two-byte and
private escapes (ESC 7 / ESC 8, ESC ( B, ESC[=7h, ESC[!_) don't print as text or hold a prompt back, ESC[1K / ESC[2K /
ESC[J erase the right part, tabs / CHA / scroll regions / insert-delete land where they should, plain text scrolls
without a gap, and ANSI art indented with ESC[nC (Paradigm's own title screen) keeps its spaces."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.ansi import AnsiStream, plain
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

def run(*chunks):
    a = AnsiStream()
    lines = []
    for c in chunks:
        lines += [plain(l) for l in a.feed(c)]
    return a, lines, a.screen.text_rows()

# --- the ESC[6n logon check (Synchronet / Mystic) is answered through the session
st = config.Settings(); st.save = lambda: None
s = Session(st); s._no_log_file = True
sent = []
class Sock:
    def sendall(self, b): sent.append(b)
    def shutdown(self, *a): pass
    def close(self): pass
s.telnet.sock = Sock()
s.telnet.events.put(("data", "Synchronet BBS\r\n\r\n\x1b[s\x1b[255B\x1b[255C\b_\x1b[6n\x1b[u\x1b[!_\x1b[0t_\x1b[0m_"
                             "\x1b[2J\x1b[H\x0c\rLogin: "))
s.poll()
check(f"cursor position report sent ({sent})", b"\x1b[25;80R" in sent)
check(f"the prompt after it shows ({s.ansi.partial_text()!r})", s.ansi.partial_text() == "Login: ")
a, _l, _r = run("\x1b[3;7H\x1b[6n")
check("ESC[6n reports where the cursor is", a.screen.replies == ["\x1b[3;7R"])

# --- escapes that used to print / stall
a, lines, rows = run("\x1b(BHello\x1b)0 world\r\n")
check(f"ESC ( B charset picks don't print ({lines})", lines == ["Hello world"])
a, lines, rows = run("Login: \x1b(BName: ")
check(f"a prompt right after one isn't held back ({a.partial_text()!r})", a.partial_text() == "Login: Name: ")
a, lines, rows = run("\x1b[=7h\x1b[?25lHello\r\n")
check(f"private-mode CSI ESC[=7h doesn't print ({lines})", lines == ["Hello"])
a, lines, rows = run("\x1b]0;My BBS\x07Welcome\r\n")
check(f"a window-title OSC doesn't print ({lines})", lines == ["Welcome"])
a, lines, rows = run("\x1b[5;10Habc\x1b7\x1b[1;1Hxx\x1b8def")
check(f"ESC 7 / ESC 8 save and restore the cursor ({rows[4]!r})", rows[4] == " " * 9 + "abcdef" and rows[0] == "xx")
a, lines, rows = run("\x1b[3;1Habc\x1bMup")
check(f"ESC M goes up a row ({rows[1]!r})", rows[1] == "   up" and rows[2] == "abc")

# --- erasing
_a, _l, rows = run("\x1b[3;1Habcdefgh\x1b[3;4H\x1b[1K")
check(f"ESC[1K erases from the line start to the cursor ({rows[2]!r})", rows[2] == "    efgh")
_a, _l, rows = run("\x1b[3;1Habcdefgh\x1b[3;4H\x1b[2K")
check(f"ESC[2K erases the whole line ({rows[2]!r})", rows[2] == "")
_a, _l, rows = run("\x1b[3;1Habcdefgh\x1b[3;4H\x1b[K")
check(f"ESC[K erases to the end ({rows[2]!r})", rows[2] == "abc")
_a, _l, rows = run("\x1b[1;1Hline1\x1b[2;1Hline2\x1b[3;1Hline3\x1b[2;3H\x1b[J")
check(f"ESC[J erases below, not the whole page ({rows[:3]})", rows[:3] == ["line1", "li", ""])
_a, _l, rows = run("\x1b[1;1Hline1\x1b[2;1Hline2\x1b[2J")
check("ESC[2J still clears", rows[:2] == ["", ""])
_a, _l, rows = run("\x1b[3;1Habcdefgh\x1b[3;2H\x1b[3X")
check(f"ESC[3X blanks three ({rows[2]!r})", rows[2] == "a   efgh")
_a, _l, rows = run("\x1b[3;1Habcdefgh\x1b[3;2H\x1b[3P")
check(f"ESC[3P deletes three ({rows[2]!r})", rows[2] == "aefgh")

# --- placing
_a, _l, rows = run("\x1b[2;1Ha\tb\tc")
check(f"tab goes to the next stop ({rows[1]!r})", rows[1] == "a       b       c")
a, lines, rows = run("\x1b[2;1Habc\x1b[20Gx")
check(f"ESC[20G = column 20 ({rows[1]!r})", rows[1] == "abc" + " " * 16 + "x")
check(f"…in the MUD window too ({a.partial_text()!r})", a.partial_text() == "abc" + " " * 16 + "x")
_a, _l, rows = run("\x1b[2;1H" + "x" * 80 + "\r\nnext")
check("80 columns then CR LF: no blank line", rows[1] == "x" * 80 and rows[2] == "next")
_a, _l, rows = run("".join("line%d\r\n" % i for i in range(30)))
check(f"plain text scrolls with no gap ({rows[16:19]})", rows[:24] == ["line%d" % i for i in range(6, 30)])
_a, _l, rows = run("\x1b[2J\x1b[1;1HTOP\x1b[24;1HBOTTOM\x1b[2;23r\x1b[23;1H" + "".join("s%d\r\n" % i for i in range(5)))
check(f"a scroll region leaves the rows outside it ({rows[0]!r} {rows[23]!r})",
      rows[0] == "TOP" and rows[23] == "BOTTOM" and rows[17:22] == ["s0", "s1", "s2", "s3", "s4"])
_a, _l, rows = run("\x1b[1;1Ha\x1b[2;1Hb\x1b[3;1Hc\x1b[2;1H\x1b[L")
check(f"ESC[L inserts a line ({rows[:4]})", rows[:4] == ["a", "", "b", "c"])
_a, _l, rows = run("\x1b[1;1Ha\x1b[2;1Hb\x1b[3;1Hc\x1b[2;1H\x1b[M")
check(f"ESC[M deletes a line ({rows[:3]})", rows[:3] == ["a", "c", ""])

# --- the MUD window (line stream)
a, lines, rows = run("\x1b[0m\x1b[10C\x1b[35m##\x1b[5C##\r\n")
check(f"ESC[nC indents ANSI art ({lines})", lines == [" " * 10 + "##     ##"])
a, lines, rows = run("abc\x1b[255C\r\n")
check(f"a bare ESC[255C adds no trailing spaces ({lines})", lines == ["abc"])
a, lines, rows = run("ab\x1b[5C\bX\r\n")
check(f"backspace after ESC[nC ({lines})", lines == ["ab" + " " * 4 + "X"])
a, lines, rows = run("\x1b[31mab\x1b[32mcd\x1b[s\x1b[255B\x1b[255C\b_\x1b[ued\r\n")
check(f"ESC[s … ESC[u on one line drops what was drawn elsewhere ({lines})", lines == ["abcded"])
a2 = AnsiStream()
segs = a2.feed("\x1b[38;5;34mx\x1b[38;5;9my\x1b[38;2;1;2;34mz\r\n")[0]
check(f"256-colour codes aren't read as colours ({[tuple(s) for _t, s in segs]})",
      [tuple(st) for _t, st in segs] == [(None, False), (1, True)])
# Paradigm: its prompt tidy-up and chat lines come out exactly as before
a, lines, _r = run("[HP=682/MA=453]:\x1b[79D\x1b[KRevolution casts nature tap on Revolution!\r\n")
check(f"Paradigm prompt + message unchanged ({lines})", lines == ["[HP=682/MA=453]:Revolution casts nature tap on Revolution!"])
check("…and isn't a full-screen page", not a.screen.active and not a.screen.replies)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
