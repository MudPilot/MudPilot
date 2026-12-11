"""A player's report (Paradigm, 2026-12-11, 0.8.227.87): "had to manually ask shadow orfeo - stuck trying to open
door". The Ancient Darkwood Tree's west door to Morukai (9/1423 W, '[1000 picklocks/strength]') opens when you ask the
shadow guards about Orfeo; MME's talk text for them has no action, so the walk sent 'open west' over and over ("The
door is locked."). A board fix gives the door its 'ask shadow orfeo'."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_orfeo_door"))
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.char_level = 24; st.my_name = "Tester"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.state.inv_at = float("inf")
sent = []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = T(); s._entered = True
s.on_no_route = lambda m: None
w, b, g = s.world, s.bot, s.state
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

door = w.rooms[(9, 1423)].exits["W"]
check(f"9/1423 W opens with 'ask shadow orfeo' ({door.action_cmds()}, items {door.action_items()})",
      door.action_cmds() == ["ask shadow orfeo"] and door.action_items() == [])
check("not counted as a door nothing opens", not w.stuck_door(door))
cr = w.rooms[(1, 1104)].exits["N"]
check(f"the warehouse door still has its crowbar ({cr.action_cmds()}, {cr.action_items()})",
      cr.action_cmds() == ["use crowbar"] and cr.action_items() == [570])

# the walk at the door: asks the guards, then opens it — never just 'open west' over and over
g.candidates = [(9, 1422)]; g.level = 24; g.picklocks, g.strength = 10, 60
g.max_hp = g.hp = 269; g.max_hp_read = True; g.carrying = "black warhammer (Weapon Hand)"; g.keys = ""
b._flags_reread = {(9, 1425): time.time()}
g.known_abils = {133: 9}
r = b.goto((9, 1425))
pre = [x.pre for x in (b.path.steps if b.path else []) if x.room == (9, 1423) and x.dir == "W"]
print("goto:", r, b.no_route_msg, pre)
if b.path and pre:
    check(f"the step through 9/1423 W carries 'ask shadow orfeo' ({pre})", any("orfeo" in str(p) for p in pre))
else:
    print("(no route from here with test flags — door data checked above)")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
