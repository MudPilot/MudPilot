"""Dan, 12-24: "if we're walking into a bosses room, mudpilot should automatically attempt to engage even if its dark
as it would if it could see and the monster was there" — Lady of the Dark: they'd walk in and stand there. A boss hunt
that gets to the boss's room and can't see in it puts the boss on the room's list and the fight logic attacks it; not
there → 'Your command had no effect' takes it off and the hunt gives up as usual."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, bosses
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
bosses.BOSS_FILE_OVERRIDE = os.path.join(config.DATA_DIR, "test-boss-dark-room.json")
try: os.remove(bosses.BOSS_FILE_OVERRIDE)
except OSError: pass
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tank"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
out, logs = [], []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): out.append(x)
    def close(self): pass
s.telnet = T(); s._entered = True
s.log = lambda m, *a, **k: logs.append(m)
s.bosses.load()
b, g, w = s.bot, s.state, s.world
mon = w.identify_monster("lady of the dark") or next(m for m in w.monsters.values() if m.get("boss") and m.get("spawn_rooms"))
check(f"a boss to use ({mon['name']})", mon and mon.get("spawn_rooms"))
room = tuple(mon["spawn_rooms"][0])
rec = s.bosses.rec(mon)
g.set_room(room)
g.max_hp = g.hp = 500
g.in_combat = g.resting = False
b.walking = False
now = time.time()
s.bosshunt.active = {"num": mon["num"], "name": mon["name"], "room": room, "t": now - 30, "arrived": now - 3,
                     "dead_since": rec.get("dead_since") or 0, "killed": 0, "back": None, "sweep": [], "lairs": 0,
                     "leg_t": now - 3, "leg0": now - 30}
g.view = RoomView("(dark)", None, t=now)
s.bosshunt._follow_up()
on = [r["num"] for _sh, r in g.view.monsters if r]
check(f"dark boss room: the boss goes on the room's list ({on})", mon["num"] in on)
check("…and the log says so", any("attacking" in l and "blind" in l for l in logs))
check("…the hunt isn't given up", s.bosshunt.active is not None)
n = len(logs)
s.bosshunt._follow_up()
check("once per room (no repeat)", not any("blind" in l for l in logs[n:]))

# not there: our attack 'no effect' → off the list; no second blind swing; the hunt's wait runs out
atk = f"a {b.target_word((mon['name'], mon))}"
b.send(atk); b._attack_cmd = (atk, time.time())
s._line([("Your command had no effect.", None)])
check(f"not there: off the list ({g.view.monsters})", not g.view.monsters)
s.bosshunt.active["arrived"] = time.time() - 60
s.bosshunt._follow_up()
check(f"…the hunt ends 'wasn't there' ({s.bosshunt.active})", s.bosshunt.active is None)

# a lit room: nothing added (what's shown is what's there)
s.bosshunt.active = {"num": mon["num"], "name": mon["name"], "room": room, "t": now - 30, "arrived": time.time() - 3,
                     "dead_since": rec.get("dead_since") or 0, "killed": 0, "back": None, "sweep": [], "lairs": 0,
                     "leg_t": now - 3, "leg0": now - 30}
g.view = RoomView(w.room(room).name if w.room(room) else "Room", set(), [], [], [], time.time())
s.bosshunt._follow_up()
check("lit room: nothing added", not g.view.monsters)
# the fight logic swings at the boss put on the dark room's list
st.auto_combat = True
s.bosshunt.active = None
b._boss_ok = room
g.feed_line([("The room is very dark - you can't see anything", None)])
g.view.monsters = [(mon["name"], mon)]
out.clear()
for _ in range(12):
    g.last_prompt = time.time()
    b.tick()
    time.sleep(0.3)
check(f"…and attacks it in the dark ({out[:4]})", any(mon["name"].lower() in c.lower() for c in out))
os.remove(bosses.BOSS_FILE_OVERRIDE)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
