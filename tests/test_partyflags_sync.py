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
g.party = {"Tank": {}}
b.partyflags.known["tank"] = {134: (1, time.time())}
check(f"before: router thinks Tank is at 1 ({b.partyflags.party_values(134)})", b.partyflags.party_values(134) == [1])
s.partysync._note_quest("Tank", "q 134=1")
s.partysync._note_quest("Tank", "q 134=2")
check(f"party sync 1 -> 2 reaches the router ({b.partyflags.party_values(134)})", b.partyflags.party_values(134) == [2])
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
