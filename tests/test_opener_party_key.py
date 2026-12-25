"""12-24 (Omni): crimson mist hunt — 3/605 → 3/611 Ruined Shop. The way in is through the Unholy Temple door (dragon key,
or 81 picklocks); MME has nowhere to get a dragon key, so the way was thrown out: "Only way there is through Black
Wasteland — avoided, so not going". Tommy had one. With party members, that way counts (errands asks them)."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
st.auto_get_items = True; st.check_needed_items = True; st.avoid_mode = "avoid"
st.char_class = "Ranger"; st.char_level = 30
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
b, w = s.bot, s.world
s.state.candidates = [(3, 605)]
s.state.carrying, s.state.keys = "icehammer (Two handed)", "glass key"
logs = []
b.log = lambda m, *a, **k: logs.append(m)
b.can_pick_doors = lambda *a, **k: False
bw = [k for k, r in w.rooms.items() if "black wasteland" in (r.name or "").lower()]
check(f"Black Wasteland is avoided ({len(b.avoid_for((3, 611), (3, 605)) or ())} rooms)",
      any(k in (b.avoid_for((3, 611), (3, 605)) or ()) for k in bw))
s.state.party = {}
solo = b._plan_route((3, 605), (3, 611))
solo_thru = solo is not None and any(ex.to in set(bw) for ex in solo)
s.state.party = {"Miserable": {}, "Tommy": {}}
b._opener_ok = {}
r = b._plan_route((3, 605), (3, 611))
thru = r is not None and any(ex.to in set(bw) for ex in r)
check(f"in a party: a way in that keeps out of Black Wasteland ({None if r is None else len(r)} steps)", r is not None and not thru)
check("it goes through the Unholy Temple door (the dragon key)", r is not None and any(ex.to == (3, 607) for ex in r))
# …but a boss hunt never fetches anything for one lair (12-24: Tommy farmed the five fangs for a dragon key)
check("hunt: 3/611 isn't reachable with what we carry", not s.bosshunt._reachable((3, 611)))
check("hunt: 3/601 is", s.bosshunt._reachable((3, 601)))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
