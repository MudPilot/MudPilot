"""Hunt 12-20 errands (omniv1 12-19 12:05): the glowing red amulet had to be worn for the vault door 7/1257 E; once it
was on, the use unlocked the door and the amulet crumbled — and the phoenix feather it replaced stayed in the pack, neck
empty, 40+ minutes. Now the 'must be wearing' put-on remembers what it replaced and puts it back once the door's
unlocked (not before, not for some other door a minute later)."""
import os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_key_worn_back"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import Step
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.char_level = 50; st.board = "Stock"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
logs, sent = [], []
s.log = lambda m, *a, **k: logs.append(m)
s.send = lambda c, from_bot=False: sent.append(c)
b, g, w = s.bot, s.state, s.world
try:
    os.remove(b._key_dud_file())
except OSError:
    pass
b._key_dud_set = None
g.carrying = "phoenix feather (Neck), glowing red amulet, longsword (Weapon Hand)"
g.keys = ""
g.inv_seq += 1
g.strength, g.picklocks = 60, 0
s.route_char()
ROOM = (7, 1257)
check("7/1257 E needs the glowing red amulet", (w.exit_need(w.room(ROOM).exits["E"]) or (None,))[0] == 494)
check(f"…which we carry: the door's key ({b._door_key(ROOM, 'E')!r})", b._door_key(ROOM, "E") == "glowing red amulet")

g.candidates = [ROOM]
b._lock_room, b._lock_tries, b._unlocked = ROOM, {}, None
b._locked_dir, b._door_wait_until, b._timed_dir = "E", 0, None
b.walking, b.path = True, type("P", (), {"steps": [Step("E", 0, "E", [], ROOM, (7, 1282))], "title": "Go to 7/1282",
                                         "is_loop": False, "filename": "", "needed_item": "", "resolved": True})()
b.idx = 0


def tick():
    sent.clear()
    b._door_wait_until = 0
    try:
        b.walk([], True)
    except Exception as e:
        print("walk:", e)


tick()
check(f"first try: the key ({sent})", any(c.startswith("use glowing red amulet") for c in sent))
sent.clear()
b.note_line("You must be wearing that item to use it!")
check(f"put on ({sent})", "eq glowing red amulet" in sent and "eq phoenix feather" not in sent)
tick()
sent.clear()
b.note_line("You successfully unlocked the door.")
check(f"unlocked: the feather goes back on ({sent})", "eq phoenix feather" in sent)
sent.clear()
b.note_line("You successfully unlocked the door.")
check(f"…once ({sent})", "eq phoenix feather" not in sent)
# nothing in the neck before: nothing to put back
b._key_worn = {}
g.carrying = "glowing red amulet, longsword (Weapon Hand)"
b._key_try = (ROOM, "E", 494, __import__("time").time())
sent.clear()
b.note_line("You must be wearing that item to use it!")
b.note_line("You successfully unlocked the door.")
check(f"empty slot before: no 'eq' back ({sent})", not any(c.startswith("eq ") and "amulet" not in c for c in sent))
b.walking, b.path = False, None
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
