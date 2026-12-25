"""Dan 12-25: "a character that's already quested should be able to lead a smaller character through a quest —
@'ing them to ask the questions". The leader is done (flag 12): the run picks the small one's step, sends them the
'@do', never asks for itself; class/race-locked steps count the party."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, questrun
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def __init__(self): self.sent = []
    def send_line(self, x): self.sent.append(x)
    def close(self): pass
st = config.Settings(); st.save = lambda: None; st.my_name = "Leader"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
s.telnet = Tel(); s._entered = True
b, g, qr, w = s.bot, s.state, s.questrun, s.world
sent = s.telnet.sent
logs = []
s.on_alert = lambda m, *a, **k: None
_log = s.log
s.log = lambda m, *a, **k: (logs.append(m), _log(m, *a, **k))
for k_ in ("SETTLE_SECS", "START_GRACE", "DO_GAP", "AFTER_DO"):
    setattr(questrun, k_, 0)
questrun.HAVE_SECS = 0.2
g.level = 30
goes = []
b.goto = lambda room, *a, **k: (goes.append(tuple(room)), setattr(b, "walking", True), True)[2]
b.goto_bg = lambda room, then=None, done=None, **k: (goes.append(tuple(room)), setattr(b, "walking", True))
held = {"v": set()}
b.held_items = lambda: set(held["v"])
plans = []
b.errands.plan = lambda mp, loop, nums, near=None, **k: (plans.append((list(nums), k)), (True, ""))[1]
AB = 134
MEM = ["Shorty"]
g.party = {n: {} for n in ["Leader"] + MEM}
s.partysync.members = lambda: list(g.party)
g.abil_rows[("granted", AB)] = (12, time.time())                       # the leader: done
s.partysync.peers["Shorty"] = {"rest": 0, "hp": 100, "ma": 100, "t": time.time(), "q": {str(AB): 0}}
st_, who = qr.next_step(AB)
check(f"next step is Shorty's first ({st_ and st_['how']}, {who})", st_ and st_["from"] == 0 and who == ["Shorty"])
g.candidates = [tuple(st_["where"])]; b.walking = False
qr.start(AB, party=True)
for _ in range(12):
    if qr.run:
        qr.run["asked"] = 0; qr.run["t"] -= 100
    qr.tick()
cmd = st_.get("cmd")
check(f"Shorty told '@do {cmd}' ({[x for x in sent if '@do' in x][:2]})", any(x == f"/Shorty @do {cmd}" for x in sent))
check(f"the leader doesn't ask for itself ({[x for x in sent if x == cmd]})", cmd not in sent)
qr.cancel("test")

# class / race locks: the leader's class isn't the step's, Shorty's is
from mudpilot.questnames import fits_party
w.char = dict(w.char or {}, **{"class": 1, "race": 1, "party_classes": [], "party_races": []})
req = {"classes": [5], "races": []}
check("solo, not your class: hidden", not fits_party(w, req))
w.char["party_classes"] = [5]
check("a party member's class: shown (you lead them)", fits_party(w, req))
w.char["party_classes"] = [None]
check("a member's class not known yet: shown", fits_party(w, req))
w.char["party_classes"] = [7]
check("nobody's: hidden", not fits_party(w, req))
w.char.update({"party_races": [3]})
check("races the same way", fits_party(w, {"races": [3]}) and not fits_party(w, {"races": [9]}))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
