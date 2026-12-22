"""(Dan 12-22) Combat switched off mid-fight: walk on out at once, don't finish the monster first. The 'being hit and
not moving on — fight back' rule counted 5 s from entering the room, which the fight had already used up, so it fired
the moment Combat went off. It now counts from when Combat went off. Break combat before running (off by default)
also applies to that walk-out."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.worlddb import WorldDB
from mudpilot.gamestate import RoomView
from types import SimpleNamespace as MegaPath
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None
s = Session(st); s._no_log_file = True
s.world = WorldDB(os.path.join(HERE, "mudpilot", "bundled", "Stock.db"))
b, gs = s.bot, s.state
check("Break combat before running is off by default", config.Settings().break_before_running is False)

calls = {"fight": 0, "walk": 0}
sent, logs = [], []
b.fight = lambda mobs: calls.__setitem__("fight", calls["fight"] + 1)
b.walk = lambda mobs, in_range: calls.__setitem__("walk", calls["walk"] + 1)
b.send = lambda c, *a, **k: sent.append(c)
real_log = b.log
b.log = lambda m, *a, **k: logs.append(m)
def _fightable(m):
    gs.view = RoomView("x", {"N", "S"}, [(m["name"], m)], [], [], time.time())
    return bool(b.attackable())
gs.set_room((1, 2))
mon = next(m for m in s.world.monsters.values() if m.get("exp", 0) > 100 and _fightable(m))

def run(combat_on, room_secs, off_secs=None):
    calls["fight"] = calls["walk"] = 0
    sent.clear(); logs.clear()
    b._cool.clear()
    now = time.time()
    st.auto_combat = combat_on
    b._combat_off_at = (now - off_secs) if off_secs is not None else 0.0
    gs.set_room((1, 2))
    gs.view = RoomView("x", {"N", "S"}, [(mon["name"], mon)], [], [], now)
    gs.in_combat = True
    gs.party = {}
    b._room_at = (gs.room, now - room_secs)
    b._attacked_at = now
    b.walking, b.path, b.idx = True, MegaPath(steps=[]), 0
    b._refresh_at = 0
    s.telnet.sock = object()
    b.paused = False
    b._walked_in = lambda now_: True
    b.maybe_locate = lambda: False
    b._fight_tick()

b.party_tick = lambda: False                  # (no 'par' check in the way)
b._fight_tick = b.tick
try:
    run(False, room_secs=30)                  # Combat just switched off, 30 s into the fight
    check(f"Combat just off, 30 s in the room: no fight back ({logs})",
          not any("fighting back" in m for m in logs) and calls["fight"] == 0)
    check(f"…walks on out ({logs}, walk={calls['walk']})", calls["walk"] >= 1)
    check(f"…no break sent by default ({sent})", st.break_cmd not in sent)
    run(False, room_secs=30, off_secs=8)      # Combat off for 8 s and still being hit here: stuck, fight back
    check(f"Combat off 8 s and still hit here: fights back ({logs})", calls["fight"] >= 1)
    st.break_before_running = True
    run(False, room_secs=30)
    check(f"Break combat before running on: break sent on the walk-out ({sent})", st.break_cmd in sent)
    st.break_before_running = False
finally:
    b.log = real_log
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
