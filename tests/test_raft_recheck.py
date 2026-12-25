"""Report 12-25 (a party of two on the Stock board): 'Not walking Go to 1/1813 Pier: asked the party twice for log raft
or wooden skiff or silverbark canoe and someone still has none' — and after the party picked rafts up by hand, every
Go to picked for the next 10 minutes was refused the same way without asking again.
1. A follower whose MudPilot's party sync 'kit=' lists a boat has one: the walk goes, even after two short rounds
   (they were asked only '@have wooden skiff' and carried a log raft).
2. Nothing known about them: still held (asked twice).
3. A Go to you pick yourself starts the asking over; one an errand starts doesn't."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import MPath, Step
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def __init__(self): self.sent = []
    def send_line(self, x): self.sent.append(x)
    def close(self): pass
st = config.Settings(); st.save = lambda: None; st.my_name = "Mayhem"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet = Tel(); s._entered = True
b, er, g, w = s.bot, s.bot.errands, s.state, s.world
logs = []
b.log = lambda m, *a, **k: logs.append(m)
s.log = lambda m, *a, **k: logs.append(m)
b.ready = lambda *a, **k: True
b.set_mode = lambda m: None
raft = w.item_names["log raft"]["num"]
skiff = w.item_names["wooden skiff"]["num"]
canoe = w.item_names["silverbark canoe"]["num"]
boats = frozenset({raft, skiff, canoe})
s.comeback.leading = lambda: True
g.party = {"Mayhem": {}, "Grimor": {}}
mp = MPath(name="Go to 1/1813 Pier", author="", start_hash="a", end_hash="b",
           steps=[Step("x", 0, "S", room=(1, 2342), dest=(1, 1813))], resolved=True)
b._goto_target = (1, 1813)
sent = s.telnet.sent

# 1. kit says Grimor carries a log raft: two short rounds don't stop the walk
kit = {"Grimor": {"kit": [474, raft]}}
s.partysync.info = lambda: kit
er._rounds[mp.title] = (2, time.time())
held = er.party_check(mp, False, [boats])
check(f"kit lists a raft: walks after two rounds ({logs[-1:]})", not held and "everyone has" in logs[-1])

# …and with no rounds yet, nobody is asked
er._rounds.pop(mp.title, None); sent.clear()
held = er.party_check(mp, False, [boats])
check(f"…first round: not asked, walks ({sent})", not held and not any("@have" in x for x in sent))

# 2. nothing known: held, says why
kit.clear()
er._rounds[mp.title] = (2, time.time())
held = er.party_check(mp, False, [boats])
check(f"no kit, asked twice: held ({er.giving_up and er.giving_up[0]})",
      held and er.giving_up and "asked the party twice" in er.giving_up[0])
er.giving_up = None

# 3. your own Go to clears the rounds; an errand's doesn't
g.candidates = [(1, 1934)]
import mudpilot.bgplan as bgplan
bgplan.plan = lambda *a, **k: None
er._rounds[mp.title] = (2, time.time())
b._goto_by_next = "errands.tick"
try:
    b.goto((1, 1813))
except Exception as ex:
    print("note: goto raised", ex)
check("errand's Go to keeps the 'asked twice' count", er._rounds.get(mp.title, (0,))[0] == 2)
er._rounds[mp.title] = (2, time.time())
b._goto_by_next = "gotodlg.pick"
try:
    b.goto((1, 1813))
except Exception as ex:
    print("note: goto raised", ex)
check("your own Go to starts the asking over", mp.title not in er._rounds)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
