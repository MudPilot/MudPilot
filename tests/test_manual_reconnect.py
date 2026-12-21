"""Hunt 12-20 (fight2): a manual fight doesn't outlive the connection. omniv1 12-20 10:34: 'smash gia' at a frost
giant armed the override, the giant dropped him to -4 HP, Dan hung up (Alt+H) and came straight back in — and the old
override then timed out with "MudPilot takes the frost giant back over", putting the monster that had just dropped
him first on the list (and the 'you told it to attack this one' order with it). A hang-up / reconnect ends it: no
takeover, no standing order."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.auto_combat = True
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): pass
s.telnet = T(); s._entered = True
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
g, b = s.state, s.bot
m = b.manual
rec = s.world.identify_monster("frost giant")
def room():
    g.candidates = [(3, 632)]
    g.view = RoomView("The Iceforge", {"w"}, t=time.time())
    g.view.monsters = [("frost giant", rec)]
    g.view_seq += 1
room()
s._connected_at = time.time() - 600
m.note_cmd("smash gia")
check(f"armed on the frost giant ({m.mob})", m.mob == "frost giant")
check("same connection: still yours", m.tick() is True and m.mob == "frost giant")
# hang up and straight back in, same room
time.sleep(0.05)
s._connected_at = time.time()
room()
r = m.tick()
check(f"after the reconnect: over ({r}, {m.mob})", r is False and m.mob is None)
check(f"no takeover of the frost giant ({m.takeover})", m.takeover is None)
check(f"no standing order on it ({getattr(b, '_ordered', None)})", not getattr(b, "_ordered", None))
mobs = [("frost giant", rec)]
check("prefer() leaves the list alone", m.prefer(mobs) == mobs)
# arming again in the new connection works as before
m.note_cmd("smash gia")
check(f"armed again after the reconnect ({m.mob})", m.mob == "frost giant" and m.tick() is True)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
