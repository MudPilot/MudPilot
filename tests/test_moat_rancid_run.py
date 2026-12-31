"""Report 12-29: "still not running through black moat correctly - stopped to fight". The Go to into the Dark-Elf castle
goes from the Black Moat (8/633) down the moldy-key gate into the Rancid Underwater Passage (8/631-632): the same dirty
water (MME room spell 453) with ~20 serpents. Only 'black moat' was a run-through room, so the party stood in the
passage (waiting on a member, resting) and fought. Also, a member's swing at serpents that followed us back up into
the moat made Sneak by put the whole room back ('a member's fighting: the whole room') — no fighting in the water."""
import os, sys, time
from types import SimpleNamespace
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.environ["MUDPILOT_NO_RECORD"] = "1"
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

# ---- 1. the passage counts like the moat (unit, as in test_moat_run_through)
from mudpilot.automation import Automation
b = Automation.__new__(Automation)
view = SimpleNamespace(name="Rancid Underwater Passage")
st = SimpleNamespace(view=view, view_seq=1, max_hp=695, hp=490, party={}, hp_pct=lambda: 70)
cfg = SimpleNamespace(deadly_rooms=["Muddy Underwater Passage"], eco_hp_pct=60, no_wait=False)
b.s = SimpleNamespace(settings=cfg, state=st)
b.x = SimpleNamespace(_following=None)
b.hurrying = lambda: False
logs = []
b.log = logs.append
b.loop, b.path = False, SimpleNamespace(title="Go to 8/689 Guest Quarters")
mobs = [("slime serpent", {"name": "slime serpent"})] * 20
check("Go to through the Rancid Underwater Passage: deadly", b.in_deadly() and b.in_run_through())
check(f"…runs past the serpents ({logs[-1:]})", b._eco_filter(mobs) == [] and "Rancid Underwater Passage" in logs[-1])
check("…nothing holds the walk there (waiting_off)", b.waiting_off())
b.loop, b.path = True, SimpleNamespace(title="Moat serpents loop")
check("looping there: fight as usual", not b.in_deadly())
view.name = "Musty Room"
b.loop, b.path = False, SimpleNamespace(title="Go to 8/689 Guest Quarters")
check("the Musty Room (dry, one up) isn't", not b.in_run_through())

# ---- 2. Sneak by + a member fighting in the moat: still runs past (full tick)
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
from mudpilot.megamud_files import MPath, Step
c2 = config.Settings(); c2.save = lambda: None; c2.my_name = "Tester"; c2.auto_combat = True
s = Session(c2); s._no_log_file = True
sent, logs2 = [], []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = T(); s._entered = True
s.send = lambda c, *a, **k: sent.append(c)
s.log = lambda m, *a, **k: logs2.append(m)
bb, g = s.bot, s.state
bb.send = lambda c, *a, **k: sent.append(c)
bb.log = lambda m, *a, **k: logs2.append(m)
bb._held_now = lambda: False
c2.sneak_by, c2.eco_travel, c2.auto_rest = True, False, False
g.max_hp, g.hp, g.max_ma, g.ma = 695, 460, 110, 20
g.set_room((8, 633))
rec = next((m for m in s.world.monsters.values() if (m.get("name") or "").lower() == "small slime serpent"), None) or \
    next(m for m in s.world.monsters.values() if (m.get("exp") or 0) > 100 and (m.get("hp") or 0) > 20)
g.view = RoomView(name="Black Moat", exits={"E", "W", "D"},
                  monsters=[("small slime serpent", rec)] * 2, t=time.time())
x = Step("00000000", 0, "d"); x.room, x.dest = (8, 633), (8, 632)
bb.path = MPath("Go to 8/689 Guest Quarters", "t", "00000000", "00000000", steps=[x], resolved=True)
bb.loop, bb.walking, bb.idx = False, True, 0
g.party = {"Tester": {"hp": 66, "t": time.time()}, "Pal": {"hp": 90, "t": time.time()}}
bb._member_fight = ("Pal", "small slime serpent", (8, 633), time.time())
bb._attacked_at = time.time()
check("set-up: in the moat on a Go to", bb.in_deadly())
for _ in range(3):
    bb._cool.clear(); bb._cool["par"] = time.time()
    bb.tick()
attacks = [t for t in sent if t.lower().startswith(("a ", "attack", "bs ", "k "))]
check(f"a member's swing doesn't make it fight in the water (sent {sent})", not attacks)
# control: the same room somewhere you may stay (Eco dropping them) — the member's fight brings the room back
bb.in_deadly = lambda: False
bb._eco_filter = lambda m: []
sent.clear(); g.pending.clear(); g.set_room((8, 633)); bb.idx, bb._step_sent_at = 0, 0
g.view = RoomView(name="Black Moat", exits={"E", "W", "D"},
                  monsters=[("small slime serpent", rec)] * 2, t=time.time())
for _ in range(3):
    bb._cool.clear(); bb._cool["par"] = time.time(); bb._member_fight = ("Pal", "small slime serpent", (8, 633), time.time())
    bb.tick()
attacks = [t for t in sent if t.lower().startswith(("a ", "attack", "bs ", "k "))]
check(f"control: elsewhere a member's fight still clears the room (sent {sent})", attacks)
# Dan, 12-30 ("I dont really care about the party followers they can kill shit as we walk i just dont want the leader
# stopping for every orc rogue"): on a Go to with Eco on, Eco's pick stands — the member fights on the run
c2.eco_travel = True
sent.clear(); g.pending.clear(); g.set_room((8, 633)); bb.idx, bb._step_sent_at = 0, 0
g.view = RoomView(name="Black Moat", exits={"E", "W", "D"},
                  monsters=[("small slime serpent", rec)] * 2, t=time.time())
check("set-up: Eco is on for this Go to", bb.eco_active())
for _ in range(3):
    bb._cool.clear(); bb._cool["par"] = time.time(); bb._member_fight = ("Pal", "small slime serpent", (8, 633), time.time())
    bb.tick()
attacks = [t for t in sent if t.lower().startswith(("a ", "attack", "bs ", "k "))]
check(f"Eco Go to: a member's fight doesn't stop the leader (sent {sent})", not attacks)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
