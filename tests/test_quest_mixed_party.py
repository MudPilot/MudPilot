"""Dan 12-25: "Sometimes it'll be 2 on different alignment and 1 already done, and 3 need it. So it needs to work no
matter who needs it, or what step they're on." The leader may be on another side (not counted), members on another
side come along, a member who's done comes along, and the one furthest behind goes first."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Leader"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
g, qr = s.state, s.questrun
AB = 127                                             # the neutral quest
last = max(x["to"] for x in qr.steps(AB))
mem = ["Neu1", "Neu2", "Evil", "Done"]
g.party = {n: {} for n in ["Leader"] + mem}
s.partysync.members = lambda: list(mem)
for n, al in (("Neu1", "Neutral"), ("Neu2", "Neutral"), ("Evil", "Evil"), ("Done", "Neutral")):
    p = s.players.get(n, create=True); p["alignment"] = al
flags = {"Neu1": 9, "Neu2": 0, "Done": last}
s.partysync.quest_flags = lambda: {n: {str(AB): v} for n, v in flags.items()}
g.alignment = "Good"                                 # the leader's on another side
fl = qr.flags(AB, party=True)
check(f"leader on another side and the evil member aren't counted ({fl})", "Leader" not in fl and "Evil" not in fl)
st_, who = qr.next_step(AB, fl)
check(f"the one furthest behind first ({st_ and (st_['from'], st_['to'])}, {who})", st_ and st_["from"] == 0 and who == ["Neu2"])
flags["Neu2"] = 9
st_, who = qr.next_step(AB, qr.flags(AB, party=True))
check(f"caught up: both on the same step ({st_ and (st_['from'], st_['to'])}, {who})", sorted(who) == ["Neu1", "Neu2"])
check("the one who's done never gets a step", "Done" not in who)
g.alignment = "Neutral"; g.abil_rows[("granted", AB)] = (4, time.time())
st_, who = qr.next_step(AB, qr.flags(AB, party=True))
check(f"a leader on this side who needs it is counted ({who})", who == ["Leader"])
# (Dan 12-25, live) Tank leads the good quest; Miserable reads Good but he's on the neutral quest (127 at 9): you can
# only do one — he comes along, no 'good' steps for him
GOOD = 126
mem[:] = ["Miserable", "Tommy", "Dimebag"]
g.party = {n: {} for n in ["Leader"] + mem}
for n in mem:
    s.players.get(n, create=True)["alignment"] = "Good"
g.alignment = "Good"; g.abil_rows = {("granted", GOOD): (9, time.time())}
lastg = max(x["to"] for x in qr.steps(GOOD))
s.partysync.quest_flags = lambda: {"miserable": {"127": 9}, "tommy": {str(GOOD): 8}, "dimebag": {str(GOOD): lastg}}
fl = qr.flags(GOOD, party=True)
check(f"on the neutral quest: not counted for the good one ({fl})", "Miserable" not in fl and fl.get("Tommy") == 8)
st_, who = qr.next_step(GOOD, fl)
check(f"Tommy's step (with the leader on it too), not Miserable ({who})", "Tommy" in who and "Miserable" not in who)
# (Dan 12-25) Quest guide → For: — just the ones picked; the rest come along
class Tel:
    connected = True
    def send_line(self, x): pass
    def close(self): pass
s.telnet = Tel(); s._entered = True
qr.members = lambda: list(mem)
qr.start(GOOD, party=True, only=["Tommy"])
fl = qr.flags(GOOD)
check(f"For: Tommy — only Tommy counted ({fl})", list(fl) == ["Tommy"] and qr.run["party"])
qr.cancel("test")
qr.start(GOOD, party=True, only=["Leader"])
check(f"For: just me — a solo run, the party along ({qr.flags(GOOD)}, party={qr.run['party']})",
      list(qr.flags(GOOD)) == ["Leader"] and not qr.run["party"])
qr.cancel("test")
qr.start(GOOD, party=True, only=["Miserable", "Tommy"])
check(f"For: picked by hand — no alignment guessing ({qr.flags(GOOD)})", set(qr.flags(GOOD)) == {"Miserable", "Tommy"})
qr.cancel("test")
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
