"""12-13 (omni crew, White Corridor): the black-diamond loop's last step is 'stat'. The leader took it for a room
command that moves you (a portal), waited, then 'Dimebag, Tommy didn't follow 'stat' — fetching them' and went
looking for them. A step that goes nowhere brings nobody."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import Step
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.party_teleport_bring = True
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
sent = []
s.send = lambda c, *a, **k: sent.append(c)
b = s.bot
b.send = lambda c, *a, **k: sent.append(c)
b.x.leading = lambda: True
s.state.party = {"Miserable": {}, "Dimebag": {}, "Tommy": {}}
s.state.candidates = [(7, 1530)]
step = Step(hash="x", flags=0, move="stat", room=(7, 1530), dest=(7, 1530))
b._bring = None
b._bring_party(step, "stat")
check(f"'stat' step: nobody to bring ({b._bring})", b._bring is None)
st.party_say_cmds = ["stat"]                 # learned wrongly before this fix
b._bring_party(step, "stat")
check(f"…even once learned as a party command: no '@party stat' ({sent})", not any("@party" in x for x in sent))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
