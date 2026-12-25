"""Quest guide → Run it (Dan, 12-24): a quest flag's steps walked by itself, for the whole party — the lowest flag
picks the step, a talk / room command is sent by you and '@do'ne by each member who still needs it, a kill counts for
everyone in the room, a step's item is needed by everyone (the good quest's gleaming shard: asked '@have', handed over,
or another fetched for them), and a step marked 'stop here' stops the run before it."""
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
b, g, qr = s.bot, s.state, s.questrun
sent = s.telnet.sent
alerts, logs = [], []
s.on_alert = lambda m, *a, **k: alerts.append(m)
_log = s.log
s.log = lambda m, *a, **k: (logs.append(m), _log(m, *a, **k))
questrun.SETTLE_SECS = 0
questrun.START_GRACE = 0
questrun.HAVE_SECS = 0.2
questrun.DO_GAP = 0
questrun.AFTER_DO = 0
g.level = 40
s.world.char = {"class": 2}

goes = []
def fake_goto(room, *a, **k):
    goes.append(tuple(room)); b.walking = True; return True
b.goto = fake_goto
held = {"v": set()}
b.held_items = lambda: set(held["v"])
plans = []
plan_kw = []
def fake_plan(mp, loop, nums, near=None, **k):
    plans.append(list(nums)); plan_kw.append(k); return True, ""
b.errands.plan = fake_plan

AB = 126
g.party = {"Leader": {}, "Tommy": {}, "Dimebag": {}}
def flags(me, tommy, dime):
    g.abil_rows[("granted", AB)] = (me, time.time())
    s.partysync.peers["Tommy"] = {"rest": 0, "hp": 100, "ma": 100, "t": time.time(), "q": {str(AB): tommy}}
    s.partysync.peers["Dimebag"] = {"rest": 0, "hp": 100, "ma": 100, "t": time.time(), "q": {str(AB): dime}}
s.partysync.members = lambda: list(g.party)

def arrive(room):
    g.candidates = [tuple(room)]
    b.walking = False

def tick(n=1, age=True):
    for _ in range(n):
        if qr.run and age:
            qr.run["asked"] = 0              # (the flag answers' wait is over)
            if qr.run.get("have_asked"):
                qr.run["have_asked"] = 1
            qr.run["t"] -= 100
        qr.tick()

# which step, for whom
flags(11, 11, 12)
step, who = qr.next_step(AB)
check(f"the lowest flag picks the step: 11 → 12 at Martok ({step and step['how']}, {who})",
      step and step["from"] == 11 and step["to"] == 12 and "Martok" in step["how"] and sorted(who) == ["Leader", "Tommy"])
check("Martok's step needs the gleaming shard", 917 in (step["req"].get("items") or []))
check("its command is the ask", step["cmd"].lower().startswith("ask martok"))

# stop here
g.candidates = [(1, 1)]
check("starts with a stop point", qr.start(AB, party=True, stop_before=(11, 12)) == "")
tick()
check(f"stops before the marked step ({alerts[-1:]})", qr.run is None and alerts and "stopped before" in alerts[-1])

# the shard for everyone: Tommy hasn't one, we carry one → handed over
alerts.clear()
held["v"] = {917}
check("starts for the party", qr.start(AB, party=True) == "")
tick()
check("next step chosen, items first", qr.run["phase"] == "items")
n0 = len(sent)
tick(1, age=False)
check(f"asks Tommy '@have' ({sent[n0:]})", any(x.startswith("/Tommy @have gleaming shard") for x in sent[n0:])
      and not any(x.startswith("/Dimebag @have") for x in sent[n0:]))
check("the answer is taken", s.remote.on_line if False else qr.have_answer("Tommy", "{no}"))
tick()
check(f"gives ours to Tommy ({sent[-3:]})", "give gleaming shard to Tommy" in sent)
held["v"] = set()
tick()
tick()
check(f"then fetches our own ({plans})", plans and plans[-1] == [917] and qr.run["phase"] == "walking")
arrive(qr.run["target"])
held["v"] = {917}
tick()
check("back to the items once there", qr.run["phase"] == "items")
tick()
check(f"everyone has one: on to the step ({goes})", qr.run["phase"] in ("go", "settle", "walking"))
tick(2)
arrive((6, 1357))
tick(3)
check(f"says it ({sent[-2:]})", any(x.lower().startswith("ask martok") for x in sent[-3:]))
tick(2, age=False)
check(f"Tommy is told to '@do' it, Dimebag isn't ({sent[-3:]})",
      any(x.startswith("/Tommy @do ask") for x in sent) and not any(x.startswith("/Dimebag @do") for x in sent))
tick(1, age=False)
check("then checks the flags", qr.run["phase"] == "verify" and "abil" in sent)
flags(12, 12, 12)
tick()
check(f"flags moved → next step, 12 → 13 ({qr.run and qr.run['step']['how']})",
      qr.run and qr.run["step"]["from"] == 12 and qr.run["step"]["to"] == 13)

# no shard spare and Tommy hasn't one → fetch one for him
qr.cancel("test")
flags(11, 11, 12)
held["v"] = set()
plans.clear()
qr.start(AB, party=True)
tick()
tick(1, age=False)
qr.have_answer("Tommy", "{no}")
tick()
check(f"nobody spare: gets one for Tommy and one for us in one trip ({plans}, {plan_kw[-1:]}, {logs[-1:]})",
      plans == [[917]] and any("Tommy" in x and "2 gleaming shards" in x for x in logs[-3:])
      and (plan_kw[-1].get("counts") == {917: 2} or plan_kw[-1].get("for_members") == {917: ["Tommy"]}))

# a kill step: waits for the monster, a kill counts for everyone
qr.cancel("test")
flags(25, 25, 25)
qr.start(AB, party=True)
tick()
check(f"kill step ({qr.run['step']['how']})", "kill" in qr.run["step"]["how"] and qr.run["step"].get("kill"))
tick(3)
arrive(qr.run["step"]["where"])
tick(3)
check("waits for the monster", qr.run["phase"] == "kill")
nm = qr._kill_name(qr.run["step"])
from types import SimpleNamespace
g.view = SimpleNamespace(monsters=[(nm, None)], items=[], closed=set())
tick()
check("it's here: fight", qr.run["fought"])
g.view = SimpleNamespace(monsters=[], items=[], closed=set())
tick()
check("dead: checks the flags", qr.run["phase"] == "verify")
flags(26, 26, 26)
tick()
check(f"everyone moved on ({qr.run and qr.run['step']['how']})", qr.run and qr.run["step"]["from"] == 26)

# a step that never moves a flag: tries, then stops
qr.cancel("test")
flags(11, 11, 11)
held["v"] = {917}
qr.start(AB, party=False)
for _ in range(questrun.TRIES):
    for _ in range(12):
        if qr.run and qr.run["phase"] in ("walking", "planning"):
            arrive(qr.run.get("target") or (6, 1357))
        tick()
check(f"gives up after {questrun.TRIES} tries ({alerts[-1:]})", qr.run is None and "didn't move" in alerts[-1])

# your Stop ends it
flags(11, 11, 11)
qr.start(AB, party=False)
b.stop("Stopped by you")
check("Stop ends the run", qr.run is None)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
