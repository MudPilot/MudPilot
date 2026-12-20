"""12-19 (party of four on the plain game's map, Go to 3/607 over the river): the '@have log raft' round was out, the
player typed 'give log to hog' — "You just gave log raft to Hog." — and Hog (who doesn't answer @have) was still
counted as having none: "Hog didn't answer @have — getting them one anyway", a second raft, "2,980 copper short …
to the bank first". A raft we see handed over (ours or typed by hand) is theirs now: the round counts it, and the next
round doesn't ask about it. Someone's chat with those words in it doesn't count."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from types import SimpleNamespace as NS
from mudpilot import config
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
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet = Tel(); s._entered = True
b, er, w = s.bot, s.bot.errands, s.world
raft = w.item_names["log raft"]["num"]
skiff = w.item_names["wooden skiff"]["num"]
boats = frozenset([raft, skiff])
mp = NS(title="Go to 3/607 Unholy Temple", steps=[])
gave_up, started, logs = [], [], []
b.give_up = lambda why, *a, **k: gave_up.append(why) or True
b.start_path = lambda *a, **k: started.append(a)
b.partyflags.check = lambda *a, **k: False
_log = b.log
b.log = lambda m, *a, **k: logs.append(m)


def round_():
    er.active = None
    er.known_have.clear(); er.given_to.clear(); er._recent_yes = set()
    er.asking = {"mp": mp, "loop": False, "picks": [raft], "sets": [boats], "t": time.time() - 20,
                 "ans": {("Tommy", raft): True}, "q": {"Tommy": [], "Hog": [raft, skiff]}, "after": None,
                 "target": None, "leg": False, "gmp": mp}


# 1) handed over by hand during the round: Hog has one, the walk goes on — no raft bought for him
round_(); started.clear()
b.note_line("[HP=293/MA=52]:You just gave log raft to Hog.")
er._asking_tick()
check(f"handed over during the round: walks on ({logs[-1:]})", started and not er.active and not gave_up)
check("no 'didn't answer — getting them one'", not any("didn't answer" in m for m in logs))

# 2) the round without it: still buys one (the fix doesn't hide a real 'none')
round_(); started.clear(); logs.clear()
er.source_for = lambda num, *a, **k: {"num": num, "kind": "shop", "room": (1, 1813), "what": "sold: Boat Launch",
                                      "dist": 5}
er._asking_tick()
todo = (er.active or {}).get("todo") or []
check(f"no hand-over: still buys Hog one ({todo[:1]})", todo and todo[0].get("for") == "Hog" and not started)

# 3) chat that has the words in it: not a hand-over
round_(); started.clear()
er.source_for = lambda num, *a, **k: {"num": num, "kind": "shop", "room": (1, 1813), "what": "sold: Boat Launch",
                                      "dist": 5}
b.note_line('Tommy says "you just gave log raft to Hog"')
er._asking_tick()
check("someone's chat isn't a hand-over", er.active and not started)

# 4) the next round after a hand-over doesn't ask about it
er.active = None; er.asking = None; er._rounds.clear(); er.given_to.clear(); er.known_have.clear()
s.state.party = {"Leader": {}, "Hog": {}}
s.comeback.leading = lambda: True
b.note_line("You give wooden skiff to Hog.")
s.telnet.sent.clear()
er.party_check(mp, False, [set(boats)])
check(f"handed one a moment ago: not asked again ({s.telnet.sent})", not any("@have" in x for x in s.telnet.sent))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
