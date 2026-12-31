"""Dan, 2026-12-29, Omni: the guardian golem hunt set off while Tommy was still being fetched. Tommy's @comeback then
finished with the walk from before the hunt (to the Pier), the hunt said "the walk there stopped" and booked its next
look a whole respawn on (100 h). Now: no hunt starts mid-fetch, a fetch that ends mid-hunt carries on to the boss,
and a walk there that broke is tried again in 15 min (3 times) before the respawn-long wait."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config, bosses
from mudpilot.session import Session
bosses.BOSS_FILE_OVERRIDE = os.path.join(config.DATA_DIR, "test-hunt-comeback.json")
try: os.remove(bosses.BOSS_FILE_OVERRIDE)
except OSError: pass
st = config.Settings(); st.save = lambda: None
s = Session(st); s._no_log_file = True
s.bosses.load()
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): pass
s.telnet = Tel(); s._entered = True
b, w = s.bot, s.world
ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)
mon = next(m for m in w.monsters.values() if m.get("boss") and m.get("regen_h") and m.get("spawn_rooms")
           and len(m["spawn_rooms"]) == 1 and (m.get("exp") or 0) > 100)
lair = tuple(mon["spawn_rooms"][0])
class P:
    def __init__(s_, t): s_.title, s_.steps, s_.resolved = t, [], True
loop = P("Some loop")
s.state.candidates = [next(iter(w.rooms))]
s.state.max_hp = s.state.hp = 500
st.boss_hunt_on = True
calls = []
b.plan_route = lambda a, c, ask=None: [1] * 10
b.goto = lambda room, then=None, ask=None: calls.append(("goto", tuple(room))) or True
b.goto_bg = lambda room, then=None, done=None, **k: calls.append(("goto", tuple(room))) or True
b.start_path = lambda mp, loop=None, checked=False: calls.append(("loop", mp.title)) or True
b.stop = lambda *a, **k: None
rec = s.bosses.rec(mon)
rec["dead_since"] = time.time() - mon["regen_h"] * 3600 - 60
rec["kills"] = [{"t": rec["dead_since"], "by": "you", "room": list(lair)}]
rec["hunt"] = True
s.bosses.save()

# 1. a member being fetched: the hunt waits
b.walking, b.loop, b.path = True, True, loop
s.comeback.fetch = {"name": "Tommy", "phase": "going", "room": (1, 1), "back": None, "t": time.time()}
s.bosshunt.tick()
check("mid-fetch: no hunt starts", s.bosshunt.active is None)
s.comeback.fetch = None
s.bosshunt.tick()
a = s.bosshunt.active
check("fetch over: the hunt starts", a is not None)

# 2. a fetch that ends while the hunt is on its way: carries on to the boss, not the old trip
calls.clear()
b.walking = False
s.comeback.fetch = {"name": "Tommy", "phase": "going", "room": (7, 1530), "t": time.time(),
                    "back": ("goto", (1, 2189), None)}
s.comeback._finish()
check(f"fetch done mid-hunt → on to the boss's room ({calls})", ("goto", lair) in calls and
      ("goto", (1, 2189)) not in calls)

# 3. the walk there broke: a look again in 15 min, three times, then a respawn on
regen = s.bosses.respawn_secs(mon["num"])
for i in range(3):
    a = s.bosshunt.active or a
    s.bosshunt.active = a
    a["arrived"] = 0
    s.bosshunt._done("the walk there stopped")
    left = rec["check_at"] - time.time()
    check(f"walk broke #{i + 1}: again in ~15 min ({left / 60:.0f} min)", 14 * 60 < left < 16 * 60)
s.bosshunt.active = a
s.bosshunt._done("the walk there stopped")
left = rec["check_at"] - time.time()
check(f"4th time: a respawn on ({left / 3600:.1f} h)", left > regen - 120 and "walk_fails" not in rec)
s.bosshunt.active = a
s.bosshunt._done(f"{mon['name']} wasn't there (someone got it first?)")
check("not there: a respawn on, as before", rec["check_at"] - time.time() > regen - 120)

try: os.remove(bosses.BOSS_FILE_OVERRIDE)
except OSError: pass
sys.exit(0 if ok else 1)
