"""(Bank first for members short of their fee: Dan, 2026-12-09.) Dan, 2026-12-09: "I'd like lower level characters that script near a trainer to just go train themselves." With
Auto-train off, a character under 'train by itself below level' (default 15) trains at the end of a lap when a trainer
for its class and level is within 'train_low_steps' (default 30) of the loop. Further away, at/above the level,
switched off, or a follower: carries on looping."""
import os, sys, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, expcalc as X
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

d = config.Settings()
check(f"on by default: below level {d.train_low_below}, within {d.train_low_steps} steps",
      d.train_low is True and d.train_low_below == 15 and d.train_low_steps == 30 and d.auto_train is False)

class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def send_raw(self, b): pass
    def close(self): pass
logs = []
def setup(level, trainer_steps, room=(1, 300)):
    st = config.Settings(); st.save = lambda: None; st.board = "Paradigm"; st.my_name = "Dimebag"
    s = Session(st); s._no_log_file = True
    s.telnet = Tel(); s._entered = True
    s.log = lambda m, *a, **k: logs.append(m)
    b, g, Tr = s.bot, s.state, s.training
    g.char_class, g.race, g.level, g.in_combat, g.resting = "Mage", "Human", level, False, False
    g.candidates = [room]
    chart = X.chart_for(s.world, "Mage", "Human")
    g.exp_line_at = 1
    g.exp_total = X.exp_needed(level, chart)
    g.exp_needed = X.exp_needed(level + 1, chart) - g.exp_total
    g._exp_since_line = g.exp_needed + 1          # one level banked
    g.wealth = 10 ** 6
    Tr._dist_from = lambda here: {(14, 1792): trainer_steps}
    b.goto = lambda r, then=None, ask=None: True
    b.start_path = lambda mp, loop=None, checked=False: True
    return s, st, Tr
mp = types.SimpleNamespace(title="Test Loop", steps=[])

s, st, Tr = setup(7, 12)
logs.clear()
check("level 7, trainer 12 steps away, Auto-train off: goes to train", Tr.lap_end(mp) is True and Tr.trip is not None)
check(f"…and says why ({[l for l in logs if 'Training' in l][:1]})", any("within 12 steps" in l for l in logs))
check("…the trip keeps going if training takes it to the line", Tr.on)

s, st, Tr = setup(7, 80)
check("trainer 80 steps away: keeps looping", Tr.lap_end(mp) is False and Tr.trip is None)
st.train_low_steps = 100
Tr.__dict__.pop("_low_near", None)
check("…unless the steps are raised to 100", Tr.lap_end(mp) is True)

s, st, Tr = setup(15, 5)
check("level 15 (not below 15): keeps looping", Tr.lap_end(mp) is False and Tr.trip is None)

s, st, Tr = setup(7, 5)
st.train_low = False
check("switched off: keeps looping", Tr.lap_end(mp) is False)

s, st, Tr = setup(7, 5)
s.bot.x._following = "Miserable"
check("a follower never sets off on its own", Tr.lap_end(mp) is False)

s, st, Tr = setup(30, 200)
st.auto_train = True
check("Auto-train on: any level, any distance it allows, as before", Tr.lap_end(mp) is True)

# leading a MudPilot party: members under the level come too (Dan: "will Dimebag leading Miserable take them both?")
import time
s, st, Tr = setup(7, 12)
check("low-level rule: party training on with it", Tr.party_on)
g = s.state
g._exp_since_line = 0                             # the leader has nothing banked…
Tr.members = lambda: ["Miserable"]
Tr.peers["Miserable"] = {"s": "r", "l": 5, "c": 0, "n": 1, "cash": 10 ** 6, "t": time.time()}
from mudpilot import training as T
Tr.peers["Miserable"]["c"] = T.class_num(s.world, "Mage")
logs.clear()
check("…a member with a level banked starts the trip", Tr.lap_end(mp) is True and Tr.trip is not None)
check(f"…and it's going for them ({[l for l in logs if 'Training' in l][:2]})",
      any("Miserable" in l for l in logs if "Training" in l))
s, st, Tr = setup(7, 12)
s.state._exp_since_line = 0
Tr.members = lambda: ["Miserable"]
Tr.peers["Miserable"] = {"s": "r", "l": 5, "c": T.class_num(s.world, "Mage"), "n": 1, "cash": 0, "t": time.time()}
sent = []
s.send = lambda c, *a, **k: sent.append(c)
banks = s.trips.banks()
s.trips.withdraw_for = lambda mp_, loop, short, why="", after=None: sent.append(("bank", short)) or True
check("a member short of their fee: the trip goes, by the bank", Tr.lap_end(mp) is True)
check(f"…the leader needs nothing itself ({[x for x in sent if isinstance(x, tuple)]})", ("bank", 0) in sent)
check(f"…and tells the member how much it's short ({[x for x in sent if isinstance(x, str)]})",
      any(isinstance(x, str) and x.startswith("/Miserable @ptrain bank ") for x in sent))

# member side: the order, then the withdraw when it's in a bank room (only from its leader)
m, mst, MT = setup(5, 12)
msent = []
m.bot.send = lambda c, *a, **k: msent.append(c)
m.bot.x._following = "Dimebag"
MT._leader_name = lambda: "Dimebag"
MT.party_msg("Somebody", "bank 500")
check("an order from someone who isn't the leader: ignored", not getattr(MT, "_bank_order", None))
MT.party_msg("Dimebag", "bank 500")
check("the leader's order is kept", MT._bank_order and MT._bank_order["short"] == 500)
MT.tick()
check("…not in a bank yet: nothing sent", not any("withdraw" in c for c in msent))
m.state.candidates = [banks[0]]
MT.tick()
check(f"…in the bank: withdraws the fee and a little more ({msent})",
      "withdraw 650" in msent and "i" in msent and not MT._bank_order)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
