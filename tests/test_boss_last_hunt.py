"""Dan, 2026-12-07: "If a hunt misses a boss it would be nice to know when the character last went to hunt it… if I
didn't click it I would never know that it went." Every hunt leaves a Last hunt note: when, and what happened."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, bosses
from mudpilot.session import Session
bosses.BOSS_FILE_OVERRIDE = os.path.join(config.DATA_DIR, "test-boss-last-hunt.json")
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
b, w, h = s.bot, s.world, s.bosshunt
ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)
mon = next(m for m in w.monsters.values() if m.get("boss") and m.get("regen_h") and len(m.get("spawn_rooms") or []) == 1
           and (m.get("exp") or 0) > 100)
class P:
    title = "My loop"; steps = []; is_loop = True; resolved = True
b.walking, b.loop, b.path = True, True, P()
s.state.candidates = [next(iter(w.rooms))]
s.state.max_hp = s.state.hp = 500
b.plan_route = lambda a, c, ask=None: [1] * 10
b.goto = lambda room, then=None, ask=None: True
b.start_path = lambda mp, loop=None, checked=False: True
rec = s.bosses.rec(mon)
rec["dead_since"] = time.time() - mon["regen_h"] * 3600 - 60
rec["hunt"] = True
s.bosses.save()
changed = []
s.bosses.on_change = lambda: changed.append(1)

check("never hunted: —", h.last_text(mon["num"]) == "—")
h.tick()
check("on the way: 'hunting it now'", h.active and h.last_text(mon["num"]).startswith("hunting it now"))
check("the Bosses tab is told when a hunt starts", changed)
# got there, it isn't there
h.active["t"] = time.time() - 3600
h._done(f"{mon['name']} wasn't there (someone got it first?)")
lt = h.last_text(mon["num"])
check(f"missed: says so, with when ({lt})", lt.startswith("just now — wasn't there") and mon["name"] not in lt)
lh = rec["last_hunt"]
check("kept in the boss file (start + end)", lh["t"] <= lh["end"] and time.time() - lh["t"] >= 3599)
s.bosses.load()
check("survives a reload", (s.bosses.data.get(str(mon["num"])) or {}).get("last_hunt", {}).get("result", "")
      .startswith("wasn't there"))
rec = s.bosses.data[str(mon["num"])]

# far (500 steps, never asked for by name): a ticked hunt still goes — no step limit since 2026-12-24
b.plan_route = lambda a, c, ask=None: [1] * 500
rec["dead_since"] = time.time() - mon["regen_h"] * 3600 - 60
rec["hunt_tried"] = None; rec.pop("check_at", None); rec.pop("hunt_far", None)
h.active = None
b.walking, b.loop, b.path = True, True, P()   # (the miss sent it back to the loop: stub start_path)
h.tick()
check(f"far: still goes ({h.last_text(mon['num'])})", h.active is not None and "steps away" not in h.last_text(mon["num"]))
h.active = None

# killed
b.plan_route = lambda a, c, ask=None: [1] * 10
rec["dead_since"] = time.time() - mon["regen_h"] * 3600 - 60
rec["hunt_tried"] = None; rec.pop("check_at", None)
b.walking, b.loop, b.path = True, True, P()
h.tick()
s.bosses.record_kill(mon)
b.walking = False
h.tick(); h.active["killed"] -= 10; h.tick()
check(f"killed: 'killed' ({h.last_text(mon['num'])})", h.last_text(mon["num"]) == "just now — killed")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
