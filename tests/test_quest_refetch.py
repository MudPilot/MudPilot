"""Dan 12-25: Tank's quest run detoured for a gleaming shard, stopped at a toll on the way, and Rego went on to the
forge — the item detour gone. At the step without the item: the run fetches it again (up to 3 times)."""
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
st = config.Settings(); st.save = lambda: None; st.my_name = "Tank"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet = Tel(); s._entered = True
b, g, qr, w = s.bot, s.state, s.questrun, s.world
logs = []
_log = s.log
s.log = lambda m, *a, **k: (logs.append(m), _log(m, *a, **k))
for k_ in ("SETTLE_SECS", "START_GRACE", "DO_GAP", "AFTER_DO"):
    setattr(questrun, k_, 0)
g.level = 30; g.alignment = "Good"
b.goto_bg = lambda room, then=None, done=None, **k: setattr(b, "walking", True)
b.goto = lambda room, *a, **k: (setattr(b, "walking", True), True)[1]
b.held_items = lambda: set()
plans = []
b.errands.plan = lambda mp, loop, nums, near=None, **k: (plans.append(list(nums)), (True, ""))[1]
GOOD = 126
g.abil_rows[("granted", GOOD)] = (11, time.time())
g.party = {"Tank": {}}; s.partysync.members = lambda: []
sp = next(x for x in qr.steps(GOOD) if x["from"] == 11)
g.candidates = [(1, 1)]; b.walking = False
qr._death = lambda: {}          # (a plain drop here — the real shard comes as the monstrosity dies)
qr.start(GOOD, party=False)
def run(n=4):
    for _ in range(n):
        if qr.run:
            qr.run["t"] -= 100; qr.run["asked"] = 0
            if "fetched_t" in qr.run: qr.run["fetched_t"] -= 100
            if "inv_for_t" in qr.run: qr.run["inv_for_t"] -= 100
        qr.tick()
run()
check(f"first: off to get the gleaming shard ({plans})", plans and 917 in plans[0])
# Rego took it straight to the step: there, no shard
g.candidates = [tuple(sp["where"])]; b.walking = False
run(3)
check(f"at the step without it: fetched again ({len(plans)}, {[l for l in logs if 'again' in l][-1:]})", len(plans) == 2)
qr.cancel("test")
# (Dan 12-25) the shard is one per kill: killed again until everyone the step is for has one
del qr._death
held_ = {"v": set()}
b.held_items = lambda: set(held_["v"])
goes = []
b.goto_bg = lambda room, then=None, done=None, **k: (goes.append(tuple(room)), setattr(b, "walking", True))
mem = ["Tommy", "Dimebag"]
g.party = {n: {} for n in ["Tank"] + mem}
s.partysync.members = lambda: list(mem)
qr.members = lambda: list(mem)
s.partysync.quest_flags = lambda: {"tommy": {"126": 11}, "dimebag": {"126": 11}}
for n in mem: s.players.get(n, create=True)["alignment"] = "Good"
questrun.HAVE_SECS = 0.0
g.candidates = [(1, 1)]; b.walking = False
qr.start(GOOD, party=True)
run(6)
mon = qr.run.get("kill_at")
check(f"party: to the monstrosity for the shards ({mon}, {[l for l in logs if 'one per kill' in l][-1:]})", mon and goes[-1] == mon)
from types import SimpleNamespace
g.candidates = [mon]; b.walking = False
g.view = SimpleNamespace(monsters=[("metallic monstrosity", None)], name="x", t=time.time(), items=[], exits=set())
run(2)
g.view = SimpleNamespace(monsters=[], name="x", t=time.time(), items=[], exits=set())
held_["v"] = {917}                                   # the first kill: Tank got it
qr.run["inv_for"] = None
run(8)
# the members answer: Tommy no, Dimebag no → killed again
ks = qr.run.get("kill_tries", {}).get(917)
check(f"one kill, two still short: killed again ({ks}, phase {qr.run['phase']}, kill_for {qr.run.get('kill_for')})",
      ks == 1 and qr.run["phase"] in ("killfor", "walking") and qr.run.get("kill_for") == 917)
qr.cancel("test")
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
