"""12-12 report: a leader standing idle after a fight, regenerating from 81% HP (above its rest line), sent 'par'
every 5 s for minutes. Its own HP/mana come from the prompt, so only the other members' health decides the pace."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
st = config.Settings(); st.save = lambda: None; st.my_name = "Leader"
s = Session(st)
sent = []
class FakeTel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = FakeTel(); s._want_connected = True
feed = lambda *ls: [s._line([(l, Style())]) for l in ls]
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
P = "[HP=549/673,MA=106/106]:"
def par(rows):
    feed(P + " par", "The following people are in your travel party:", *rows, P)
feed(P + "Golden Spire, Secret Library", "Obvious exits: open door south")
s.state.max_hp, s.state.hp, s.state.max_ma, s.state.ma = 673, 549, 106, 106
me_hurt = ["  Leader                        (Ranger)     [M:100%] [H: 81%]  - Frontrank",
           "  Member                        (Cleric)     [M:100%] [H:100%]  - Backrank"]
par(me_hurt)
s.state.hp = 549
b = s.bot
b._par_soon_until = 0
check(f"not resting, not fighting ({s.state.resting}, {s.state.in_combat})",
      not s.state.resting and not s.state.in_combat)
b._cool["par"] = time.time() - 6; sent.clear(); b.party_tick()
check(f"idle, only I am hurt (81%): no par after 6 s ({sent})", "par" not in sent)
b._cool["par"] = time.time() - 31; sent.clear(); b.party_tick()
check(f"...one after 30 s ({sent})", "par" in sent)
s.state.ma = 50
b._cool["par"] = time.time() - 6; sent.clear(); b.party_tick()
check(f"my mana down too: still 30 s ({sent})", "par" not in sent)
s.state.ma = 106
par(["  Leader                        (Ranger)     [M:100%] [H: 81%]  - Frontrank",
     "  Member                        (Cleric)     [M:100%] [H: 70%]  - Backrank"])
b._cool["par"] = time.time() - 6; sent.clear(); b.party_tick()
check(f"a member hurt: every 5 s ({sent})", "par" in sent)
par(["  Leader                        (Ranger)     [M:100%] [H: 81%]  - Frontrank",
     "  Member                        (Cleric)     [M:100%] [H:100%] P - Backrank"])
b._cool["par"] = time.time() - 6; sent.clear(); b.party_tick()
check(f"a member poisoned: every 5 s ({sent})", "par" in sent)
par(me_hurt)
s.state.in_combat = True
b._cool["par"] = time.time() - 6; sent.clear(); b.party_tick()
check(f"in a fight: every 5 s ({sent})", "par" in sent)
s.state.in_combat = False
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
