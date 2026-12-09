"""Errands fixes from DECISIONS_1130 (review 8, p:errands):
- a farm 'tour' of a single room (every other lair farther than LAIR_HOP) stood in that room up to 45 min: it's the
  plain monster wait now
- the shop was picked by distance only: a cheaper shop a little farther off wins, a dearer one next door still
  beats a cheap one far away
- 'You cannot afford' on our own buy: to the bank after that buy, not after 3 tries
- no overall limit on the walk to the item room: given up after WALK_MINS
- a restart mid-errand on a plain path (not a Go to) lost the path: resume.json keeps it"""
import json, os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_errands_p1130"))
from mudpilot import config, control, errands as errmod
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

SERPENT, RAFT = 593, 690
g.candidates = [(1, 1)]
g.party = {"Tester": {}}

# ---- review 8: a one-room 'tour' is the plain monster wait
src = e.source_for(SERPENT)
check(f"dark monk lairs close together: a farm round them ({(src or {}).get('kind')}, "
      f"{len((src or {}).get('rooms') or [])} rooms)", src and src["kind"] == "farm" and len(src["rooms"]) > 1)
e.LAIR_HOP = 0                                      # every other lair 'too far': a tour of one room
src = e.source_for(SERPENT)
check(f"…every other lair too far: kind 'monster', not a one-room farm ({(src or {}).get('kind')})",
      src and src["kind"] == "monster" and not src.get("rooms") and src.get("room"))
del e.LAIR_HOP

# ---- p:errands: price weighs in the shop pick
real_dm = w.dist_map
def rank(d, cands, cash=None):
    w.dist_map = lambda *a, **k: dict(d)
    g.wealth = cash
    try:
        return e._rank(cands, (1, 1), None, RAFT, 55, None, set())
    finally:
        w.dist_map = real_dm
A, B = (1, 10), (1, 20)
shops = [("shop", A, "sold: near", {"price": 2000}), ("shop", B, "sold: far", {"price": 1000})]
r = rank({A: 10, B: 30}, shops)
check(f"half the price 20 rooms farther: the cheaper shop ({r[2]}, walk {r[5]})", r[2] == B and r[5] == 30)
r = rank({A: 10, B: 200}, shops)
check(f"half the price 190 rooms farther: the near one ({r[2]})", r[2] == A)
r = rank({A: 10, B: 12}, [("shop", A, "x", {"price": 1050}), ("shop", B, "y", {"price": 1000})])
check(f"under a gold piece apart: just the nearer ({r[2]})", r[2] == A)
r = rank({A: 10, B: 150}, shops, cash=1500)
check(f"the near one costs more than you carry, the far one doesn't: the far one ({r[2]})", r[2] == B)
r = rank({A: 10, B: 30, (1, 40): 25}, shops + [("ask", (1, 40), "ask", {})])
check(f"an ask 25 rooms off beats the dearer shop's 10 + price ({r[1]}, {r[2]})", r[1] == "ask")
g.wealth = None
src = e.source_for(RAFT)
check(f"source_for still works and carries the price ({(src or {}).get('room')}, {(src or {}).get('price')})",
      src and src["kind"] == "shop" and src.get("price"))

mp = MPath("Go to 1/2 Somewhere", "", "", "")
gaveup = []
b.give_up = lambda why, *a, **k: (gaveup.append(why), e.cancel())
def new(todo, target=(1, 2), then=None):
    e.cancel(); b.hunt_target = None
    e.active = {"todo": todo, "then": then or (mp, False), "started": time.time(), "at": None, "tries": 0,
                "after": None, "target": target}
    return e.active

# ---- p:errands: the bank after the first 'You cannot afford'
banked = []
e._bank_for = lambda cur, a: (banked.append(a["tries"]), True)[1]
g.candidates = [(1, 1813)]; g.in_combat = False; g.view = RoomView("x", []); g.carrying = "astral staff"
a = new([{"num": RAFT, "kind": "shop", "room": (1, 1813), "what": "sold: boatman"}])
s.remote.making_room = lambda: False
s.remote.needs_room = lambda nm: False
del sent[:]
e.tick()
check(f"buys the raft ({sent})", "buy log raft" in sent and a["tries"] == 1)
e.note_line("You cannot afford log raft.")
e.tick()
check(f"'cannot afford' after the first buy: to the bank now (bank after try {banked})", banked == [1])
del e._bank_for

# ---- p:errands: the walk to the item room gives up after WALK_MINS
gone = []
b.goto_bg = lambda tgt, then=None, done=None, retry=False: gone.append(tuple(tgt))
g.candidates = [(1, 1)]
a = new([{"num": RAFT, "kind": "shop", "room": (1, 1813), "what": "sold: boatman"}])
del gaveup[:]
e.tick()
cur = a["todo"][0]
check(f"walks to the shop, the clock starts ({gone[-1:]}, {'walk_t0' in cur})", gone[-1:] == [(1, 1813)]
      and cur.get("walk_t0"))
cur["walk_t0"] = time.time() - errmod.WALK_MINS * 60 - 5
n = len(gone)
e.tick()
check(f"…{errmod.WALK_MINS} min later still not there: errand given up ({gaveup})", gaveup and e.active is None
      and len(gone) == n)

# ---- p:errands: a restart mid-errand on a plain path keeps the path
tmp = tempfile.mkdtemp()
box = control.ControlBox(s, folder=os.path.join(tmp, "control"))
class T:
    connected = True
    def send_line(self, x): pass
    def close(self): self.connected = False
s.telnet = T()
loop = MPath(name="Tidepool", author="", start_hash="a", end_hash="a", filename=r"C:\x\Tidepool.mp")
s.paths = [loop]
leg = MPath(name="Go to 1/1813 Boat Launch", author="", start_hash="a", end_hash="b")
b.path, b.walking, b.loop, b.after_goto, b._goto_target = leg, True, False, None, (1, 1813)
new([{"num": RAFT, "kind": "shop", "room": (1, 1813), "what": "sold: boatman"}], target=None, then=(loop, True))
box.write_resume()
r = json.load(open(os.path.join(box.dir, "resume.json"), encoding="utf-8"))
check(f"walking the leg: resume.json has the loop, not the shop's Go to ({r['path_file']}, {r['goto']})",
      r["path_file"] == "Tidepool.mp" and r["walking"] and not r["goto"] and r["loop"])
b.walking, b.path = False, None                      # in the shop, buying
box.write_resume()
r = json.load(open(os.path.join(box.dir, "resume.json"), encoding="utf-8"))
check(f"standing in the shop: still the loop ({r['path_file']}, walking {r['walking']})",
      r["path_file"] == "Tidepool.mp" and r["walking"])
s.bot.errands.active = None
s._drop_resume = None
box.load_resume()
check("…carried on with the loop after the restart", s._drop_resume and s._drop_resume["path"] is loop)
# a Go to errand still keeps its real goal
b.path, b.walking = leg, True
new([{"num": RAFT, "kind": "shop", "room": (1, 1813), "what": "sold: boatman"}], target=(17, 1631),
    then=(MPath("Go to 17/1631", "", "", ""), False))
box.write_resume()
r = json.load(open(os.path.join(box.dir, "resume.json"), encoding="utf-8"))
check(f"a Go to's errand: its real goal as before ({r['goto']})", r["goto"] == [17, 1631])

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
