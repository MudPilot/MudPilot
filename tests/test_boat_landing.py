"""0.8.189 (realm walk sweep): aboard a boat the walk waits until it lands ('At sea — about N s to go'). The Kingsport
boat lands on 14/702 Kingsport Harbor, Wharf — one of 45 rooms of that name, so the room tracker can't say which
and the walk sat on the wharf until its estimate plus 90 s ran out. The landing room among the look-alikes is
landing."""
import os, sys, tempfile, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_boat"))
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.char_level = 55
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
b, g, w = s.bot, s.state, s.world
twins = [k for k in w.rooms if w.room(k).name == "Kingsport Harbor, Wharf"]
check(f"the wharf has look-alikes ({len(twins)})", len(twins) > 10 and (14, 702) in twins)
now = time.time()
b._boat = {"land": (14, 702), "until": now + 590, "secs": 500}
g.candidates = [(14, 721)]                      # aboard the Swiftwind
check("aboard: still at sea", b._at_sea(now) and b._boat)
g.candidates = list(twins)                       # ashore on 'a' Kingsport Harbor, Wharf
check(f"ashore on a wharf look-alike: landed ({b.status})", not b._at_sea(now + 30) and not b._boat)
check(f"…placed on the landing room ({g.room})", g.room == (14, 702) and "Landed" in logs)
b._boat = {"land": (14, 702), "until": now + 590, "secs": 500}
g.candidates = [(14, 759)]                       # still at the far dock (boarding): not landed
check("somewhere else: still at sea", b._at_sea(now) and b._boat)
# 0.8.227.16 (Dan, 11-28): he used a token of Silvermere out of the voyage; it sat on the Silvermere pier 'At sea —
# about 22 s to go' and wouldn't walk his new Go to. A known room off the ship (not the boarding room) ends it.
ship = b._ship_rooms((14, 715, 723))
check(f"the Swiftwind's rooms ({len(ship)}) are the ship's only", len(ship) > 20 and all(
    w.room(r).name.startswith("Aboard the Swiftwind") for r in ship))
def board():
    b._boat = {"land": (14, 1812), "until": time.time() + 590, "secs": 500, "from": (14, 759), "ship": ship}
board(); g.candidates = [(14, 759)]
check("still on the wharf (boarding): at sea", b._at_sea(time.time()) and b._boat)
board(); g.candidates = [(14, 717)]
check("in the crew quarters: at sea", b._at_sea(time.time()) and b._boat)
board(); g.candidates = [(14, 715), (14, 716)]
check("crew quarters look-alikes: at sea", b._at_sea(time.time()) and b._boat)
board(); g.candidates = [(1, 1813)]; logs.clear()
check(f"tokened to the Silvermere pier: off the boat ({logs})", not b._at_sea(time.time()) and not b._boat
      and any("Off the boat" in m for m in logs))
b._boat = {"land": (14, 702), "until": time.time() + 590, "secs": 500}; g.candidates = [(1, 1813)]
check("an old-style voyage with no ship rooms: waits as before", b._at_sea(time.time()) and b._boat)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
