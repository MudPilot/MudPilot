"""Hunt 2026-12-06 today_logs: attack last re-sent our opening attack before its first round had gone off. A fresh
attack's first cast lands on the next round, whenever that is — the re-send (*Combat Off* / *Engaged*) in the same
round lost that round 12% of the time (39% in its last second): party traces 12-05/06, 84 of ~700 opening rounds.
With the round clock known, the re-send waits for that first round, then goes at once."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style

st = config.Settings(); st.save = lambda: None
st.my_name = "Tester"; st.auto_heal = False; st.party_heal = False; st.auto_spells = False
st.attack_last = True; st.auto_combat = True; st.min_mobs = 1
s = Session(st)
sent = []
class FakeTel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = FakeTel(); s._want_connected = True
feed = lambda *ls: [s._line([(l, Style())]) for l in ls]
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

b, g = s.bot, s.state
g.max_hp, g.hp, g.max_ma, g.ma = 600, 600, 300, 300
g.party = {"Tester": {"hp": 100, "t": time.time()}, "Lyra": {"hp": 100, "t": time.time()}}
feed("[HP=600/MA=300]:Town Gates", "Also here: giant rat.", "Obvious exits: north, south")
g.candidates = [(1, 1)]
b.tick()
clock = s.clock
# (an attack spell: melee answers a join at once since 12-09 — tested at the end)
b._cmd_spell = lambda cmd, w: {"Name": "magic missile"} if w and w[0] == "mmis" else None


def beat(last_round):
    """A learned 5 s round clock whose last round went off at last_round."""
    clock.period, clock.learned = 5.0, True
    clock.anchor = clock.last_round = clock.last_line = last_round


def fresh(age):
    b._attack_cmd = ("mmis giant rat", time.time() - age)
    b._al_answered = set(); b._al_times = []; b._al_pending = None
    b._kill_at = 0; g.pending.clear(); g.in_combat = True
    b._room_at = (g.room, time.time() - 10)
    sent.clear()


# 1. our attack went 2 s ago, the last round 3 s ago: its first round hasn't gone off — the 1.5 s rule re-sent here
now = time.time(); beat(now - 3.0); fresh(2.0)
feed("Lyra moves to attack giant rat.")
check(f"opener's round not gone off yet: not re-sent ({sent})", "mmis giant rat" not in sent)
check("…kept to re-send later", b._al_pending is not None)
b._al_pending_tick(time.time())
check(f"…still waiting on the tick ({sent})", "mmis giant rat" not in sent)

# 2. the round goes off (our cast lands): re-sent straight after it
clock.feed("A blazing comet strikes giant rat for 120 damage!", time.time())
b._al_pending_tick(time.time())
check(f"round went off: re-sent at once ({sent})", sent.count("mmis giant rat") == 1)

# 3. a member joining after our first round has gone off: re-sent straight away
now = time.time(); fresh(4.0); beat(now - 1.0)
feed("Lyra moves to attack giant rat.")
check(f"after our first round: re-sent at once ({sent})", "mmis giant rat" in sent)

# 4. no round seen for a whole round and more since our attack: don't wait for ever
now = time.time(); beat(now - 7.0); fresh(6.5)
feed("Lyra moves to attack giant rat.")
check(f"no round for > a round: re-sent ({sent})", "mmis giant rat" in sent)

# 5. the fight ended in our first round (kill → Combat Off): the pending re-send is dropped
now = time.time(); beat(now - 3.0); fresh(2.0)
feed("Lyra moves to attack giant rat.")
g.in_combat = False
clock.feed("A blazing comet strikes giant rat for 120 damage!", time.time())
b._al_pending_tick(time.time())
check(f"fight over in the first round: nothing re-sent ({sent})", "mmis giant rat" not in sent and b._al_pending is None)

# 6. no round clock (no fight seen lately): the old 1.5 s rule
clock.learned, clock.anchor, clock.last_round = False, 0.0, 0.0
fresh(2.0); feed("Lyra moves to attack giant rat.")
check(f"no clock, 2 s after: re-sent ({sent})", "mmis giant rat" in sent)
fresh(0.5); feed("Lyra moves to attack giant rat.")
check(f"no clock, 0.5 s after: waits ({sent})", "mmis giant rat" not in sent and b._al_pending is not None)

# 7. melee (Dan, 2026-12-09): no opening cast to lose — answered at once, before the round goes off
clock.learned, clock.anchor, clock.last_round = False, 0.0, 0.0
fresh(0.3); b._attack_cmd = ("bash giant rat", time.time() - 0.3)
feed("Lyra moves to attack giant rat.")
check(f"melee, 0.3 s after our bash: re-sent at once ({sent})", "bash giant rat" in sent)
# 8. Dan 12-09: not last (a member engaged after our last attack, unanswered) — one more try with ~0.1 s left
b._al_last_round = None
beat(time.time() - 4.92)                      # the round goes off in ~0.08 s
b._attack_cmd = ("bash giant rat", time.time() - 2); b._member_engage_at = time.time() - 1
g.in_combat = True; g.pending.clear(); b._room_at = (g.room, time.time() - 10); sent.clear()
b._al_last_call(time.time())
check(f"0.08 s left and not last: re-attack ({sent})", "bash giant rat" in sent)
sent.clear(); b._member_engage_at = time.time(); b._al_last_call(time.time())
check(f"…only once that round ({sent})", not sent)
b._al_last_round = None; beat(time.time() - 2.0)
b._attack_cmd = ("bash giant rat", time.time() - 2); b._member_engage_at = time.time() - 1; sent.clear()
b._al_last_call(time.time())
check(f"3 s left: not yet ({sent})", not sent)
beat(time.time() - 4.92); b._attack_cmd = ("bash giant rat", time.time() - 0.5); b._member_engage_at = time.time() - 1
sent.clear(); b._al_last_call(time.time())
check(f"already last (our attack after theirs): nothing ({sent})", not sent)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
