"""Dan 12-25: the neutral quester leaves the party at Jorah for the Grey Lord — '@mpsync brb' so the others sit tight,
disband, go alone, come back, 'brb off', re-invite, carry on. Members: brb holds regrouping, brb off lets it go."""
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
_log = s.log
s.log = lambda m, *a, **k: (logs.append(m), _log(m, *a, **k))
for k_ in ("SETTLE_SECS", "START_GRACE", "DO_GAP", "AFTER_DO"):
    setattr(questrun, k_, 0)
questrun.HAVE_SECS = 0.2
g.level = 30
goes = []
b.goto = lambda room, *a, **k: (goes.append(tuple(room)), setattr(b, "walking", True), True)[2]
b.goto_bg = lambda room, then=None, done=None, **k: (goes.append(tuple(room)), setattr(b, "walking", True))
held = {"v": set()}
b.held_items = lambda: set(held["v"])
plans = []
b.errands.plan = lambda mp, loop, nums, near=None, **k: (plans.append((list(nums), k)), (True, ""))[1]
AB = 134
MEM = ["Tommy", "Dimebag"]
import mudpilot.questrun as Q
Q.SETTLE_SECS = 0
qr.REJOIN_WAIT = 10 ** 9
AB = 134
g.party = {n: {} for n in ["Leader"] + MEM}
s.partysync.members = lambda: list(g.party)
g.abil_rows[("granted", AB)] = (1, time.time())
for n in MEM:
    s.partysync.peers[n] = {"rest": 0, "hp": 100, "ma": 100, "t": time.time(), "q": {str(AB): 12}}
import mudpilot.bgplan as bgplan
plan_ok = {"v": False}
bgplan.plan = lambda s_, fn, done, after=None: done(plan_ok["v"], None)
g.candidates = [(5, 5)]; b.walking = False
qr.start(AB, party=True)
def run(n=4):
    for _ in range(n):
        if qr.run:
            qr.run["t"] -= 100; qr.run["asked"] = 0
            if qr.run.get("inv_t"): qr.run["inv_t"] -= 100
        qr.tick()
held["v"] = set(x for st_ in qr.steps(AB) for x in st_["req"].get("items") or [])
run(4)
check(f"no route for the party: brb to each ({[x for x in sent if 'brb' in x]})",
      all(f"/{n} @mpsync brb 15" in sent for n in MEM))
plan_ok["v"] = True
run(1)
check(f"then disband ({[x for x in sent if x == 'disband']})", "disband" in sent)
g.party = {"Leader": {}}
plan_ok["v"] = True
run(3)
print([l for l in logs if "Quest" in l][-6:])
check(f"goes on alone ({qr.run and qr.run['phase']})", qr.run and qr.run["phase"] in ("walking", "planning", "settle"))
st_ = qr.run["step"]
g.candidates = [tuple(st_["where"])]; b.walking = False
qr.run.update(phase="settle")
sent.clear(); run(3)
check(f"does the step ({[x for x in sent if x == st_['cmd']]})", st_["cmd"] in sent)
g.abil_rows[("granted", AB)] = (st_["to"], time.time())
qr.run["phase"] = "verify"; run(1)
check(f"then back to the party ({goes[-1:]})", goes and goes[-1] == (5, 5))
g.candidates = [(5, 5)]; b.walking = False
sent.clear(); run(4)
check(f"brb off, then invites ({[x for x in sent if 'brb' in x or 'invite' in x]})",
      all(f"/{n} @mpsync brb off" in sent for n in MEM) and any(x == "invite Tommy" for x in sent))
g.party = {n: {} for n in ["Leader"] + MEM}
run(2)
check(f"everyone's back: carrying on ({qr.run and qr.run['phase']}, brb={qr.run and qr.run.get('brb')})",
      qr.run and not qr.run.get("brb") and qr.run["phase"] in ("check", "items", "go", "planning"))
qr.cancel("test")

# member side
s.partysync.command("Leader", "brb 15")
check("member: brb holds regrouping with the leader", time.time() < s._party_hold_until and s._party_hold_who == "Leader")
s.partysync.command("Leader", "brb off")
check("member: brb off lets it go", s._party_hold_until == 0)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
