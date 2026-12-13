"""12-13: Go to the necromancer, party of three, up the waterfall with a levitation potion each. The leader drank his
without '@party' first (they didn't follow), walked back DOWN to fetch them (comeback), then said '@party use potion of
levitation' with none left: the other two floated up, he stayed below ('You may not cast that spell on an item!').
Now: an item step is always @partied first; nobody's fetched back down (they're asked to use theirs, then a stop
after 45 s); and the step isn't taken — or announced — without the item in the pack."""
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
st = config.Settings(); st.save = lambda: None; st.my_name = "Leader"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet = Tel(); s._entered = True
b, g = s.bot, s.state
sent = s.telnet.sent
g.party = {"Leader": {}, "Dimebag": {}, "Tommy": {}}
b.x.leading = lambda: True
mv = "use potion of levitation"
check("an item step is known as one", b._item_use(mv) == "potion of levitation")
check("…a plain room command isn't", b._item_use("go path") is None)

# 1) has one: @party first, then the bring is marked as an item step
g.carrying = "titanium fork, potion of levitation, log raft"
check("has the potion: step goes ahead", not b._item_step_missing(mv, time.time()))
step = NS(dir=None, dest=(9, 1009))
g.candidates = [(3, 1)]
sent.clear(); b._bring_party(step, mv)
check(f"'@party use potion of levitation' first ({sent})", "@party use potion of levitation" in sent)
check("…marked as a used-up item", b._bring and b._bring["item"] == "potion of levitation")

# 2) they didn't come: asked to use theirs, never fetched back down
g.candidates = [(9, 1009)]
g.view = NS(players=[], t=time.time(), closed=set())
b._bring["t"] -= 9
fetched = []
s.comeback._ask_where = lambda n, *a, **k: fetched.append(n)
sent.clear()
check("waits for them", b._waiting_for_party_through(time.time()))
check(f"…asks each to use theirs ({sent})", "/Dimebag @do use potion of levitation" in sent and
      "/Tommy @do use potion of levitation" in sent)
check(f"…nobody fetched (no walking back down) ({fetched})", not fetched)
stopped = []
b.stop = lambda why="": stopped.append(why)
b._bring["t"] -= 40
b._waiting_for_party_through(time.time())
check(f"45 s on: stops and says who ({stopped})", stopped and "Dimebag" in stopped[-1] and "by hand" in stopped[-1])

# 3) no potion in the pack: 'i' first, then a stop — never '@party use' with none
g.carrying = "titanium fork, log raft"
b._item_chk = None; sent.clear(); stopped.clear()
check("no potion: holds the step", b._item_step_missing(mv, time.time()))
check(f"…re-reads the pack ({sent})", sent == ["i"])
b._item_chk["t"] -= 5
check("still none: holds", b._item_step_missing(mv, time.time()))
check(f"…and stops, saying why ({stopped})", stopped and "no potion of levitation" in stopped[-1])
g.carrying = "potion of levitation"
check("bought one: goes ahead", not b._item_step_missing(mv, time.time()))
# 4) 12-13 live: both floated up (here), the float ended their follow; only Dimebag's @invite got answered.
#    The walk must check 'par', invite the one not in it, and wait until he's joined
import importlib
b.stop = lambda why="": None
b._bring = None
g.carrying = "potion of levitation"
g.party = {"Leader": {}, "Dimebag": {}, "Tommy": {}}
g.candidates = [(3, 1)]
sent.clear(); b._bring_party(NS(dir=None, dest=(9, 1009)), mv)
g.candidates = [(9, 1009)]
g.view = NS(players=["Dimebag", "Tommy"], t=time.time(), closed=set())
sent.clear()
now = time.time() + 0.5
check("both here: still waits (checks the party first)", b._waiting_for_party_through(now))
check(f"…sends 'par' ({sent})", "par" in sent)
check("…no step while the answer's not in", b._waiting_for_party_through(now + 1))
g.party_read_at = now + 1.5
g.party = {"Leader": {}, "Dimebag": {}}
sent.clear()
check("Tommy not in the party: waits", b._waiting_for_party_through(now + 2))
check(f"…invites Tommy ({sent})", any(x.startswith("invite Tommy") for x in sent))
check("…not Dimebag", not any(x.startswith("invite Dimebag") for x in sent))
g.party["Tommy"] = {}
sent.clear()
check("Tommy joined: one more 'par' to count", b._waiting_for_party_through(now + 3))
b._waiting_for_party_through(now + 3.1)
check(f"…sent ({sent})", "par" in sent)
check("…waits for that answer", b._waiting_for_party_through(now + 4))
g.party_read_at = now + 4.5
check("counted all three: carries on", not b._waiting_for_party_through(now + 5) and b._bring is None)

# 5) a portal (not an item) — same check (12-13 Ancient Darkwood portal: walked on without Dimebag)
b._bring = None
g.party = {"Leader": {}, "Dimebag": {}, "Tommy": {}}
g.candidates = [(3, 1)]
b.cfg.party_say_cmds = ["go portal"]
sent.clear(); b._bring_party(NS(dir=None, dest=(9, 1009)), "go portal")
check(f"portal: @party first ({sent})", "@party go portal" in sent and b._bring.get("check"))
g.candidates = [(9, 1009)]
g.view = NS(players=["Dimebag", "Tommy"], t=time.time(), closed=set())
t0 = time.time() + 10
sent.clear()
check("portal, both here: 'par' first", b._waiting_for_party_through(t0) and "par" in sent)
g.party_read_at = t0 + 0.5
g.party = {"Leader": {}, "Tommy": {}}
sent.clear()
check(f"Dimebag out: invited ({sent})", b._waiting_for_party_through(t0 + 1) and "invite Dimebag" in sent)
stopped = []
b.stop = lambda why="": stopped.append(why)
b._waiting_for_party_through(t0 + 200)
check(f"never rejoins: stops after 3 min, saying who ({stopped})", stopped and "Dimebag" in stopped[-1])

print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
