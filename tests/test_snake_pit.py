"""Dan, 2026-12-08: nobody attacks in the jungle's snake pit (Abandoned Temple hallway, 16/1406-1410) — up to 3 snakes
spawn a round, you'll never clear it, and the walk to the far side has to go through. Straight through, walking or
following; fight there only when you can't get out or a party member is held. Jeweled vipers: melee only (immune to
magic) unless you've set a spell for them yourself."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Revolution"
s = Session(st, world_path=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mudpilot",
                                        "bundled", "Paradigm.db")); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
logs = []
s.log = lambda m, *a, **k: logs.append(m)
mon = lambda nm: next(r for r in w.monsters.values() if r["name"] == nm)
snakes = [("jeweled viper", mon("jeweled viper")), ("silver cobra", mon("silver cobra"))]

for n in range(1406, 1411):
    g.candidates = [(16, n)]
    g.view = RoomView("Abandoned Temple, Hallway", {"N", "S"}, ["jeweled viper", "silver cobra"], [], [], time.time())
    check(f"16/{n}: no attacking", b._no_attack_room())
g.candidates = [(16, 1411)]
check("16/1411 (out of the pit): attacks as usual", not b._no_attack_room())

g.candidates = [(16, 1408)]
b._member_down_until = time.time() + 30
check("a party member held: fight here", not b._no_attack_room())
b._member_down_until = 0
b.x.ailments["held"] = time.time()
check("held ourselves: fight here", not b._no_attack_room())
b.x.ailments["held"] = 0
check("…and back to straight through", b._no_attack_room())

# the tick never starts a fight there
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): pass
s.telnet = T(); s._entered = True
g.view = RoomView("Abandoned Temple, Hallway", {"N", "S"}, snakes, [], [], time.time())
fought = []
import traceback
b.fight = lambda mobs, *a, **k: fought.append((mobs, g.room, traceback.format_stack(limit=4)[-2])) or True
st.auto_combat = True
g.in_combat = False
g.hp = g.max_hp = 800; g.ma = g.max_ma = 400
b._cool = {}
for _ in range(6):
    b.tick(); time.sleep(0.2)
check(f"tick in the snake pit: no fight started ({fought})", not fought)
g.candidates = [(16, 1411)]
b._cool = {}
for _ in range(6):
    b.tick(); time.sleep(0.2)
check(f"…the same monsters out of the pit: fought ({len(fought)})", fought)
g.candidates = [(16, 1408)]
check("the log says why", any("never fighting here" in m for m in logs))

# jeweled vipers are left alone out of the pit too — fought only when someone's pinned
fought.clear()
g.candidates = [(16, 1411)]
g.view = RoomView("Abandoned Temple, Sunlit Chamber", {"N"}, [snakes[0]], [], [], time.time())
b._cool = {}
for _ in range(4):
    b.tick(); time.sleep(0.2)
check(f"a jeweled viper alone out of the pit: left alone ({len(fought)})", not fought)
g.view = RoomView("Abandoned Temple, Sunlit Chamber", {"N"}, snakes, [], [], time.time())
b._cool = {}
for _ in range(4):
    b.tick(); time.sleep(0.2)
check(f"viper + cobra: only the cobra is fought ({[[m[0] for m in f[0]] for f in fought][:1]})",
      fought and all(m[0] != "jeweled viper" for f in fought for m in f[0]))
fought.clear()
b._member_down_until = time.time() + 30
g.view = RoomView("Abandoned Temple, Sunlit Chamber", {"N"}, [snakes[0]], [], [], time.time())
b._cool = {}
for _ in range(4):
    b.tick(); time.sleep(0.2)
check(f"a party member held: the viper is fought ({len(fought)})", fought)
b._member_down_until = 0

# jeweled viper: melee only by default; your own pick for it wins
check("jeweled viper: melee only", b.monster_spell(mon("jeweled viper")) == "")
check("other snakes: automatic", b.monster_spell(mon("silver cobra")) is None)
st.monster_spells = {"jeweled viper": {"spell": "infe"}}
check("your own spell for it wins", b.monster_spell(mon("jeweled viper")) == "infe")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
