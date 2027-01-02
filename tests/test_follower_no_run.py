"""Dan, 01-01: "a mudpilot user shouldn't run if its following a leader. The run if below setting should be ignored
entirely unless its leading the party, or solo." Under the run line in a fight: a follower stays, a leader or a solo
character runs as before."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"
st.auto_combat = True; st.auto_rest = False; st.run_pct = 40; st.heal_before_run = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
logs = []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): pass
s.telnet = T(); s._entered = True
s.log = lambda m, *a, **k: logs.append(m)
w, b, g = s.world, s.bot, s.state
g.inv_at = float("inf")
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
room = (1, 364)
r = w.room(room)
mob = next(m for m in w.monsters.values() if m.get("exp", 0) > 0 and m.get("name") and m.get("hp", 0) < 200)
g.candidates = [room]
flees = []
b.flee = lambda *a, **k: flees.append(1)

def run(party, following):
    flees.clear(); logs.clear(); b._cool.clear()
    g.party = party
    b.x._following = following
    b.x._own_party = bool(party) and not following
    g.max_hp, g.hp = 100, 20
    g.view = RoomView(r.name, set(r.exits), [(mob["name"], mob)])
    g.in_combat = True
    b._attacked_at = time.time()
    b.tick()
    return bool(flees)

run({}, None)                                   # (the first tick only warms up)
check("solo under the run line: runs", run({}, None))
check("leading under the run line: runs", run({"Tester": {}, "Jetli": {}}, None))
ran = run({"Evolution": {}, "Tester": {}}, "Evolution")
check(f"following Evolution: doesn't run ({[l for l in logs if 'run line' in l]})", not ran)
check("…and says why", any("not running" in l for l in logs))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
