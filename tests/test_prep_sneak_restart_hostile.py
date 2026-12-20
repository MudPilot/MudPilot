"""(report 12-13) 1. Outside a boss while sneaking: blesses never go out (they'd end the sneak), so the get-ready stop
mustn't sit on "blessing (…)" for its whole wait. 2. An update/control restart waits while a hostile monster is in
the room, not just while in combat."""
import os, sys, time, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config, danger, control
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda *a, **k: None; st.my_name = "Qzyphus"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
logs, sent = [], []
s.log = lambda m, *a, **k: logs.append(m)
s.send = lambda c, from_bot=False: sent.append(c)
boss_room = None
for k, bs in w.bosses_by_room().items():
    r = w.room(k)
    if r and r.exits and [x for x in bs if x.get("exp", 0) > 0 and b.hostile(x)]:
        boss_room = k; break
check(f"found a boss room ({boss_room})", boss_room)
nxt = b.outside_of(boss_room)
g.candidates = [(nxt, w.room(nxt))]
g.max_hp, g.hp, g.max_ma, g.ma = 500, 500, 200, 200
danger.fight_estimate = lambda d, recs, **k: 400.0
g.party = {}
g.view = RoomView("Outside", {"N"}, [], [], [], time.time()); g.view_seq += 1
st.buffs = [{"cast": "pilg", "every": 600, "enabled": True}]
b._buff_cast["pilg"] = time.time() - 700          # due
b._not_my_spell = lambda bb: False
g.sneaking = False
check("not sneaking: waits to bless", b._boss_prep(boss_room) is True and "pilg" in b.status)
b._prep = None; b._prep_done = None
g.sneaking = True
check("sneaking: blesses can't go out — goes in", b._boss_prep(boss_room) is False
      and any("Ready — going in" in m for m in logs))

# control restart
tmp = tempfile.mkdtemp()
box = control.ControlBox(s, folder=os.path.join(tmp, "control"))
fired = []
box.on_restart = lambda: fired.append(1)
os.environ["MUDPILOT_LAUNCHER"] = "1"
req = os.path.join(box.dir, "restart.request")
open(req, "w").close()
evil = next(m for m in w.monsters.values() if m.get("exp", 0) > 0 and b.hostile(m) and not b._unkillable(m)) \
    if hasattr(w, "monsters") and isinstance(getattr(w, "monsters"), dict) else None
if evil is None:
    evil = next(x for bs in w.bosses_by_room().values() for x in bs if b.hostile(x) and not b._unkillable(x))
g.in_combat = False
g.candidates = [nxt]
g.view = RoomView("Forest", {"N"}, [(evil["name"], evil)], [], [], time.time()); g.view_seq += 1
box._next_check = 0; box.tick()
check(f"hostile {evil['name']} here, not fighting: restart waits", not fired and os.path.exists(req))
box._asked_at = time.time() - control.SAFE_WAIT_MAX - 1
box._next_check = 0; box.tick()
check("…but not forever", fired == [1])
fired.clear(); open(req, "w").close(); box._asked_at = 0
g.view = RoomView("Forest", {"N"}, [], [], [], time.time()); g.view_seq += 1
box._next_check = 0; box.tick()
check("room clear: restarts", fired == [1])
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
