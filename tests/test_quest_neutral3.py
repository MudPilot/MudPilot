"""Dan 12-25, 3rd neutral quest: 'summon avatar' (8 → 9 → 10) needs Ice Tear, Eternal Fire, Heartstone, Storm Spirit.
The three boss items come as each dies (Kai Master first — Dan); the Ice Tear is asked of the water spirit wearing the
gnomish fish-helm (asked of the inventor first)."""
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
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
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

import mudpilot.questrun as Q
Q.SETTLE_SECS = 0
AB = 127
sa = next((x for x in qr.steps(AB) if x["how"] == "'summon avatar'"), None)
check(f"'summon avatar' is a step now ({sa and (sa['from'], sa['to'], sa['where'])})", sa and sa["to"] == 10 and sa["where"] == (6, 3109))
names = [w.item_name(i) for i in sa["req"]["items"]]
check(f"…needing the four items ({names})", set(names) == {"Ice Tear", "Eternal Fire", "Heartstone", "Storm Spirit"})
d = w.death_gives
check(f"boss items come from their deaths ({ {w.item_name(k): w.monsters[v]['name'] for k, v in d.items() if k in sa['req']['items']} })",
      all(i in d for i in sa["req"]["items"] if w.item_name(i) != "Ice Tear"))
order = [w.item_name(i) for i in qr._order_items(list(sa["req"]["items"]))]
check(f"Kai Master's first, the Ice Tear last ({order})", order[0] == "Storm Spirit" and order[-1] == "Ice Tear")

g.party = {"Leader": {}}
s.partysync.members = lambda: []
g.abil_rows[("granted", AB)] = (9, time.time())
g.candidates = [(6, 3109)]; b.walking = False
qr.start(AB, party=False)
def run(n=6):
    for _ in range(n):
        if qr.run:
            qr.run["t"] -= 100; qr.run["asked"] = 0
            if "inv_for_t" in qr.run: qr.run["inv_for_t"] -= 100
        qr.tick()
# (Dan 12-25) killed by hand, the Kai Master handed over the Storm Spirit — no 'You picked up': the run's first look is
# a fresh 'i', and with it in hand there's no trip back to kill it
held["v"] = {941}; sent.clear(); goes.clear()
run()
check(f"Storm Spirit already handed over: a fresh 'i', no trip to the Kai Master ({sent[:3]}, {goes})",
      "i" in sent and (6, 1566) not in goes)
qr.cancel("test"); held["v"] = set(); b.walking = False; goes.clear()
qr.start(AB, party=False)
run()
check(f"off to kill the Kai Master first ({goes[-1:]}, {logs[-1][:90]})", goes and goes[-1] == (6, 1566))
# (Dan 12-25: it got to the Kai Master and just stood there — not hostile, 0 exp in MME) it's hunted: fought regardless
km = w.monster_names.get("kai master")
check(f"the Kai Master is hunted on the way ({(b.hunt_target or {}).get('name')})", b.hunt_target is km)
from types import SimpleNamespace
g.candidates = [(6, 1566)]; b.walking = False
g.view = SimpleNamespace(monsters=[("Kai Master", km)], name="Silvery Shrine", t=time.time(), items=[], exits=set())
g.in_combat = False
check(f"…and attackable when it's in the room ({b.attackable()})", any(sh == "Kai Master" for sh, _r in b.attackable()))
# a member's MudPilot told to attack it too
sv = b.hunt_target; b.hunt_target = None
ps = s.partysync; mem_ = ps.members
ps.members = lambda: ["Boss"]
ps.command("Boss", f"qkill {km['num']}")
check(f"member: '@mpsync qkill' hunts it ({(b.hunt_target or {}).get('name')})", b.hunt_target is km)
ps.command("Boss", "qkill off")
check("member: 'qkill off' stops", b.hunt_target is None)
ps.command("Stranger", f"qkill {km['num']}")
check("member: not from a party member — ignored", b.hunt_target is None)
ps.members = mem_; b.hunt_target = sv
# at the Kai Master: it fights, it dies, the Storm Spirit lands
g.view = SimpleNamespace(monsters=[("Kai Master", None)], name="Silvery Shrine", t=time.time())
run(3)
g.view = SimpleNamespace(monsters=[], name="Silvery Shrine", t=time.time())
held["v"] = {941}
run(6)
check(f"then the next boss ({goes[-1:]})", goes[-1] in [(6, 2338), (6, 1243)])
check(f"…hunting that one now, not the Kai Master ({(b.hunt_target or {}).get('name')})",
      b.hunt_target is not km and b.hunt_target is not None)
held["v"] = {941, 949, 935}
qr.run.update(phase="items", fetched=False, fetched_for=None); b.walking = False
run(3)
check(f"three boss items in hand: the fish-helm first ({goes[-1:]}, {[l for l in logs if 'fish-helm' in l][-1:]})",
      goes[-1] == (6, 644))
