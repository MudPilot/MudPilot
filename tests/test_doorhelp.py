"""(12-10) A following MudPilot sees a party member bash a door and bashes it too: paced, max 20, stops when it opens /
we leave / they stop, waits for HP below the rest line. Leader skips '@do bash' for peers that do this."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda *a, **k: None; st.my_name = "Tommy"; st.rest_below_hp = 50
s = Session(st)
class T:
    connected = True
    def send_line(self, x): pass
    def close(self): pass
s.telnet = T()
b = s.bot; g = s.state
sent = []
b.send = lambda c, *a, **k: sent.append(c)
b.x.leading = lambda: False
g.candidates = [(1, 100)]; g.party = {"Dimebag": {}, "Tommy": {}}; g.hp, g.max_hp = 40, 40; g.in_combat = False
dh = b.doorhelp
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
def run(secs):
    for _ in range(int(secs / 1.6) + 1):
        if dh.job: dh.job["next"] = 0
        dh.tick()
dh.note_line("You see Stranger attempt to bash the door to the east.")
check("not for someone outside the party", dh.job is None)
dh.note_line("You see Dimebag attempt to bash the door to the east.")
check("starts helping a party member", dh.job is not None)
dh.tick()
check(f"bashes east ({sent})", sent == ["bash east"])
dh.tick()
check("paced (not two at once)", len(sent) == 1)
run(5)
n = len(sent)
dh.note_line("You see Dimebag bash the door to the east.")
check("stops when they get it open", dh.job is None)
run(3); check("no more bashes after it opened", len(sent) == n)

sent.clear()
dh.note_line("You see Dimebag attempt to bash the door to the north.")
for _ in range(40):
    dh.job and dh.job.__setitem__("next", 0); dh.job and dh.job.__setitem__("seen", time.time()); dh.tick()
check(f"max 20 bashes ({len(sent)})", len(sent) == 20 and dh.job is None)

sent.clear()
dh.note_line("You see Dimebag attempt to bash the door to the west.")
g.hp = 15
run(5); check("HP below the rest line: waits", not sent and dh.job)
g.hp = 40
run(2); check("…carries on once rested", sent)
g.candidates = [(1, 101)]; dh.tick()
check("stops when we've moved on", dh.job is None)

sent.clear(); g.candidates = [(1, 100)]
dh.note_line("You see Dimebag attempt to bash the door to the south.")
dh.note_line("The door is already open.")
check("stops on 'already open'", dh.job is None)
b.x.leading = lambda: True
dh.note_line("You see Dimebag attempt to bash the door to the south.")
check("leading: doesn't follow-bash", dh.job is None)
st.follower_bash_help = False; b.x.leading = lambda: False
dh.note_line("You see Dimebag attempt to bash the door to the south.")
check("off: doesn't help", dh.job is None)

# party sync: a peer whose hello says doorhelp gets no '@do bash' from the leader
s.partysync.members = lambda: ["Dimebag"]
s.partysync.answer("Dimebag", "{mpsync ok 0.8.227.81 tune doorhelp lvl=3}")
p_ = s.partysync.peers.get("Dimebag") or {}
check(f"peer's doorhelp noted ({p_})", p_.get("doorhelp") is True)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
