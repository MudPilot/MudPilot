"""Grimor 12-02: auto-wear put on the PREVIOUS upgrade. A room shown twice queued the boots twice, so each later
pickup sent 'wear <last item>' ("You do not have ... left unequipped") and the new one waited (gearwatch.py)."""
import os, sys, shutil, tempfile
_tmp = tempfile.mkdtemp()
os.environ["MUDPILOT_DATA_DIR"] = os.path.join(_tmp, "data")      # never the real data folder
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
db = os.path.join(_tmp, "world.db")
shutil.copy2(os.path.join(config.BUNDLED_DIR, "Paradigm.db"), db)
st = config.Settings(); st.save = lambda: None; st.my_name = "Grimor"; st.board = "Paradigm"
st.auto_combat = False; st.auto_rest = False; st.auto_bless = False; st.auto_spells = False
s = Session(st, world_path=db); s._no_log_file = True
sent, logs = [], []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
s.log = lambda m, *a, **k: logs.append(m)
s.on_alert = lambda m: None
s.notify.send = lambda kind, msg, force=False: None
gw = s.gearwatch
ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)

st.char_class = "Cleric"; s.state.char_class = "Cleric"; s.state.level = 1; s.state.strength = 60
st.gear_watch = True; st.gear_grab_upgrades = True; st.gear_auto_wear = True
st.get_item_cmd = "get {item}"
s.state.in_combat = False
s.state.carrying = ("padded helm (Head), padded vest (Torso), padded gloves (Hands), padded pants (Legs), "
                    "padded boots (Feet), club (Weapon Hand)")
for nm in ("hardened leather boots", "serpent armbands", "travelers cloak"):
    check(f"{nm} is an upgrade", gw.upgrade(nm) is not None)

def wears():
    return [x for x in sent if x.startswith("wear ")]

# the shop room is shown twice → 'get' twice, one pickup, one "You don't see"
s.state.view = RoomView("Skali's Fine Armour, Front Room", {"S", "E", "W"}, items=[(1, "hardened leather boots")])
gw.on_room(s.state); gw.on_room(s.state)
gw.feed_line("You took hardened leather boots.")
gw.feed_line("You don't see hardened leather boots here.")
check(f"boots worn on pickup ({wears()})", wears() == ["wear hardened leather boots"])
s.state.carrying = s.state.carrying.replace("padded boots (Feet)", "hardened leather boots (Feet), padded boots")

sent.clear()
gw.feed_line("You took serpent armbands.")
check(f"armbands worn, not the boots again ({wears()})", wears() == ["wear serpent armbands"])
s.state.carrying += ", serpent armbands (Arms)"

sent.clear()
gw.feed_line("You took travelers cloak.")
check(f"cloak worn, not the armbands ({wears()})", wears() == ["wear travelers cloak"])
check("nothing stale left queued", not gw.pending_wear)

shutil.rmtree(_tmp, ignore_errors=True)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
