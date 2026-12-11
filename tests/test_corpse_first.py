"""Qzyphus, 2026-12-11: (1) walked naked into the room with his corpse and 13 monsters — the entry attack cast the
pre-attack spell and backstabbed before 'recover corpse' (which only loot() sent, after fighting) ever went out;
(2) typed 'n', 'recover corpse', 's' — after "You have recovered the corpse" MudPilot picked up the floor of the room
he'd already moved to."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g, r = s.bot, s.state, s.bot.redress
sent, logs = [], []
s.send = lambda c, *a, **k: sent.append(c)
b.send = lambda c, *a, **k: sent.append(c)
b.x.send = lambda c, *a, **k: sent.append(c)
b.log = lambda m, *a, **k: logs.append(m)
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = Tel(); s._entered = True

# ---- 1. corpse + monsters in the room: recover first, no attack
spell = {"num": 1, "name": "topaz spellbreaker", "exp": 90000, "hp": 300, "align": 2, "type": 0}
st.auto_combat = True
st.attack_on_entry = True
st.recover_corpse = True
st.min_mobs = 1
b.paused = False
fought = []
b.attackable = lambda *a, **k: [("topaz spellbreaker", spell)] * 8
b.x.rank_tick = lambda *a, **k: False
b.party_tick = lambda *a, **k: False
b.fight = lambda mobs: fought.append(len(mobs)) or True
g.view = RoomView("Orange House Room", {"north", "south", "east"},
                  monsters=[("topaz spellbreaker", spell)] * 8,
                  items=[(3, "waterskin"), (1, "corpse of Qzyphus")], t=time.time())
g.view_seq += 1
g.need_refresh = False
g.in_combat = False
g.pending.clear()
g.max_hp, g.hp = 673, 673
for _ in range(3):
    try:
        b.tick()
    except Exception as e:
        print("tick raised", repr(e))
check(f"'recover corpse Qzyphus' sent ({sent})", "recover corpse Qzyphus" in sent)
check(f"…and no attack while it's being recovered ({fought})", not fought)
check(f"…sent once ({sent.count('recover corpse Qzyphus')})", sent.count("recover corpse Qzyphus") == 1)

# setting off: the fight goes on as before
st2_sent = len(sent)
st.recover_corpse = False
b._cool.pop("corpse", None)
g.view_seq += 1
try:
    b.tick()
except Exception as e:
    print("tick raised", repr(e))
check(f"Recover corpse off: no recover, fights ({sent[st2_sent:]}, {fought})",
      "recover corpse Qzyphus" not in sent[st2_sent:] and fought)
st.recover_corpse = True

# ---- 2. recovered, but moved on before the look came back: don't pick up the new room's floor
g.view = RoomView("Orange House Room", {"north", "south", "east"}, items=[(1, "corpse of Qzyphus")], t=time.time())
g.view_seq += 1
sent.clear(); logs.clear()
for ln in ("You begin to pick through the corpse of Qzyphus...", "You took heartseeker.",
           "You have recovered the corpse of Qzyphus."):
    b.note_line(ln)
g.view = RoomView("Entrance Orange House Room", {"north", "south", "east"},
                  items=[(1, "orange banner"), (3, "log raft"), (2, "pearl")], t=time.time())
g.view_seq += 1
sent.clear()
r.tick()
check(f"moved on: no 'get' in the next room ({sent})", not any(c.startswith("get ") for c in sent))
check(f"…says so ({logs[-1:] if logs else logs})", any("moved on" in m for m in logs))
check(f"…still reads the pack to dress ({sent})", sent[-1:] == ["i"])

# same room: the floor is still picked up
r2 = type(r)(b)
g.view = RoomView("Rotting Glade, Trail", {"N"}, items=[(1, "platinum mace")], t=time.time())
g.view_seq += 1
r2.note_line("You have recovered the corpse of Qzyphus.")
g.view_seq += 1
sent.clear()
r2.tick()
check(f"same room: picks up the floor ({sent})", "get platinum mace" in sent)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
