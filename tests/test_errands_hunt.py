"""Errands bug hunt (2026-11-29, 0.8.227.19):
- a key's '@have' ask (asking_key) outlived the errand — handed over, cancelled — and ate every later '{no}' /
  '{yes: 1}' from those members: the raft round never heard them (bought rafts they had) and known_have filed the
  raft answer under the key
- _from_party read asking_key's members after something else cleared it (AttributeError)
- the next monster item's dropper wasn't hunted: the last one's hunt_target stayed till the errand ended
- dying mid-errand left the dropper hunted into the new life (on_death set active=None, no cancel)
- a stash that turned out empty restarted the old Go to path: its target (the stash room by then) won, the real
  Go to and the loop after it were forgotten
- an item on the floor it can't pick up: 'get' every 3 s for good"""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_errands_hunt"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
from mudpilot.megamud_files import MPath
st = config.Settings(); st.save = lambda: None; st.char_level = 55; st.my_name = "Tester"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
s.send = lambda c, *a, **k: sent.append(c)
w, b, g, e = s.world, s.bot, s.state, s.bot.errands
b.send = lambda c, *a, **k: sent.append(c)
b.ready = lambda *a, **k: True
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

BONE, RUBY, RAFT = 177, 259, 690          # bone key (mummy, 1/1309), ruby key (minotaur champion, 1/2124), log raft
g.party = {"Tester": {}, "Bob": {}}
g.candidates = [(1, 1)]
mp = MPath("Go to 1/2 Somewhere", "", "", "")
def new(todo, target=(1, 2), after=None):
    e.cancel(); b.hunt_target = None
    e.active = {"todo": todo, "then": (mp, False), "started": time.time(), "at": None, "tries": 0,
                "after": after, "target": target}
    return e.active

# ---- 1: the key's ask over, a raft round's answers still heard
g.carrying = "astral staff"
a = new([{"num": BONE, "kind": "monster", "room": (1, 1309), "what": "drop: mummy"}])
cur = a["todo"][0]
e._from_party(cur, time.time())
check(f"asks Bob @have bone key ({sent[-1:]})", any("@have bone key" in x for x in sent))
check("Bob's '{yes: 1}' goes to the key ask", e.have_answer("Bob", "{yes: 1}"))
e._from_party(cur, time.time())
check(f"…asks him to give it ({sent[-1:]})", "@do give bone key" in sent[-1])
e.asking = {"mp": mp, "loop": False, "picks": [RAFT], "sets": [frozenset([RAFT])], "t": time.time(), "ans": {},
            "q": {"Bob": [RAFT]}, "after": None, "target": None, "leg": False, "gmp": mp}
e.have_answer("Bob", "{no}")
check(f"a raft round's '{{no}}' from Bob is the raft's ({e.asking['ans']})", e.asking["ans"].get(("Bob", RAFT)) is False)
check("…and not filed as his bone key answer", e.known_have.get(("bob", BONE), (True,))[0] is True)
e.asking = None
new([{"num": BONE, "kind": "monster", "room": (1, 1309), "what": "drop: mummy"}])
e._from_party(e.active["todo"][0], time.time())
e.cancel()
e.asking = {"mp": mp, "loop": False, "picks": [RAFT], "sets": [frozenset([RAFT])], "t": time.time(), "ans": {},
            "q": {"Bob": [RAFT]}, "after": None, "target": None, "leg": False, "gmp": mp}
e.have_answer("Bob", "{yes: 1}")
check("cancelled mid-ask: the next round hears Bob", e.asking["ans"].get(("Bob", RAFT)) is True)
e.asking = None

# ---- 2: asking_key gone, the ask's own wait doesn't crash
a = new([{"num": BONE, "kind": "monster", "room": (1, 1309), "what": "drop: mummy"}])
e._from_party(a["todo"][0], time.time())
e.asking_key = None
try:
    r = e._from_party(a["todo"][0], time.time())
    check(f"no asking_key: still waits on the answers ({r})", r is True)
except Exception as ex:
    check(f"no asking_key: still waits on the answers ({type(ex).__name__}: {ex})", False)

# ---- 3: the next monster item's dropper is hunted
g.party = {"Tester": {}}
mummy = w.monster_names.get("mummy")
a = new([{"num": BONE, "kind": "monster", "room": (1, 1309), "what": "drop: mummy"},
         {"num": RUBY, "kind": "monster", "room": (1, 2124), "what": "drop: minotaur champion"}])
b.hunt_target = a["hunt"] = mummy
g.carrying = "astral staff, bone key"
g.candidates = [(1, 2124)]; g.in_combat = False; g.view = RoomView("x", [])
e.tick()
check(f"bone key in hand: hunting the minotaur champion now ({(b.hunt_target or {}).get('name')})",
      (b.hunt_target or {}).get("name", "").lower() == "minotaur champion")

# ---- 4: dying mid-errand
a = new([{"num": RUBY, "kind": "monster", "room": (1, 2124), "what": "drop: minotaur champion"}])
e.tick()
check("waiting in the champion's room: it's hunted", b.hunt_target is not None)
try:
    b.on_death()
except Exception as ex:
    print("  (on_death:", type(ex).__name__, ex, ")")
check(f"died: errand gone, nothing hunted ({e.active is None}, {(b.hunt_target or {}).get('name')})",
      e.active is None and b.hunt_target is None)
b.dead_hold = 0; b._death_at = 0

# ---- 5: the stash was empty: on to the real Go to, with its loop
loopmp = MPath("Tidepool loop", "", "", "")
calls = []
b.goto_bg = lambda tgt, then=None, done=None, retry=False: calls.append(("goto", tuple(tgt), then))
b.start_path = lambda mp_, loop=None, checked=False: calls.append(("path", mp_.title))
b._goto_target = (1, 1813)                          # the leg's target by now: the stash room
g.carrying = "astral staff"; g.candidates = [(1, 1813)]
b.stash.busy = lambda: False
a = new([{"num": RAFT, "kind": "stash", "room": (1, 1813), "what": "stashed", "started": time.time() - 10}],
        target=(17, 1631), after=loopmp)
e.tick()
check(f"stash empty: Go to 17/1631 again with the loop after ({calls})",
      calls and calls[-1][0] == "goto" and calls[-1][1] == (17, 1631) and calls[-1][2] is loopmp)
check("…errand cleared", e.active is None)

# ---- 6: an item on the floor it can't pick up
calls.clear()
a = new([{"num": RAFT, "kind": "shop", "room": (1, 1813), "what": "sold: boatman"}])
g.candidates = [(1, 1)]; g.view = RoomView("x", []); g.view.items = [(1, "log raft")]
del sent[:]
for _ in range(12):
    e.tick()
gets = sum(1 for x in sent if x == "get log raft")
check(f"floor 'get' capped ({gets} sent), then off to the shop ({calls[-1:]})", 0 < gets <= 5 and calls)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
