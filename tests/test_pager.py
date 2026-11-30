"""Screen pauses on other boards (2026-11-30, a public player on the Linux build: "Is there a trick to having it deal with
screen pauses? I've tried putting it in the auto response prompt but it doesn't seem to do it. Also, the browser gets stuck
... just displaying the last line of the screen and not scrolling"). A pager arrives with no newline: after half a second
it goes to your triggers / logon steps, and one nothing answered gets Enter or N by itself. CR-wiped pagers don't run
into the next line. A full-screen page's bottom row scrolls, and plain scrolling text ends the page."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.ansi import AnsiStream, plain
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None
check("on by default", st.answer_pagers)
s = Session(st); s._no_log_file = True
sent = []
class Sock:
    def sendall(self, b): sent.append(b.decode("cp437").rstrip("\r\n"))
    def shutdown(self, *a): pass
    def close(self): pass
s.telnet.sock = Sock()
lines = []
s.on_line = lambda segs: lines.append(plain(segs))

def feed(txt, idle=True):
    del sent[:]
    s.telnet.events.put(("data", txt))
    s.poll()
    if idle:
        s._idle_partial_tick(time.time() + 0.6)
    return list(sent)

check("(N)onstop pager -> N", feed("Welcome to the board\r\n(N)onstop, (Q)uit, or (C)ontinue? ") == ["N"])
check("not answered twice", feed("", idle=True) == [])
feed("\r" + " " * 40 + "\r", idle=False)
check(f"CR-wiped pager leaves nothing ({s.ansi.partial_text()!r})", s.ansi.partial_text() == "")
feed("Next line\r\n", idle=False)
check(f"next line doesn't run on after the pager ({lines[-1]!r})", lines[-1] == "Next line")
check("-- More -- -> Enter", feed("Line 2\r\n-- More -- ") == [""])
feed("\r\x1b[K", idle=False)
check("CR + erase-line wipes it", s.ansi.partial_text() == "")
check("[Hit Return] -> Enter", feed("[Hit Return]") == [""])
feed("\r\n", idle=False)
check("not before half a second", feed("Press any key to continue", idle=False) == [])
feed("\r\n", idle=False)
check("a whole line saying 'press enter to continue' isn't a pause", feed("Bob gossips: press enter to continue\r\n") == [])
feed("[HP=100/MA=50]:", idle=False)
del sent[:]
s._idle_partial_tick(time.time() + 0.6)
check("Paradigm's prompt left hanging: nothing", sent == [])
feed("\r\n", idle=False)
check("a yes/no question isn't answered", feed("Delete your character? (y/N) ") == [])
feed("\r\n", idle=False)

s.user_typing = lambda: True
check("not while you're typing", feed("-- More --") == [])
s.user_typing = lambda: False
feed("\r\n", idle=False)
st.answer_pagers = False
check("box off: left alone", feed("-- More --") == [])
feed("\r\n", idle=False)
st.answer_pagers = True

# your own (repeating) trigger sees the hanging line — it used to see finished lines only
st.triggers = list(st.triggers) + [{"match": "Hit RETURN", "send": "x"}]
check("your repeating trigger fires on the pause (no extra Enter)", feed("[Hit RETURN]") == ["x"])
feed("\r\n", idle=False)
check("...and again next time", feed("[Hit RETURN]") == ["x"])
check("...not again when the line finishes", feed("\r\n", idle=False) == [])
# a 'once' logon step answers at once: no second answer half a second later
st.logon_steps = [{"match": "More?", "send": "Y"}]
r = feed("More? ")
check(f"logon step answered, nothing extra ({r})", r == ["Y"])
feed("\r\n", idle=False)

# CR overwrite on the line stream
a = AnsiStream()
a.feed("abcdef\rXY")
check(f"CR overwrites from the left ({a.partial_text()!r})", a.partial_text() == "XYcdef")
out = a.feed("\r\n")
check("...and finishes as one line", plain(out[0]) == "XYcdef")
out = a.feed("[HP=10/MA=5]:\x1b[79D\x1b[KYou rest.\r\n")
check(f"Paradigm's prompt tidy unchanged ({plain(out[0])!r})", plain(out[0]) == "[HP=10/MA=5]:You rest.")
out = a.feed("one\n\rtwo\n\r")
check("LF CR line ends", [plain(x) for x in out] == ["one", "two"])

# Worldgroup "Live The Insanity" (the player's screenshot, 0.8.227.16): the pager, then the board backs over it -
# '(N)onstop, (Q)uit, or (C)ontinue?g:1p-WG3NT!  Type /MAJORMUD to play!' ran together on one line
PG = "(N)onstop, (Q)uit, or (C)ontinue?"
for name, wipe in (("backspaces", "\b \b" * len(PG)), ("ESC[nD ESC[K", f"\x1b[{len(PG)}D\x1b[K"),
                   ("CR ESC[K", "\r\x1b[K"), ("CR spaces CR", "\r" + " " * len(PG) + "\r"),
                   ("ESC[2K CR", "\x1b[2K\r"), ("ESC[2J ESC[H", "\x1b[2J\x1b[H")):
    a = AnsiStream()
    a.feed("##### UPCOMING BIRTHDAYS #####\r\n" + PG)
    out = a.feed(wipe + "Type /MAJORMUD to play!\r\n")
    got = [plain(x) for x in out if plain(x).strip()]
    # (a screen clear + home ends the pager's line as it was: fine, as long as nothing runs on)
    check(f"pager wiped by {name}: next line alone ({got})", got[-1:] == ["Type /MAJORMUD to play!"] and
          all(g in (PG, "Type /MAJORMUD to play!") for g in got))
a = AnsiStream()
out = a.feed("Hello world\x1b[5DWORLD\r\n")
check(f"cursor-left then text writes over ({plain(out[0])!r})", plain(out[0]) == "Hello WORLD")
out = a.feed("[HP=10/MA=5]:\x1b[79D\x1b[KYou rest.\r\n")
check(f"...but never over Paradigm's prompt ({plain(out[0])!r})", plain(out[0]) == "[HP=10/MA=5]:You rest.")
check("the Worldgroup pager -> N", feed("##### UPCOMING BIRTHDAYS #####\r\n" + PG) == ["N"])
feed("\b \b" * len(PG), idle=False)
check("...gone after the board wipes it", s.ansi.partial_text() == "")

# the status bar's 'Disconnected' (the last Disconnect's stop reason) is cleared by the next connect
import socket
s.bot.status = "Disconnected"
srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(1)
s.telnet.sock = None
s.connect("127.0.0.1", srv.getsockname()[1])
check(f"status after reconnect isn't 'Disconnected' ({s.bot.status})", not s.bot.status.startswith("Disconnected"))
s.telnet.close(); srv.close()

# full-screen page: the bottom row scrolls; plain scrolling text ends the page
a = AnsiStream()
a.feed("\x1b[2J\x1b[5;10HMain menu\x1b[24;1HSelection: ")
check("absolute cursor moves: a page", a.screen.active)
for k in range(5):
    a.feed(f"\r\nLine {k}")
rows = a.screen.text_rows()
check(f"bottom row scrolls ({rows[-2:]})", rows[-1] == "Line 4" and rows[-2] == "Line 3")
check("still the page after a few lines", a.screen.active)
for k in range(5, 12):
    a.feed(f"\r\nLine {k}")
check("a screenful of scrolling text: page over", not a.screen.active)
a.feed("\x1b[3;1Hx")
check("cursor placing again: a page again", a.screen.active)
# the player's follow-up: "piling up text on the last line ... it doesn't clear the screen when the bbs sends that code"
a.feed("\x1b[25;1H" + "x" * 80 + "y" * 80 + "z" * 10)
rows = a.screen.text_rows()
check(f"text wrapping off the bottom row scrolls ({rows[-3:]})", rows[-3:] == ["x" * 80, "y" * 80, "z" * 10])
a.feed("\x0cMenu")
check("form feed clears the page + home", a.screen.text_rows()[0] == "Menu" and not any(a.screen.text_rows()[1:]))
a.feed("\x1b[2J\x1b[HMain")
check("ESC[2J ESC[H clears + home", a.screen.text_rows()[0] == "Main" and not any(a.screen.text_rows()[1:]))
b = AnsiStream()
out = b.feed("old text\x0cNew menu\r\n")
check(f"form feed ends the line and asks for a clear ({[plain(x) for x in out]})",
      [plain(x) for x in out] == ["old text", "New menu"] and b.clear_requested)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
