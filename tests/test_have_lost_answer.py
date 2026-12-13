"""12-13 (party of three on the plain game's map): 'Not walking Go to 9/1129: the party needs potion of levitation for
Dimebag — no shop we can get to sells it', with the potion in Dimebag's pack. He answered '{yes: potion of
levitation}' to both @have rounds, but the game lost that telepath the second time (22 s after the first).
Now: an unanswered question is asked again; a 'yes' from the last few minutes fills in for a lost answer; and an item
an NPC hands out (the alchemist's potion) is fetched for a member like a shop item — asked for, then given."""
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
pot = w.item_names["potion of levitation"]["num"]
mp = NS(title="Go to 9/1129 Catacombs", steps=[])
gave_up, started = [], []
b.give_up = lambda why, *a, **k: gave_up.append(why) or True
b.start_path = lambda *a, **k: started.append(a)
b.partyflags.check = lambda *a, **k: False
sent = s.telnet.sent

def round_(recent_yes=False):
    er.known_have.clear()
    if recent_yes:
        er.known_have[("dimebag", pot)] = (True, time.time() - 22)
    er._recent_yes = {("Dimebag", pot)} if recent_yes else set()
    er.asking = {"mp": mp, "loop": False, "picks": [pot], "sets": [frozenset([pot])], "t": time.time() - 20,
                 "ans": {}, "q": {"Dimebag": [pot]}, "after": None, "target": None, "leg": False, "gmp": mp}

# 1) lost answer, no earlier yes: asked again (not given up)
round_(); gave_up.clear(); sent.clear()
er.asking["heard"] = {"Dimebag"}       # (he answered the raft/skiff/canoe ones; the potion's answer got lost)
er._asking_tick()
check(f"no answer: asks again ({sent})", "/Dimebag @have potion of levitation" in sent and not gave_up)
er.have_answer("Dimebag", "{yes: potion of levitation}")
er.asking["t"] -= 20
er._asking_tick()
check("answered the second time: walks on", started and not gave_up)

# 2) lost answer, but he said yes 22 s ago: counts, walks straight on
round_(recent_yes=True); started.clear(); sent.clear()
er._asking_tick()
check(f"a yes 22 s ago fills in: walks on, nothing re-asked ({sent})", started and not sent and not gave_up)

# 3) he really has none: the alchemist's potion is asked for and handed over, not 'no shop sells it'
round_(); started.clear()
er.asking["reasks"] = 2
er.source_for = lambda num, *a, **k: {"num": num, "kind": "ask", "room": (6, 645), "what": "the alchemist",
                                      "cmd": "ask alchemist potion", "dist": 10}
er._asking_tick()
todo = (er.active or {}).get("todo") or []
check(f"no potion: fetched from the alchemist for him ({todo[:1]})", not gave_up and todo and todo[0]["kind"] == "ask"
      and todo[0]["for"] == "Dimebag")
s.state.candidates = [(6, 645)]
b.ready = lambda *a, **k: True
sent.clear(); er.tick()
check(f"asks the alchemist ({sent})", "ask alchemist potion" in sent)
er.active["todo"][0]["bought"] -= 5
er.tick()
check(f"…and gives it to him ({sent[-1:]})", sent and sent[-1] == "give potion of levitation to Dimebag")
# 4) handed a raft 2 s ago: the next round asks only about the potion (Dan: the giver knows they have it)
raft = w.item_names["log raft"]["num"]
er.active = None; er.asking = None; er._rounds.clear()
s.state.party = {"Leader": {}, "Dimebag": {}}
s.comeback.leading = lambda: True
er.given_to[("dimebag", raft)] = time.time() - 2
sent.clear()
er.party_check(mp, False, [{raft}, {pot}])
check(f"raft just handed over: asks only about the potion ({sent})",
      sent == ["/Dimebag @have potion of levitation"] and er.asking["ans"].get(("Dimebag", raft)))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
