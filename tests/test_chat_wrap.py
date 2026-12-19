"""12-19, Dan: long says on Omni never reached the convo box — the game wraps them over two or three lines and the
say pattern wanted the closing quote on the first one."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
from mudpilot import chat
chat.ChatLog._write = lambda *a: None
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
c = chat.ChatLog()
for l in ['You say "it gets repaired automatically usually within an hour if its a clear', 'bug"', '[HP=293/MA=52]:']:
    c.feed(l)
check(f"two-line say joined ({c.entries[-1][1:]})", c.entries and c.entries[-1][2] == "You"
      and c.entries[-1][3] == "it gets repaired automatically usually within an hour if its a clear bug")
for l in ['You say "how i did it was used mudpilot and if it wouldn\'t get me somewhere',
          "i'd just hang relog mega and have it run me where i needed to go after", 'reporting it"']:
    c.feed(l)
check("three-line say joined", c.entries[-1][3].endswith("where i needed to go after reporting it"))
for l in ['Hog says "the traps are the worst and the walk through the fungus forest is brutal', 'lol"']:
    c.feed(l)
check("someone else's wrapped say", c.entries[-1][2] == "Hog" and c.entries[-1][3].endswith("brutal lol"))
c.feed('You say "short one"')
check("a short say still goes straight in", c.entries[-1][3] == "short one")
n = len(c.entries)
c.feed('You say "a long say that never gets its closing quote because the line got cut off by the server')
c.feed("[HP=293/MA=52]:")
check("a prompt ends a cut-off say (kept, not lost)", len(c.entries) == n + 1)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
