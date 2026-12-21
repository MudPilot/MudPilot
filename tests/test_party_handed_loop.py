"""Hunt 12-20 (pathing3), party sim: Go to 17/2423 from 16/1996 with Revolution (a MudPilot) handed a rope and grapple
moments before. Every start: _party_cant_buy → party_check → "Revolution got theirs from us just now — not asking
them" → a round with no questions → _asking_tick "everyone has rope and grapple" → start_path again → the same
check… thousands of times, no move for 150 s ("Asking the party what they carry…"). A round where every member was
handed what the walk needs asks nobody: walk at once."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from types import SimpleNamespace as NS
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
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet = Tel(); s._entered = True
b, er, w = s.bot, s.bot.errands, s.world
rope = w.item_names["rope and grapple"]["num"]
mp = NS(title="Go to 17/2423 Guild House", steps=[])
logs, sent = [], []
b.log = lambda m, *a, **k: logs.append(m)
s.send = lambda c, *a, **k: sent.append(c)
b.partyflags.check = lambda *a, **k: False
s.state.party = {"Miserable": {}, "Revolution": {}}
s.comeback.leading = lambda: True
er.given_to[("revolution", rope)] = time.time() - 5          # handed over a moment ago

starts = [0]
def start_path(*a, **k):
    # what the real start does before walking: the errand check asks again (_party_cant_buy → party_check)
    starts[0] += 1
    if starts[0] < 50 and er.party_check(mp, False, [frozenset({rope})]):
        return
b.start_path = start_path
held = er.party_check(mp, False, [frozenset({rope})])
check(f"every member handed it lately: not holding the walk ({held})", held is False)
check("no round left open", not er.asking)
check(f"nobody asked @have ({sent})", not any("@have" in c for c in sent))
check("says why it walks", any("everyone has what" in m for m in logs))
# (before: the empty round came back → start_path → party_check → another empty round, over and over)
for _ in range(5):
    if not er.asking:
        break
    er.asking["t"] = time.time() - 20
    er._asking_tick()
check(f"no ask / start ping-pong ({starts[0]} starts)", starts[0] <= 1)
# a member we didn't hand one to is still asked
s.state.party = {"Miserable": {}, "Revolution": {}, "Buddy": {}}
sent.clear(); er.asking = None
held = er.party_check(mp, False, [frozenset({rope})])
check(f"another member not handed one: still asked ({sent})", held and any("/Buddy @have rope and grapple" in c
                                                                          for c in sent))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
