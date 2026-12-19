"""12-19, Dan: on the way to the Champion of Blood, the errand went for the runed key (dark wizard drop) after the
party said they had none — then 'Tommy picks up runed key.' beat our 'get'. It stood in the Spartan Bedroom checking
its own pack for 3 minutes. Now a member picking up the item we're after is asked to hand it over at once."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
s.telnet.sock = object()
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
b, g, er, w = s.bot, s.state, s.bot.errands, s.world
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

def num(name):
    return next(n for n, i in w.items.items() if (i.get("name") or "").lower() == name)
RUNED, SKULL = num("runed key"), num("skull key")
g.party = {"Miserable": {}, "Tommy": {}, "Dimebag": {}}
g.candidates = [(7, 1258)]
now = time.time()
er.active = {"todo": [{"num": RUNED, "kind": "drop", "party_done": True},
                      {"num": SKULL, "kind": "drop", "party_done": True}],
             "then": [], "at": None, "tries": 0}
b.note_line("Tommy picks up runed key.")
sent.clear(); er.tick()
check(f"Tommy picked up the runed key: asked to hand it over ({sent})", "/Tommy @do give runed key to Miserable" in sent)
b.note_line("Dimebag picks up skull key.")
check("the skull key (next on the list) will be asked for again when its turn comes",
      "party_done" not in er.active["todo"][1] and er.known_have.get(("dimebag", SKULL), (False,))[0])
b.note_line("Hog picks up runed key.")      # not in the party: nothing
check("someone outside the party: ignored", ("hog", RUNED) not in er.known_have)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