held["v"] = {941, 949, 935, 929}
qr.run.update(phase="items", fetched=False, fetched_for=None); b.walking = False
sent.clear()
run(3)
check(f"then to the water spirit ({goes[-1:]})", goes[-1] == (6, 1209))
g.candidates = [(6, 1209)]; b.walking = False
run(4)
check(f"helm worn, then the ask ({[x for x in sent if 'wear' in x or 'ask' in x][:3]})",
      "wear gnomish fish-helm" in sent and any(x.startswith("ask spirit") for x in sent)
      and sent.index("wear gnomish fish-helm") < next(i for i, x in enumerate(sent) if x.startswith("ask spirit")))
qr.cancel("test")

# (Dan 12-25) a party following along: everyone gets a fish-helm and wears it
g.party = {n: {} for n in ["Leader", "Tommy", "Dimebag"]}
s.partysync.members = lambda: list(g.party)
held["v"] = {941, 949, 935}
g.candidates = [(6, 3109)]; b.walking = False
sent.clear(); goes.clear()
qr.start(AB, party=False)
qr.run.update(phase="items", step=sa, who=["Leader"], fetched=False); b.walking = False
run(3)
g.candidates = [(6, 644)]; b.walking = False
run(6)
asks = [x for x in sent if "inventor" in x]

check(f"party: the helm asked for by everyone ({asks})",
      "ask inventor helmet" in asks and "/Tommy @do ask inventor helmet" in asks and "/Dimebag @do ask inventor helmet" in asks)
held["v"] = {941, 949, 935, 929}
qr.run.update(phase="items", fetched=False, fetched_for=None); b.walking = False
run(3)
g.candidates = [(6, 1209)]; b.walking = False
sent.clear(); run(5)
wears = [x for x in sent if "wear" in x]
check(f"…and everyone wears it before the ask ({wears})",
      "wear gnomish fish-helm" in wears and "/Tommy @do wear gnomish fish-helm" in wears and "/Dimebag @do wear gnomish fish-helm" in wears)
qr.cancel("test")
# (Dan 12-25) another monster picks a fight in the empty room: not taken for the boss's death
held["v"] = {941}; b.walking = False; goes.clear(); logs.clear()
g.candidates = [(6, 3109)]; g.view = SimpleNamespace(monsters=[], name="x", t=time.time(), items=[], exits=set())
qr.start(AB, party=False)
run(5)
boss = goes[-1]; g.candidates = [boss]; b.walking = False
qr._kills_left = lambda r, but=None: []          # (the only one left: it waits there)
g.in_combat = True; g.view = SimpleNamespace(monsters=[("salamander", None)], name="x", t=time.time(), items=[], exits=set())
run(2)
g.in_combat = False; g.view = SimpleNamespace(monsters=[], name="x", t=time.time(), items=[], exits=set())
run(4)
check(f"a salamander's fight isn't the boss dying ({[l for l in logs if 'is dead' in l]})", not any("is dead" in l for l in logs))
del qr._kills_left
qr.cancel("test")
# (Dan 12-25) the efreeti isn't home: the juggernaut first, then back to the efreeti, waited for with no time limit —
# its room, a step next door and back
held["v"] = {941}; b.walking = False; goes.clear(); logs.clear()
g.candidates = [(6, 3109)]; g.view = SimpleNamespace(monsters=[], name="x", t=time.time(), items=[], exits=set())
qr.start(AB, party=False)
run()
first = goes[-1] if goes else None
g.candidates = [first]; b.walking = False
run(5)
check(f"first boss not home: on to the other one ({goes[-1:]}, {[l for l in logs if 'home' in l][-1:]})",
      goes[-1] != first and goes[-1] in [(6, 2338), (6, 1243)])
second = goes[-1]
held["v"] = {941, 949 if second == (6, 2338) else 935}     # killed the second
qr.run.update(phase="items", fetched=False, fetched_for=None); b.walking = False
g.candidates = [second]
run(5)
check(f"…then back to the first ({goes[-1:]})", goes[-1] == first)
g.candidates = [first]; b.walking = False
run(5)
check(f"the last one not home: no giving up, a step next door ({qr.run and qr.run['phase']}, {goes[-1:]})",
      qr.run is not None and goes[-1] == b.outside_of(first))
g.candidates = [goes[-1]]; b.walking = False
run(5)
check(f"…and back in ({goes[-1:]}, {qr.run and qr.run['phase']})", goes[-1] == first)
g.candidates = [first]; b.walking = False
for _ in range(3):
    run(5); g.candidates = [goes[-1]]; b.walking = False
check(f"…round and round, still going ({qr.run and qr.run['phase']})", qr.run is not None)
qr.cancel("test")
# party: the members' MudPilots are told to fight the Kai Master too, and when it's over
qr.start(AB, party=False)
qr.run.update(party=True, phase="killfor", kill_for=941, kill_mon="kai master", t=time.time(), looked=time.time())
sent.clear(); b.hunt_target = None; qr._hunting = None
qr._hunt_sync()
check(f"party: members told to attack it ({[x for x in sent if 'qkill' in x]})",
      f"/Tommy @mpsync qkill {km['num']}" in sent and f"/Dimebag @mpsync qkill {km['num']}" in sent and b.hunt_target is km)
qr.run.update(phase="items"); sent.clear()
qr._hunt_sync()
check(f"…and told when it's over ({[x for x in sent if 'qkill' in x]})",
      "/Tommy @mpsync qkill off" in sent and b.hunt_target is None)
qr.cancel("test")
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
