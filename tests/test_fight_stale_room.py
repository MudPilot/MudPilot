"""Report 12-13: 'e' went out, then 'bs fierce dark mage' — "Your command had no effect": the mage was in the room we'd
just left. No attack while a step is on its way and its room isn't in yet."""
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
st = config.Settings(); st.save = lambda: None; st.my_name = "Ranger"; st.auto_combat = True
st.attack_cmd = "a {target}"; st.bs_attacks = False; st.attack_spells = []; st.auto_spells = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
b.log = lambda m, *a, **k: None
sent = []
b.send = lambda c, *a, **k: sent.append(c)
rec = s.world.monster_names.get("orc") or next(iter(s.world.monster_names.values()))
g.view = RoomView("Small Path", ["east", "west"]); g.view.monsters = [(rec["name"], rec)]
g.view.t = time.time() - 2
g.move_sent_at = time.time(); g.pending = [("move", "E", time.time())]
b.fight([(rec["name"], rec)])
check(f"a step on its way: no attack at the room behind ({sent})", not sent)
g.pending = []; g.move_sent_at = time.time() - 10
b._cool = {}
b.fight([(rec["name"], rec)])
check(f"room in: attacks as usual ({sent})", any(rec["name"].split()[-1] in c for c in sent))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
