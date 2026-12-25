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
MEM = ["Tommy", "Dimebag", "Tank"]
g.party = {n: {} for n in ["Leader"] + MEM}
def flags(v):
    g.abil_rows[("granted", AB)] = (v, time.time())
    for n in MEM:
        s.partysync.peers[n] = {"rest": 0, "hp": 100, "ma": 100, "t": time.time(), "q": {str(AB): v}}
s.partysync.members = lambda: list(g.party)
def tick(n=1):
    for _ in range(n):
        if qr.run:
            qr.run["asked"] = 0
            if qr.run.get("have_asked"):
                qr.run["have_asked"] = 1
            qr.run["t"] -= 100
        qr.tick()
def at(room):
    g.candidates = [tuple(room)]; b.walking = False
def say_no(item):
    for n in MEM:
        qr.have_answer(n, "{no}")

steps = qr.steps(AB)
check(f"MME's steps 0 → 12 ({len(steps)})", steps and steps[0]["from"] == 0 and max(x["to"] for x in steps) == 12)

# saracen heads: one each, farmed in one go
flags(1)
at((12, 383))
qr.start(AB, party=True)
tick(); tick()
check(f"step 1 → 2 is the guard sergeant ({qr.run and qr.run['step']['how']})",
      qr.run and qr.run["step"]["from"] == 1 and "sergeant" in qr.run["step"]["how"])
say_no(1152)
tick(); tick()
check(f"four saracen heads farmed in one go ({plans[-1:]})", plans and plans[-1][0] == [1152]
      and plans[-1][1].get("counts") == {1152: 4})

# heavy box: each asks Tolgard
qr.cancel("test"); plans.clear(); goes.clear(); sent.clear()
flags(2)
held["v"] = set()
at((12, 1176))
qr.start(AB, party=True)
tick(); tick()
check(f"step 2 → 3 is Meia ({qr.run and qr.run['step']['how']})", qr.run and qr.run["step"]["from"] == 2)
say_no(1154)
tick(); tick()
check(f"not fetched like a drop ({plans})", not plans)
check(f"off to Tolgard for the boxes ({goes})", goes and goes[-1] == (12, 1191))
at((12, 1191))
tick(8)
asks = [x for x in sent if "tolgard" in x.lower()]
check(f"everyone asks Tolgard ({asks})", len(asks) == 4 and asks[0].lower().startswith("ask tolgard")
      and all(any(x.startswith(f"/{n} @do ask Tolgard") for x in asks) for n in MEM))
check(f"then asks the party again ({qr.run and qr.run['phase']})", qr.run and qr.run["phase"] == "items")

# red book: an intellect roll, tried again and again
qr.cancel("test")
flags(6)
at((12, 2248))
qr.start(AB, party=True)
tick(2)
check("'peruse red book' is a stat roll", qr._skill_check(qr.run["step"]))
fails = 0
for _ in range(60):
    tick()
    if not qr.run:
        break
check(f"many tries before giving up ({[x for x in logs if 'red book' in x][-1:]})",
      any("again (5/" in x for x in logs if "red book" in x) and any(f"/{questrun.SKILL_TRIES}" in x for x in logs))

# ale: one bought for each member at the tavern
qr.cancel("test"); plans.clear()
flags(8)
held["v"] = set()
at((12, 1182))
qr.start(AB, party=True)
tick(2)
say_no(1161)
tick(2)
check(f"an ale for each, bought at the one shop ({plans[-1:]})", plans and plans[-1][0] == [1161]
      and sorted(plans[-1][1].get("for_members", {}).get(1161, [])) == sorted(MEM))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
