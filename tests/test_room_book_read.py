"""12-19 report (Stock board, Black Ice Cavern loop): the walk stopped in the Tower bedroom (10/235) with "no book left
for 'read book'" — 'read book' was never sent. The red book lies on the nightstand: the map's '@read book' exit is a
room command that needs nothing in the pack, but 'book' is also an item name, so the step was held for a pack check.
Now: a map room command that needs no item isn't an item step; a carried-item step (levitation potion) still is."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def __init__(self): self.sent = []
    def send_line(self, x): self.sent.append(x)
    def close(self): pass
st = config.Settings(); st.save = lambda: None; st.my_name = "Hog"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
s.telnet = Tel(); s._entered = True
b, g = s.bot, s.state
sent = s.telnet.sent
stopped = []
b.stop = lambda why="": stopped.append(why)

check("'book' is an item name on this map", "book" in s.world.item_names)
g.candidates = [(10, 235)]
check(f"in the Tower bedroom ({g.room})", tuple(g.room or ()) == (10, 235))
check("'read book' here is a room command, not an item use", b._item_use("read book") is None)
g.carrying = "lantern, dwarven ale, green keyring"
sent.clear()
check("no book in the pack: the step still goes ahead", not b._item_step_missing("read book", time.time()))
check(f"…no pack check sent ({sent})", "i" not in sent)
check(f"…no stop ({stopped})", not stopped)

# elsewhere (no such room command), 'read book' is still treated as using a carried book
g.candidates = [(1, 297)]
check("away from the nightstand it's an item use", b._item_use("read book") == "book")
check("levitation potion is still an item step", b._item_use("use potion of levitation") == "potion of levitation")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
