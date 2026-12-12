"""12-12 report (Dark-Elf City castle): every Black Moat / Rancid Underwater Passage room has MME room spell 453
(~10-15 damage a tick). The party rested 71 s in the moat for a member's @wait, and the leader rested in 8/631 casting
greater mend on itself until mana hit 1 — the Musty Room 8/630, one step up, doesn't hurt. Now a rest or a hold in a
room that hurts steps to the nearest neighbour that doesn't (next on the path, else back), capped, leaders/solo only."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import MPath, Step
from mudpilot.worlddb import Exit
st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"
s = Session(st); s._no_log_file = True
sent, logs = [], []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = T(); s._entered = True
s.log = lambda m, *a, **k: logs.append(m)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b, g = s.bot, s.state
b.send = lambda c, *a, **k: sent.append(c)
b.log = lambda m, *a, **k: logs.append(m)
st.auto_rest, st.rest_cmd, st.use_meditate = True, "rest", False
st.rest_below_hp, st.rest_until_hp, st.rest_below_ma, st.rest_until_ma = 60, 90, 0, 0
st.safe_rest_steps = 0
st.smart_rest = st.auto_regen_gear = st.rest_on_tick = st.rest_on_tick_walk = False

class R:
    def __init__(self, name): self.name = name; self.lair = ""; self.exits = {}; self.light = 0
MUSTY, P1, P2, MOAT = (8, 630), (8, 631), (8, 632), (8, 633)
rooms = {MUSTY: R("Musty Room"), P1: R("Rancid Underwater Passage"), P2: R("Rancid Underwater Passage"),
         MOAT: R("Black Moat")}
def link(a, d, bb, back):
    rooms[a].exits[d] = Exit(d, bb, "", True, False, "normal")
    rooms[bb].exits[back] = Exit(back, a, "", True, False, "normal")
link(P1, "U", MUSTY, "D"); link(P1, "N", P2, "S"); link(P2, "N", MOAT, "S")
HURTS = {P1, P2, MOAT}
w = s.world
w.room = lambda k: rooms.get(tuple(k)) if k else None
w.room_spells = {r: 453 for r in HURTS}
w.room_damage = lambda room, have=(): 12 if tuple(room) in HURTS else 0

def path(*rms):
    out = []
    for a, bb in zip(rms, rms[1:]):
        d = next(k for k, e in rooms[a].exits.items() if e.to == bb)
        x = Step("00000000", 0, d.lower()); x.room, x.dest = a, bb
        out.append(x)
    return MPath("Moat", "t", "00000000", "00000000", steps=out, resolved=True)

def at(room, mp, idx, came_from=None, hp=200):
    b.path, b.loop, b.walking, b.idx = mp, False, True, idx
    g.set_room(room); g.pending.clear(); g.in_combat = False; g.resting = False
    g.history.clear()
    if came_from:
        g.history.extend([came_from, room])
    g.max_hp, g.hp, g.max_ma, g.ma = 400, hp, 0, 0
    g.party.clear(); st.party_leader = ""
    b._danger_hp, b._fled, b._rest_begun, b._step_sent_at = 0, False, False, 0
    b._hurt_moves, b._hurt_move_at = [], 0
    b._cool.clear(); sent.clear(); logs.clear()

# 1. walking up out of the passage, hurt, in 8/631: the next room on the path (Musty Room) doesn't hurt → step on
at(P1, path(P2, P1, MUSTY), 1, came_from=P2)
check("hurting room: should_rest holds the tick", b.should_rest([], False))
check(f"…steps on up to the Musty Room, not 'rest' ({sent})", sent == ["u"])
check(f"…and says why ({logs[-1:]})", logs and "hurts" in logs[-1] and "Musty Room" in logs[-1])
# arrived: rests there
g.set_room(MUSTY); g.pending.clear(); b._hurt_move_at = 0; b._cool.clear(); sent.clear()
check("in the Musty Room: rests", b.should_rest([], False) and sent == ["rest"])

# 2. walking down into the moat: next room hurts, the one we came from doesn't → step back
at(P1, path(MUSTY, P1, P2), 1, came_from=MUSTY)
r_ = b.should_rest([], False)
check(f"next room hurts too: steps back up ({sent})", r_ and sent == ["u"])

# 3. middle of the moat (nothing next door is safe): rests in place
at(P2, path(P1, P2, MOAT), 1, came_from=P1)
r_ = b.should_rest([], False)
check(f"nothing safe next door: rests here ({sent})", r_ and sent == ["rest"])

# 4. a follower doesn't lead the party anywhere: rests in place
at(P1, path(P2, P1, MUSTY), 1, came_from=P2)
g.party["Leader"] = {"hp": 100}; g.party["Tester"] = {"hp": 50}; st.party_leader = "Leader"
r_ = b.should_rest([], False)
check(f"follower: rests in place, tells the leader @wait ({sent})", r_ and "rest" in sent and "u" not in sent)

# 5. capped: after 3 moves in 5 minutes it rests where it is
at(P1, path(P2, P1, MUSTY), 1, came_from=P2)
b._hurt_moves = [time.time() - 10] * 3
r_ = b.should_rest([], False)
check(f"after 3 moves: rests here ({sent})", r_ and sent == ["rest"])

# 6. a hold (member's @wait) in the hurting room: idle_regen steps out first
at(P1, path(P2, P1, MUSTY), 1, came_from=P2, hp=380)
b.idle_regen([])
check(f"held in a hurting room: steps out instead of sitting ({sent})", sent == ["u"])
at(MUSTY, path(P1, MUSTY), 1, came_from=P1, hp=380)
b.idle_regen([])
check(f"held in a safe room: rests while it waits ({sent})", sent == ["rest"])

# 7. no self-heal spam while it's about to step out (under the rest line, safe room next door)
st.auto_heal, st.heal_cmd, st.heal_pct, st.major_heal_cmd = True, "mend", 70, ""
st.party_heal = False
b.slot_free = lambda: True
at(P1, path(P2, P1, MUSTY), 1, came_from=P2, hp=200)
r_ = not b.heal_tick()
check(f"hurting room, safe next door: no self-heal ({sent})", r_ and "mend" not in sent)
at(P2, path(P1, P2, MOAT), 1, came_from=P1, hp=200)
r_ = b.heal_tick()
check(f"middle of the moat: heals as usual ({sent})", r_ and "mend" in sent)
at(P1, path(P2, P1, MUSTY), 1, came_from=P2, hp=100)
r_ = b.heal_tick()
check(f"badly hurt (25%): heals right away ({sent})", r_ and "mend" in sent)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
