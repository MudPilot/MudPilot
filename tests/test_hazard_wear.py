"""Dan, 12-24 (idea from mudengine): swamp boots (or any carried item that stops a room's damage) go on just before the
rooms that need them and come off after, with what you had on back."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, hazardwear
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tank"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
out, logs = [], []
s.log = lambda m, *a, **k: logs.append(m)
b, g, w = s.bot, s.state, s.world
b.send = lambda c, *a, **k: out.append(c)
swamp = next(k for k, v in w.room_spells.items() if v == 485)
dry = next(k for k in w.rooms if k not in w.room_spells)
hw = b.hazard_wear
ahead = []
b.lights.upcoming = lambda n=2: list(ahead)
g.in_combat = g.resting = False
def tick():
    hw._sent = 0; b._cool.pop("hazard_wear", None)
    return hw.tick()

check("default on", st.hazard_wear)
g.set_room(dry)
g.carrying = "leather boots (Feet), swamp boots, longsword (Weapon Hand)"
check("dry room, nothing ahead: nothing", not tick() and not out)
ahead = [swamp]
check(f"swamp ahead: boots on ({out})", tick() and "eq swamp boots" in out)
check("…and the log says what for", any("Putting on the swamp boots" in l and "leather boots" in l for l in logs))
out.clear()
g.carrying = "swamp boots (Feet), leather boots, longsword (Weapon Hand)"
g.set_room(swamp); ahead = [swamp]
check("in the swamp: left on", not tick() and not out)
g.set_room(dry); ahead = [dry]
check(f"past it: off, the old ones back ({out})", tick() and out[:2] == ["remove swamp boots", "eq leather boots"])
out.clear()
# not carried: nothing
g.carrying = "leather boots (Feet), longsword (Weapon Hand)"
ahead = [swamp]
check("no counter in the pack: nothing", not tick() and not out)
# already wearing one: nothing
g.carrying = "swamp boots (Feet), longsword (Weapon Hand)"
check("already wearing it: nothing", not tick() and not out)
# in combat: waits
g.carrying = "leather boots (Feet), swamp boots, longsword (Weapon Hand)"
g.in_combat = True
check("in a fight: waits", not tick() and not out)
g.in_combat = False
st.hazard_wear = False
check("box off: nothing", not tick() and not out)
st.hazard_wear = True
# never a weapon
check("a weapon never counts", hw._wearable(342) is None)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
