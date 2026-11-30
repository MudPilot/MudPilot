"""0.8.227.11 (Dan): treasure digging out of spades → open the chests, drop the cheap loot, keep the rest, loop Tidepool."""
import os, sys, time, shutil, tempfile
from types import SimpleNamespace as NS
_tmp = tempfile.mkdtemp()
os.environ["MUDPILOT_DATA_DIR"] = os.path.join(_tmp, "data")
os.environ["MUDPILOT_NO_RECORD"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
db = os.path.join(_tmp, "world.db")
shutil.copy2(os.path.join(config.BUNDLED_DIR, "Paradigm.db"), db)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.board = "Paradigm"
st.drop_default_junk = False   # (these use stones as the sample loot; the usual-junk list is tests/test_default_junk.py)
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
s.on_alert = lambda m: logs.append("ALERT " + m)
b, cl, gs = s.bot, s.chestloot, s.state
gs.charm = 50
ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)

check("off by default", not config.Settings().dig_open_chests and config.Settings().dig_then_loop == "")
looped = []
tide = NS(title="Tidepool full", is_loop=True, resolved=False, steps=[])
s.paths = [NS(title="treasure digging", is_loop=True, resolved=False, steps=[]), tide]
b.start_path = lambda mp, loop=None, checked=False: looped.append((mp.title, loop))

# off: out of spades just stops, as before
gs.carrying = "golden headdress (Head), 2 great blackwood chest, bloodwood chest, rope and grapple"
b._dig_check = {"seq": gs.inv_seq - 1, "t": time.time()}
check("off → out of spades stops", b._dig_out_of_spades() and not getattr(b, "_dig_finish", None))

st.dig_open_chests = True; st.dig_then_loop = "tidepool full"
b._dig_check = {"seq": gs.inv_seq - 1, "t": time.time()}
check("on → out of spades starts the chest round", b._dig_out_of_spades() and b._dig_finish)
check(f"chests found ({b._dig_finish['todo']})", b._dig_finish["todo"] == {"great blackwood chest": 2, "bloodwood chest": 1})
check("rope and grapple isn't a chest", "rope and grapple" not in b._dig_finish["todo"])

now = time.time()
sent.clear()
b._dig_finish_tick(now)
check(f"opens the first chest ({sent})", sent == ["open great blackwood chest"])
check("before-read taken (drop cheap forced on)", cl._open is not None and cl.force)
b._dig_finish_tick(now + 5)
check("waits while the loot is read", sent == ["open great blackwood chest"])
cl._open["t"] -= 5; cl.tick()
check("'i' after the open", sent[-1] == "i")
gs.carrying = "golden headdress (Head), great blackwood chest, bloodwood chest, rope and grapple, 3 agate stone, aquamarine stone"
gs.inv_seq += 1; sent.clear(); cl.tick()
check(f"drops the cheap agate, keeps the aquamarine ({sent})", sent == ["drop 3 agate stone"])

gs.view = NS(monsters=[("jaguar", None)], items=[])
b._dig_finish_tick(now + 10)
check("waits while a monster's in the room", not sent[1:])
gs.view = None
b._dig_finish_tick(now + 11)
check(f"second blackwood chest ({sent})", sent[-1] == "open great blackwood chest")
cl._open = None
gs.carrying = "golden headdress (Head), bloodwood chest, aquamarine stone"
gs.inv_seq += 1
b._dig_finish_tick(now + 14)
check(f"then the bloodwood chest ({sent})", sent[-1] == "open bloodwood chest")
cl._open = None
gs.carrying = "golden headdress (Head), aquamarine stone, 2 aquamarine stone"
gs.inv_seq += 1
b._dig_finish_tick(now + 17)
check(f"all opened → loops Tidepool full ({looped})", looped == [("Tidepool full", True)])
check("round over, drop cheap back to the setting", b._dig_finish is None and not cl.force)
check("logged", any("off to loop Tidepool full" in l for l in logs))

# chest still there after an open (didn't take): opened once per copy, never forever
looped.clear()
gs.carrying = "bloodwood chest"
b._dig_check = {"seq": gs.inv_seq - 1, "t": time.time()}
b._dig_out_of_spades(); sent.clear()
for i in range(5):
    cl._open = None
    if b._dig_finish: b._dig_finish_tick(now + 30 + 3 * i)
check(f"a chest that won't open is tried once ({sent})", sent.count("open bloodwood chest") == 1 and looped)

# no loop by that name: stops and says so
st.dig_then_loop = "nowhere loop"; looped.clear(); gs.carrying = "golden headdress (Head)"
b._dig_check = {"seq": gs.inv_seq - 1, "t": time.time()}
b._dig_out_of_spades(); b._dig_finish_tick(now + 60)
check("unknown loop → stops and says so", not looped and any("no loop named" in l for l in logs))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
