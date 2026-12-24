"""Dan 12-24 (Omni, training at the aged titan): "the whole party making me invite and giving me @rego's every time i
train". 1. The leader back from a train invited both members in the same second; only the first got '@join' and the
other stood at '[Invited]'. 2. A member's automatic '@rego' (sent by itself on getting back in the party) restarted the
old loop — nothing was interrupted (you'd walked to the trainer) — and took the party off before the others trained."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import MPath
from mudpilot.ansi import Style
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def __init__(self): self.sent = []
    def send_line(self, x): self.sent.append(x)
    def close(self): pass
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
s.telnet = Tel(); s._entered = True
sent = s.telnet.sent
b = s.bot

# 1. two invites, two @joins
s.send("invite Tommy", from_bot=True)
s.send("invite Dimebag", from_bot=True)
s._line([("You have invited Tommy to follow you.", Style())])
s._line([("You have invited Dimebag to follow you.", Style())])
joins = [x for x in sent if x.endswith("@join")]
check(f"each invite gets its own @join ({joins})", "/Tommy @join" in joins and "/Dimebag @join" in joins)

# 2. an automatic @rego with nothing interrupted: stays put
from types import SimpleNamespace
mp = SimpleNamespace(title="Black Ice Cavern", steps=[])
b.last_path, b.last_loop, b.resume = mp, True, None
s.state.party = {"Tommy": {}, "Dimebag": {}}
started = []
b.start_path = lambda *a, **k: started.append(a) or True
b.goto = lambda *a, **k: started.append(a) or True
r = s.remote.c_rego("Tommy", "auto")
check(f"automatic @rego, nothing interrupted: stays ({r})", not started and "staying" in r)
# a person's @rego still restarts the loop
s.remote._loop_from_here = lambda mp_: started.append(mp_) or "looping"
r = s.remote.c_rego("Tommy", "")
check(f"a person's @rego still carries on with the loop ({r})", started)
# something that was interrupted: the automatic one carries on with it
started.clear()
b.resume = {"path": mp, "loop": True, "after": None, "target": None}
b.rego = lambda: started.append("rego") or True
r = s.remote.c_rego("Tommy", "auto")
check(f"interrupted walk: the automatic @rego carries on ({r})", started == ["rego"])

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
