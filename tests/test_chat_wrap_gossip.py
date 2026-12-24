"""Dan, 12-23: a gossip that wrapped onto a second line showed only its first line in the Conversations box."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import chat as C
C.ChatLog._write = lambda self, *a: None
ok = True
def check(n, c):
    global ok; ok &= bool(c); print((("PASS " if c else "FAIL ") + n).encode("ascii", "replace").decode())
c = C.ChatLog()
c.feed("Dimebag gossips: who's runnin this shit show?  Clouded a few days ago thinking i was on the")
c.feed("rangers screen and wantin to know how close to good i am so i can quest :)")
c.feed("[HP=260/MA=376]:Miserable walks into the room from the east.")
check(f"wrapped gossip shows whole ({c.entries[-1][3]!r})",
      c.entries[-1][2] == "Dimebag" and c.entries[-1][3].endswith("so i can quest :)") and "on the rangers" in c.entries[-1][3])
n = len(c.entries)
c.feed("Bob gossips: this is a long gossip line that is exactly long enough to look wrapped ok")
c.feed("[HP=260/MA=376]:")
check("a long line followed by a prompt: just itself", len(c.entries) == n + 1 and c.entries[-1][3].endswith("wrapped ok"))
c.feed("Bob telepaths: one two three four five six seven eight nine ten eleven twelve thirteen")
c.feed("fourteen fifteen sixteen seventeen eighteen nineteen twenty twenty-one twenty-two twenty-three")
c.feed("twenty-four")
check(f"three-line telepath shows whole ({c.entries[-1][3]!r})", c.entries[-1][3].endswith("twenty-four"))
c.feed("Ann gossips: a long gossip that nothing comes after for a while at all, nothing at all")
time.sleep(1.0); c.flush_stale()
check("nothing behind it: goes out after a moment", c.entries[-1][2] == "Ann")
c.feed("Ann gossips: short")
check("short gossip: straight away", c.entries[-1][3] == "short")
# 12-24 (Dan): the game's next message glued onto a wrapped gangpath — 'The big baby red dragon breathes…'. A line
# the game marks as a new message (wrapped=False) is never the rest of it
c.feed("Miserable gangpaths: adding passive as an option, it'll be ready in 20 minutes", False)
c.feed("The big baby red dragon breathes dragonfire on Tommy for 52 damage! Tommy kicks big", False)
check(f"a new game message isn't glued on ({c.entries[-1][3]!r})", c.entries[-1][3].endswith("20 minutes"))
c.feed("Miserable gangpaths: kinda suprised i havent done that already.  Clearly i havent", False)
c.feed("scripted rhudaur or pyramid yet", True)
check(f"a real wrapped piece still joins ({c.entries[-1][3]!r})", c.entries[-1][3].endswith("pyramid yet"))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
