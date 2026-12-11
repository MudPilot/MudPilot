"""PVE, 2026-10-28 (minotaur champion): 's' from 1/2104 — "There is no exit in that direction!" 16 times over two
Go tos (a hidden exit opened from another room). The second 'no exit' from a room we're sure of is a wall: go
round it, and the next Go to doesn't try it again."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_level = 55
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
sent, logs = [], []
s.send = lambda c, from_bot=False: sent.append(c)
b.log = lambda m, *a, **k: logs.append(m)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
g.candidates = [(1, 2104)]
g.view = RoomView("Labyrinth Passage", {"E", "W"}, [], [], [], time.time()); g.view_seq += 1
b.walking = True
b.path = type("P", (), {"title": "Go to 1/2124 Minotaur", "steps": [], "is_loop": False})()
calls = []
b.route_around = lambda room, d, why: calls.append((room, d, why)) or True
b._resends = (((1, 2104), "s"), 0)
b.note_line("There is no exit in that direction!")
check("first 'no exit': not a wall yet (it may have been a miss)", not calls)
b._resends = (((1, 2104), "s"), 1)
b.note_line("There is no exit in that direction!")
check(f"second: a wall — going round it ({calls})", calls and calls[0][:2] == ((1, 2104), "S"))
w = s.world
check("…and it stays out of routes", ((1, 2104), "S") in (getattr(w, "walls", {}) or {}))
r = w.route((1, 2104), (1, 2124), level=55)
check(f"a Go to won't plan through it ({len(r) if r else r})", r is None or r[0].dir != "S")
# (12-11) lag before a nightly shutdown: 'no exit' answers to old queued 'n's arrived after our 'w' — the echo says
# which move each answer is for, so an old one never walls the exit we just took
b.walking = True; calls.clear(); b._no_exit = None; w.walls = {}
b._resends = (((1, 2104), "w"), 0)
for _ in range(3):
    b.note_line("n"); b.note_line("There is no exit in that direction!")
check(f"'no exit' after an 'n' echo doesn't count against 'w' ({calls})", not calls and not b._no_exit)
check("…no wall", ((1, 2104), "W") not in (getattr(w, "walls", {}) or {}))
b._resends = (((1, 2104), "w"), 1)
b.note_line("w"); b.note_line("There is no exit in that direction!")
b._resends = (((1, 2104), "w"), 2)
b.note_line("w"); b.note_line("There is no exit in that direction!")
check(f"…but two after our own 'w' still make a wall ({calls})", calls and calls[0][:2] == ((1, 2104), "W"))
# (12-11, a stock board: no 'pro') a late move put us one room on — the screen shows exits 1/2104 doesn't have.
# 'No exit' there is from the room we're really in: look again and re-place, never wall 1/2104's exit
b.walking = True; calls.clear(); b._no_exit = None; w.walls = {}; b._wall_look = None; sent.clear()
g.candidates = [(1, 2104)]
g.view = RoomView("Labyrinth Passage", {"N", "NE"}, [], [], [], time.time()); g.view_seq += 1
for i in range(2):
    b._resends = (((1, 2104), "e"), i)
    b.note_line("e"); b.note_line("There is no exit in that direction!")
check(f"screen isn't 1/2104: no wall, looks again ({calls}, {sent})", not calls and "" in sent)
check("…and says why", any("isn't 1/2104" in m for m in logs))
# (12-11) a wall forced a re-plan whose only way round walks into baby green dragons (~584% of the weakest's HP):
# don't take it by itself — stop and say so (Dan: avoided unless everybody's big enough)
del b.route_around                                   # the real one again
Ex = type("Ex", (), {})
def ex_to(rm):
    e = Ex(); e.to = rm; e.dir = "N"; return e
St = type("St", (), {})
step = St(); step.room = (1, 2104); step.dest = (1, 2124)
b.path = type("P", (), {"title": "Go to 1/2124 Minotaur", "steps": [step], "is_loop": False})()
b.idx = 0
w.danger_fn = lambda *a, **k: False
g.max_hp, g.char_class = 300, "Priest"
b._weakest_hp = lambda read_only=False: 300
dragon = {"name": "baby green dragon", "num": 1}
b.lair_danger = lambda rm: (1750.0, 3, dragon) if tuple(rm) == (1, 2813) else (0.0, 0, None)
b.hostile = lambda rec: True
b.back_route = lambda here, t: [ex_to((1, 2810)), ex_to((1, 2813)), ex_to((1, 2124))]
stops, gos = [], []
b.stop = lambda why="", **k: stops.append(why)
b.goto = lambda *a, **k: gos.append(a) or True
r = b.route_around((1, 2104), "S", "there's no exit s from 1/2104 (the game says so)")
check(f"deadly way round: stops instead ({stops})", stops and "baby green dragon" in stops[0] and "583%" in stops[0]
      or stops and "baby green dragon" in stops[0])
check("…and doesn't walk it", not gos)
stops.clear(); gos.clear()
b.back_route = lambda here, t: [ex_to((1, 2810)), ex_to((1, 2124))]
b.route_around((1, 2104), "W", "there's no exit w from 1/2104 (the game says so)")
check(f"a safe way round: walks it ({gos}, {stops})", gos and not stops)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
