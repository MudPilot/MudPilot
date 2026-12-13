"""12-13, the Catacombs on the plain game's map: 'use fork east' → "You must have that item readied to use it!" then
'There is no exit in that direction!' — MudPilot walled the exit and every Go to to the necromancer said 'no walkable
route'. 'eq fork' ("You are now holding titanium fork.") then 'use fork east' works. Now the item is equipped first
(and not again once it's held), and a 'no exit' right after 'not readied' isn't a wall."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, itemspells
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
w = s.world
inv = ("rigid leather pants (Legs), witchwood spear (Two handed), potion of levitation, titanium fork, "
       "magical quartz rod, log raft")
r_ = itemspells.ready_use(w, "use fork east", inv)
check(f"fork in the pack: equip it, use it, weapon back ({r_})",
      r_ and r_[:2] == ["eq titanium fork", "use titanium fork east"] and r_[2:] == ["eq witchwood spear"])
# the plain map: no wear slot for the fork — still equipped first, weapon back after
fork = next(g for g in w.gear.values() if g.get("name") == "titanium fork")
was = fork.get("Worn"); fork["Worn"] = 0
r_ = itemspells.ready_use(w, "use fork east", inv)
check(f"no wear slot: eq, use, weapon back ({r_})",
      r_ == ["eq titanium fork", "use titanium fork east", "eq witchwood spear"])
fork["Worn"] = was
for slot in ("Readied", "Held"):
    check(f"already {slot}: just use it", itemspells.ready_use(w, "use fork east",
                                                            inv.replace("titanium fork,", f"titanium fork ({slot}),")) is None)
check("a key is used from the pack", itemspells.ready_use(w, "use lion key w", inv + ", golden lion key") is None)
check("an item we don't carry: as written", itemspells.ready_use(w, "use sceptre north", inv) is None)
check("'#etc' item spells still expand", itemspells.expand(w, "#zz", inv) is None)

# 'aim fork', not 'use fork' (Dan tried them all) — on every board
ex_ = w.room((9, 1034)).exits.get("W") if w.room((9, 1034)) else None
if ex_ is not None and ex_.action_cmds():
    check(f"the Catacombs fork wall: 'aim fork west' ({ex_.action_cmds()})", ex_.action_cmds() == ["aim fork west"])
    r_ = itemspells.ready_use(w, ex_.action_cmds()[0], inv)
    check(f"…equipped first ({r_})", r_ and r_[0] == "eq titanium fork" and r_[1] == "aim titanium fork west")
b = s.bot
b.note_line("You must have that item readied to use it!")
check("'not readied' noted and the pack re-read", time.time() - getattr(b, "_unready_at", 0) < 2
      and "i" in s.telnet.sent)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
