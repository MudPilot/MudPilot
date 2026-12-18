"""Dan, 12-17: "avoid dark areas without a light or go buy a lantern … unless its an almost always dark area like 2nd
level of the pyramid". Buddy (golden belt, +25 Illumination: sees at -175, not at -200) took Gnaj's pitch-black
tunnels (-250) to the Diamond Mine with no light and was mobbed. Dark lairs a light would fix, with no light to use,
count as dangerous for routing; rooms no light helps (-999) don't; with 'Ready a carried light' on, a Go to that
still goes through them buys a lantern first."""
import os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_dark_route"))
try:
    sys.stdout.reconfigure(errors="replace")
except Exception:
    pass
from mudpilot import config
from mudpilot.session import Session

ok = True
def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n, flush=True)

st = config.Settings(); st.save = lambda: None; st.my_name = "Buddy"; st.char_class = "Paladin"
st.auto_light = False; st.light_cmd = ""; st.auto_light_items = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, w = s.bot, s.world
g = s.state
g.level = 50; g.max_hp = g.hp = 936; g.ac = 109; g.dr = 27; g.char_class = "Paladin"
g.carrying = "platinum greathelm (Head), golden belt (Waist), Darkbane (Weapon Hand), mine pass, rope and grapple"
g.candidates = [(15, 183)]
logs = []
b.log = lambda m, *a, **k: logs.append(m)
w.danger_fn = b.danger_room

check("Gnaj's tunnel lair (-250), no light: dark-blind", b.dark_blind((15, 1310)))
check("Orc Barracks (-175, the belt's +25 sees it): not", not b.dark_blind((15, 142)))
pyr = next((k for k, r in w.rooms.items() if k[0] == 12 and int(r.light or 0) <= -999 and r.lair), None)
if pyr:
    check(f"pyramid level 2 lair {pyr} (-999, no light helps): not", not b.dark_blind(pyr))
r = b.plan_route((15, 183), (15, 1769))
rooms = [tuple(e.to) for e in r] if r else []
check(f"Diamond Mine Go to goes round Gnaj's tunnels ({len(rooms)} rooms)",
      rooms and not any(x[0] == 15 and 1286 <= x[1] <= 1440 for x in rooms))
check("…and round the Webbed Mine", rooms and not any(x[0] == 15 and 1520 <= x[1] <= 1610 for x in rooms))

st.auto_light = True; st.light_cmd = "cast light"; b._danger_key = None
check("a light spell: Gnaj's lair is fine", not b.dark_blind((15, 1310)))
st.auto_light = False; st.light_cmd = ""
st.auto_light_items = True
g.carrying += ", lantern"
b._danger_key = None
lan = b.lights.strength_of("lantern")
check(f"a lantern ({lan}) in the pack, Ready a carried light on: fine", lan >= 100 and not b.dark_blind((15, 1310)))
st.auto_light_items = False; b._danger_key = None
check("…lantern but the setting off (nothing lights it): still dark-blind", b.dark_blind((15, 1310)))

# no light, Ready a carried light on: a Go to that must cross dark lairs buys one first
st.auto_light_items = True
g.carrying = g.carrying.replace(", lantern", "")
g.wealth = 100000
started = []
s.trips.start_trip = lambda mp, kind, room, cmds, why: (started.append((kind, room, cmds, why)),
                                                        setattr(s.trips, "trip", {"kind": kind}))[-1] is None
plan = b.lights.buy_plan([(15, 1310)])
if plan:
    went = b.lights.goto_first([(15, 1310)], (15, 1769))
    check(f"Go to through dark lairs, no light: off to buy a {plan[0]['name']} first ({started[:1]})",
          went and started and started[0][0] == "buy")
    check("…and the Go to is planned again after the trip", s.trips.trip.get("goto") == (15, 1769))
else:
    print("SKIP no shop sells a strong enough light near enough")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
