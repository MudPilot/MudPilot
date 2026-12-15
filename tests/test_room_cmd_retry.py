"""Dan, 12-14, the necromancer walk: 'clear rubble' at Crumbling Ruin, Entrance (9/1012) → "After much sweat and
trouble, you fail to unblock the entrance." then 'There is no exit in that direction!' twice — the north exit got
walled, route_around said "the only way — staying with it" but left the wall up, and every Go to after said "MME's
map has no way into that area at all". Now: a failed room command is tried again after a pause (up to 10 times),
an exit a room command opens is never walled, the only-way case clears the wall, and an exit the room shows open
again is planned with again."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_level = 55
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
sent, logs = [], []
s.send = lambda c, from_bot=False: sent.append(c)
b.log = lambda m, *a, **k: logs.append(m)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
R = (9, 1012)
ex = w.room(R).exits["N"]
check(f"MME: 9/1012 N is opened by 'clear rubble' ({ex.action_cmds()})", ex.action_cmds() == ["clear rubble"])
g.candidates = [R]
g.view = RoomView("Crumbling Ruin, Entrance", {"S"}, [], [], [], time.time()); g.view_seq += 1
b.walking = True
b.path = type("P", (), {"title": "Go to 9/1431 Amethyst Cave", "steps": [], "is_loop": False})()
calls = []
real_ra = b.route_around
b.route_around = lambda room, d, why: calls.append((room, d, why)) or True
FAIL = "After much sweat and trouble, you fail to unblock the entrance."
b._action_room = R
for i in range(4):
    b._action_sent_at = time.time()
    b._resends = ((R, "n"), i)
    b.note_line(FAIL)
    b.note_line("n"); b.note_line("There is no exit in that direction!")
check(f"4 failed tries: no wall, no going round ({calls})", not calls and R + ("N",) not in
      {k[0] + (k[1],) for k in (getattr(w, "walls", None) or {})})
check("…trying again after a pause", b._act_wait[0] == R and b._act_wait[1] > time.time() + 2)
check(f"…and says so ({logs[-1]})", "trying again" in logs[-1] and "4 of 10" in logs[-1])
# the walk waits out the pause before the step's 'clear rubble' goes again
St = type("St", (), {})
step = St(); step.pre = ["clear rubble"]; step.room = R
check("a spell-failure line isn't a room-command failure", not b.ACT_FAIL_RE.search("you fail to cast fireball."))
# after 10 tries: the 'no exit' counts as before — but an exit a room command opens is never walled
for i in range(6):
    b._action_sent_at = time.time(); b._resends = ((R, "n"), i)
    b.note_line(FAIL); b.note_line("n"); b.note_line("There is no exit in that direction!")
b._action_sent_at = time.time(); b._resends = ((R, "n"), 0)
b.note_line(FAIL); b.note_line("n"); b.note_line("There is no exit in that direction!")
b._resends = ((R, "n"), 1)
b.note_line("n"); b.note_line("There is no exit in that direction!")
check(f"after 10 tries: goes round it ({calls[-1:]})", calls and calls[-1][:2] == (R, "N"))
check("…but no wall on an exit 'clear rubble' opens", (R, "N") not in (getattr(w, "walls", None) or {}))
# the only-way case leaves nothing behind
b.route_around = real_ra
w.walls = {(R, "N"): time.time() + 7200}
b.back_route = lambda h, t: None
b.idx = 0
step2 = St(); step2.room = R; step2.dest = (9, 1431)
b.path = type("P", (), {"title": "Go to 9/1431 Amethyst Cave", "steps": [step2], "is_loop": False})()
r = b.route_around(R, "N", "there's no exit n from 9/1012 (the game says so)")
check(f"only way: staying with it ({r})", r is False)
check("…and the wall is gone too", (R, "N") not in w.walls and (R, "N") not in (getattr(w, "failed_edges", None) or {}))
# Tommy, 12-14: opened the fork wall by hand — the room shows it, the Go to plans with it again
T = (9, 1034)
w.walls = {(T, "W"): time.time() + 7200}
g.candidates = [T]
g.view = RoomView("Catacombs", {"E", "W"}, [], [], [], time.time()); g.view_seq += 1
b._unwall_shown(T)
check("an exit shown open is unwalled", (T, "W") not in w.walls)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
