"""12-10 reports: an idle follower with everyone full sends 'par' every 30 s, not 5; the phone page's Train button."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"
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
def par(rows):
    feed("[HP=600/MA=300]: par", "The following people are in your travel party:", *rows, "[HP=600/MA=300]:")
feed("[HP=600/MA=300]:Town Gates", "Obvious exits: north, south")
s.state.max_hp, s.state.hp, s.state.max_ma, s.state.ma = 600, 600, 300, 300
full = ["  Leader                        (Ranger)     [M:100%] [H:100%] - Frontrank",
        "  Tester                        (Cleric)     [M:100%] [H:100%] - Backrank"]
par(full)
b = s.bot
b._par_soon_until = 0
b._cool["par"] = time.time() - 6; sent.clear(); b.party_tick()
check(f"everyone full, idle: no par after 6 s ({sent})", "par" not in sent)
b._cool["par"] = time.time() - 31; sent.clear(); b.party_tick()
check(f"…but after 30 s ({sent})", "par" in sent)
par(["  Leader                        (Ranger)     [M:100%] [H: 80%] - Frontrank",
     "  Tester                        (Cleric)     [M:100%] [H:100%] - Backrank"])
b._cool["par"] = time.time() - 6; sent.clear(); b.party_tick()
check(f"a member hurt: every 5 s again ({sent})", "par" in sent)
par(full); s.state.hp = 500
b._cool["par"] = time.time() - 6; sent.clear(); b.party_tick()
check(f"me hurt (prompt has it, 12-12): still every 30 s ({sent})", "par" not in sent)
s.state.hp = 600; s.state.in_combat = True
b._cool["par"] = time.time() - 6; sent.clear(); b.party_tick()
check(f"in a fight: every 5 s ({sent})", "par" in sent)
s.state.in_combat = False

# Train button
tr = s.training
tr.trip = None; tr._free = lambda: True
s.state.exp_line_at = 0; sent.clear()
okk, msg = tr.go_now()
check(f"no exp line yet: reads 'exp' first ({okk}, {msg}, {sent})", not okk and "exp" in sent)
s.state.exp_line_at = time.time()
tr.levels_to_train = lambda: 0
okk, msg = tr.go_now()
check(f"nothing banked: says so ({msg})", not okk and "no level" in msg)
tr.levels_to_train = lambda: 1
called = {}
def fake_start(back, mine, ready):
    called.update(back=back, mine=mine, ready=ready); tr.trip = {"x": 1}; return True
tr._start = fake_start
tr._free = lambda: True
st.auto_train = False
okk, msg = tr.go_now()
check(f"a level banked, auto-train off: off to train ({okk}, {msg}, {called})", okk and called.get("mine") == 1)
okk, msg = tr.go_now()
check(f"already going: says so ({msg})", not okk and "already" in msg)
r = s.web._a_train("")
check(f"phone action answers ({r})", isinstance(r, tuple) and "already" in r[1])
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
