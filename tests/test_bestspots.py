"""Best spots' exp/hr estimate (2026-11-29 bug hunt, checked against Tidepool/Glades lap logs): a party shares each
kill's exp (Miserable's Tidepool kills pay 5.2k with Revolution, 10.3k solo); rests count in the seconds per kill;
the calibration compares like with like when old laps were run in a different-sized party; Best case counts magic
resist once."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.bestcase import BestCase
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
w, lb, g = s.world, s.loopbuilder, s.state
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

lairs = [k for k, r in w.rooms.items() if r.lair and lb.lair_value(k)[0] > 0][:8]
lb._pace = lambda: (1.2, 5.0)
g.party = {}
check("solo: party of one", lb.party_size() == 1)
e1, l1, hr1 = lb.estimate(30, lairs)
g.party = {"Miserable": {"class": "Mage"}, "Revolution": {"class": "Druid"}}
check("you + Revolution: party of two", lb.party_size() == 2)
e2, l2, hr2 = lb.estimate(30, lairs)
check(f"a party of two gets half the exp each ({hr1:,.0f} -> {hr2:,.0f}/hr)", abs(hr2 - hr1 / 2) < 1 and abs(e2 - e1 / 2) < 1)
check("...in the same time", abs(l1 - l2) < 0.01)
g.party = {"Revolution": {"class": "Druid"}}            # (a 'par' that doesn't list you)
check("you count even when 'par' leaves you out", lb.party_size() == 2)
g.party = {}

del lb._pace
s.stats.time_in.update({"walking": 120.0, "fighting": 200.0, "resting": 100.0})
g.steps_walked, g.kills = 100, 50
sps, spk = lb._pace()
check(f"rests count in the seconds per kill ({spk:.1f} s = (200 + 100) / 50)", abs(spk - 6.0) < 0.01)
check(f"steps unchanged ({sps:.1f} s)", abs(sps - 1.2) < 0.01)

# calibration: real 1.0M/hr in a party of two, estimate (solo now) 1.6M/hr -> the party lap is worth 2.0M solo
class MP:
    resolved = True
mp = MP()
s.paths = [mp]
s.bot.x.loop_key = lambda p: "k"
s.loopstats.all_summaries = lambda who=None: [("k", {"laps": 5, "exp_hr": 1.0e6, "party": 2})]
s.analyzer.analyze = lambda p: {"exp_hr": 1.6e6}
f, n = s.spots.calibration()
check(f"calibration scales a party-of-two loop to your party now ({f:.2f})", n == 1 and abs(f - 1.25) < 0.01)
s.loopstats.all_summaries = lambda who=None: [("k", {"laps": 5, "exp_hr": 1.0e6})]
f, n = s.spots.calibration()
check(f"old laps without a party size: as before ({f:.3f})", abs(f - 1.0e6 / 1.6e6) < 0.01)
del s.loopstats.all_summaries

import json, tempfile, time
from mudpilot import loopstats as LS
d = tempfile.mkdtemp()
s.loopstats.path = lambda: os.path.join(d, "loop_stats.json")
s.loopstats._loaded_for = None
class Loop:
    title = "Test loop"
s.bot.x.loop_key = lambda p: "test"
g.party = {"Miserable": {}, "Revolution": {}}
s.loopstats.lap_start(Loop())
s.loopstats._lap["t"] -= 60
rec = s.loopstats.lap_end(Loop())
check(f"a lap remembers the party size ({rec and rec.get('party')})", rec and rec.get("party") == 2)
sm = s.loopstats.summary("test")
check(f"...and the loop summary has it ({sm and sm.get('party')})", sm and sm.get("party") == 2)

item = {"name": "test amulet", "abils": {36: 10}}
check(f"Best case: magic resist +10 counts once ({BestCase._delta(item).get('mr')})", BestCase._delta(item).get("mr") == 10)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
