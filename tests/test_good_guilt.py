"""Dan, 12-17: a priest with 'Also attack good monsters' ticked swung at the boatman every 3 s ('You are overcome with
a feeling of guilt and break off your attack.'), and its Go to warned of Sheriff Lionheart / guardsman lairs as
dangerous. Good monsters only fight an evil character walking past."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_good_guilt"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Dimebag"; st.attack_good = True
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, w = s.bot, s.world
try:
    os.remove(b._aggr_file())
except OSError:
    pass
b._aggr_set = None

# 1. the guilt line: leave the boatman alone
bm = {"name": "boatman", "num": 61, "exp": 5, "hp": 10, "align": 4}
s.state.view = RoomView("Pier", {"N", "S"}, [("boatman", bm)], [], [], time.time())
check("attack_good on: boatman is a target", [m for m, _r in b.attackable()] == ["boatman"])
b._attack_cmd = ("a boatman", time.time())
b.note_line("You are overcome with a feeling of guilt and break off your attack.")
check("guilt: boatman left alone", b.attackable() == [])
gd = {"name": "guardsman", "num": 14, "exp": 75, "hp": 200, "align": 4}
ev = {"name": "cutpurse", "num": 999, "exp": 20, "hp": 20, "align": 1}
s.state.view = RoomView("Street", {"N"}, [("guardsman", gd), ("cutpurse", ev)], [], [], time.time())
check(f"…and every other good monster too, evil ones still fair game ({b.attackable()})",
      [m for m, _r in b.attackable()] == ["cutpurse"])
b._good_refused = False

# 2. good lairs aren't dangerous unless you're evil
sher = w.monster_names.get("sheriff lionheart")
if sher:
    room = next(k for k, r in w.rooms.items() if r.lair and
                str(sher["num"]) in (r.lair or "").split(":", 1)[-1].replace(" ", "").split(","))
    d = s.danger
    d.mob_dpr = lambda r: 500.0; d.my_dpr = lambda r: 10.0; d.observed = lambda r: None
    s.state.alignment = "Neutral"
    check(f"Sheriff's lair {room}, neutral char with attack_good: no danger", b.lair_danger(room)[2] is None)
    s.state.alignment = "Villain"
    check("…evil char: dangerous", b.lair_danger(room)[2] is not None)
    s.state.alignment = "Neutral"
    b._learn_aggressive("Sheriff Lionheart", sher)
    check("…or he's attacked us unprovoked", b.lair_danger(room)[2] is not None)
else:
    print("SKIP no Sheriff Lionheart in this world")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
