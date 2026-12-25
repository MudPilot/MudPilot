"""Sunstone wristband (flag 134) with a party of four (Dan, 12-24): a saracen head each farmed in one go, Tolgard's
heavy box asked for by each member (an NPC hand-out, not something to fetch), 'peruse red book' retried (an intellect
roll), and a dwarven ale each bought at the one shop and handed over there."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, questrun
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
st = config.Settings(); st.save = lambda: None; st.my_name = "Leader"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
s.telnet = Tel(); s._entered = True
b, g, qr, w = s.bot, s.state, s.questrun, s.world
sent = s.telnet.sent
logs = []
s.on_alert = lambda m, *a, **k: None
desert = next(k for k, sp in w.room_spells.items() if sp == 683)
sent = []
b.send = lambda t, *a, **k: sent.append(t)
b.held_items = lambda: {283}
g.candidates = [desert]
b._desert_drink("Scorching Desert")
check(f"walking into the desert: drinks ({sent})", sent == ["use waterskin"])
sent.clear(); b._drank_at = 0; b._in_desert = True
b._desert_drink("You suffer in the desert heat... you need water, soon!")
check(f"the heat: drinks again ({sent})", sent == ["use waterskin"])
rt = w.route((12, 59), (12, 1173))
need = w.carry_needs([(None, x) for x in rt])
check(f"a party walking the desert needs a waterskin each ({need})", any(283 in s for s in need))
check("party sync's kit= tells the leader about waterskins", 283 in w.kit_item_set())
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
