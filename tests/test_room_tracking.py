"""Room tracking hunt 2026-12-06 (party trace 12-05 09:29): 'pro' went out, then an Enter a moment later. The pro
answer cleared every waiting command — the Enter's too — so the Enter's room display (Shoreline, Sandy Beach, a
look-alike of the room next door) came back as a room nobody asked for: the tracker kept 13/355 *and* 13/356, and the
Go to asked 'pro' again 6 s later ("not sure which of 2 rooms"). 3 times in 3 days. The answer only clears what was
typed before the 'pro'."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
import queue
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
w, g = s.world, s.state
sent = []
class Tel:
    connected = True
    events = queue.Queue()
    def send_line(self, x):
        sent.append(x)
    def close(self):
        self.connected = False
s.telnet = Tel()
s._entered = True

def feed(text):
    for segs in s.ansi.feed(text):
        g.feed_line(segs)
    g.feed_partial(s.ansi.partial_text())

BEACH = "Shoreline, Sandy Beach\r\nObvious exits: north, south, east, northeast\r\n[HP=789/MA=502]:"
a, b = (13, 355), (13, 356)
check("the two beach rooms look alike (test premise)",
      w.match_room(a, "Shoreline, Sandy Beach", {"N", "S", "E", "NE"}) and
      w.match_room(b, "Shoreline, Sandy Beach", {"N", "S", "E", "NE"}))

# 1. 'pro', then Enter before the answer: the Enter's room display is ours, and pro said which room
g.set_room(a)
s.send("pro", from_bot=True)
s.send("", from_bot=True)
feed("pro\r\nPlayer ID:           177\r\nLocation:            13,355\r\nRegen Time:          4m 30s\r\n[HP=789/MA=502]:")
check(f"pro answered ({g.located and g.located[0]})", g.located and g.located[0] == a)
feed("\r\n" + BEACH)
check(f"Enter after 'pro' keeps the one room ({g.candidates})", g.candidates == [a])

# 2. a move typed before 'pro' whose answer never came (eaten) is still dropped by the answer
g.set_room(a)
g.pending.clear()
s.send("n", from_bot=True)                     # never answered
s.send("pro", from_bot=True)
feed("pro\r\nLocation:            13,355\r\n[HP=789/MA=502]:")
check(f"what was typed before 'pro' is cleared ({list(g.pending)})", not g.pending)

# 3. a step typed after 'pro' still counts as a step (not an unasked room)
g.set_room(a)
g.pending.clear()
s.send("pro", from_bot=True)
s.send("e", from_bot=True)
feed("pro\r\nLocation:            13,355\r\n[HP=789/MA=502]:")
nxt = w.neighbor(a, "E")
r = w.room(nxt) if nxt else None
if r:
    ex = ", ".join({"N": "north", "S": "south", "E": "east", "W": "west", "NE": "northeast", "NW": "northwest",
                    "SE": "southeast", "SW": "southwest", "U": "up", "D": "down"}[d]
                   for d, e in r.exits.items() if e.visible and d in ("N", "S", "E", "W", "NE", "NW", "SE", "SW", "U", "D"))
    feed(f"\r\n{r.name}\r\nObvious exits: {ex}\r\n[HP=789/MA=502]:")
    check(f"the step after 'pro' lands on {nxt} ({g.candidates})", g.candidates == [nxt])

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
