"""2026-11-30 sim walk (Go to the Hidden Copse 13/2995 from the Bank of Rhudaur 2/2568): the 'hunt dark monk round its
rooms for the black serpent key' errand stood in the bank for good — the banker (Madame Alexia) was in the room, and
the farm waited for every monster in view to be fought. Only what the bot would fight holds it, and for 8 s at most."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mudpilot", "bundled", "Paradigm.db")
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.board = "Paradigm"; st.my_name = "Tester"; st.auto_combat = False
s = Session(st, world_path=DB); s._no_log_file = True
s.on_alert = lambda m: None
b, gs, w, e = s.bot, s.state, s.world, s.bot.errands
sent, gone = [], []
s.send = lambda c, *a, **k: sent.append(c)
b.send = lambda c, *a, **k: sent.append(c)
b.goto_bg = lambda tgt, **k: gone.append(tuple(tgt))
banker = w.monster_names.get("madame alexia")
monk = w.monster_names.get("dark monk")
check(f"MME has Madame Alexia and the dark monk ({bool(banker)}, {bool(monk)})", banker and monk)
key = (w.item_names.get("black serpent key") or {}).get("num")
rooms = [(13, 1100), (13, 1101)]


def fresh():
    cur = {"num": key, "kind": "farm", "key": None, "room": rooms[0], "rooms": list(rooms), "dist": 50,
           "what": "hunt dark monk round 2 of its rooms for the black serpent key", "mon": monk}
    e.active = {"todo": [cur], "then": (None, False), "target": (13, 2995), "at": None, "tries": 0}
    for k in ("farm_step", "errand_inv"):
        b._cool.pop(k, None)
    return cur


gs.candidates = [(2, 2568)]
gs.in_combat = False
b.walking = False
gs.view = RoomView("Bank of Rhudaur", {"W"}, monsters=[("Madame Alexia", banker)], t=time.time())
cur = fresh()
r = e._farm(cur, time.time())
check(f"a banker in the room doesn't hold the hunt (took the tick: {r}, went to {gone})", r and len(gone) == 1 and gone[0] in rooms)

# something it would fight: wait for that fight first — but not for ever
gone.clear()
gs.candidates = [(13, 1500)]
gs.view = RoomView("Swamp", {"N"}, monsters=[("dark monk", monk)], t=time.time())
cur = fresh()
r1 = e._farm(cur, time.time())
check(f"a dark monk here: fight it first ({r1}, {gone})", r1 is False and not gone)
cur["foes_at"] = time.time() - 9
r2 = e._farm(cur, time.time())
check(f"…but after 8 s with no fight it goes on ({r2}, {gone})", r2 and gone)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
