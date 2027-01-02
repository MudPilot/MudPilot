"""01-02 report: a run from the gigantic black ooze sent 'bg @panic' to a travel party that isn't a gang, every run.
After "You are not in a gang at the present!" gangpath messages are skipped (for 10 minutes)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None
s = Session(st); b = s.bot
sent = []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = T(); s._want_connected = True
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
x = b.x
x.say_party("@panic")
check(f"first gangpath goes out ({sent})", any(c.startswith("bg @panic") for c in sent))
x.note_line("You are not in a gang at the present!")
sent.clear(); x.say_party("@panic")
check(f"not in a gang -> no more bg ({sent})", not any(c.startswith("bg") for c in sent))
x._no_gang_until = time.time() - 1
sent.clear(); x.say_party("@panic")
check(f"after the wait it tries again ({sent})", any(c.startswith("bg @panic") for c in sent))
# the line without a bg just sent (someone else's gangpath attempt, or a typed one long ago) doesn't count
x._no_gang_until = 0; x._bg_sent_at = time.time() - 60
x.note_line("You are not in a gang at the present!")
sent.clear(); x.say_party("hi")
check(f"stale 'not in a gang' line ignored ({sent})", any(c.startswith("bg hi") for c in sent))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
