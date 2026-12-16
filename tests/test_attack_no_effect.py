"""Dan, 12-16 (Omni, a dark cavern): 'bash angry dark priest' → "Your command had no effect." every few seconds for
minutes. In the dark the room never shows, so a monster that had walked in stayed on the list after it had gone. Our
own attack answered 'no effect' = it isn't here: off the list. One that walks in again is fought again."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
out, logs = [], []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): out.append(x)
    def close(self): pass
s.telnet = T(); s._entered = True
s.log = lambda m, *a, **k: logs.append(m)
b, g, w = s.bot, s.state, s.world
name = "angry dark priest" if w.identify_monster("angry dark priest") else next(iter(w.monster_names))
rec = w.identify_monster(name)
check(f"a real monster to use ({name})", rec)
g.view = RoomView("(dark)", None, t=time.time())
g.view.monsters = [(name, rec)]

def feed(line):
    s._line([(line, None)])

atk = f"bash {b.target_word((name, rec))}"
b.send(atk)
b._attack_cmd = (atk, time.time())
feed("Your command had no effect.")
check(f"our attack had no effect: off the list ({g.view.monsters})", not g.view.monsters)
check("…and the log says why", any("isn't here" in l for l in logs))

# someone else's 'no effect' (a path command) after the attack: the list stays
g.view.monsters = [(name, rec)]
b.send(atk); b._attack_cmd = (atk, time.time())
b.send("say hello")
feed("Your command had no effect.")
check("a later command's 'no effect': the monster stays", g.view.monsters)
# an old attack (over 4 s ago): stays
g.view.monsters = [(name, rec)]
b.send(atk); b._attack_cmd = (atk, time.time() - 6)
feed("Your command had no effect.")
check("an attack long ago: the monster stays", g.view.monsters)
# another monster in the room is kept
other = next(n for n in w.monster_names if n != name)
g.view.monsters = [(name, rec), (other, w.monster_names[other])]
b.send(atk); b._attack_cmd = (atk, time.time())
feed("Your command had no effect.")
check(f"only the one we attacked comes off ({[m[0] for m in g.view.monsters]})",
      [m[0] for m in g.view.monsters] == [other])
# it walks back in: on the list again
g.view.monsters = []
g.pending.clear()
feed(f"An {name} walks into the room from the northeast." if name[0] in "aeiou" else
     f"A {name} walks into the room from the northeast.")
check(f"walks back in: fought again ({[m[0] for m in g.view.monsters]})", any(m[0].lower() == name for m in g.view.monsters))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
