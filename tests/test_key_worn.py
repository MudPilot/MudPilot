"""Hunt 12-20 pathing_sim (omniv1 12-19 12:04, stock board): the Black Fortress vault door 7/1257 E is '(Key: 494 [or 1000
picklocks])' — the glowing red amulet. 'use glowing red amulet east' → "You must be wearing that item to use it!", then
'open east' → "The door is locked." → "Stopped: the door east is locked". Dan typed 'eq amulet' and the use opened it.
Now: that answer to the key try puts the item on and tries the key again (once per door)."""
import os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_key_worn"))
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
g.carrying = "glowing red amulet, longsword (Weapon Hand)"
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
b.note_line("You must be wearing that item to use it!")
check(f"'must be wearing' → puts it on ({sent})", "eq glowing red amulet" in sent)
check(f"…logged ({logs[-1:]})", any("has to be worn" in l for l in logs))
check("…the door is tried again", b._locked_dir == "E")
tick()
check(f"…and the next try is the key again, not 'open' ({sent})",
      any(c.startswith("use glowing red amulet") for c in sent))
# a second 'must be wearing' at the same door: no endless eq / use loop — on to the next way
b.note_line("You must be wearing that item to use it!")
check(f"…only once per door ({sent})", sent.count("eq glowing red amulet") == 0)
check("not remembered as a dud key", not b._key_dud(ROOM, "E", 494))
b.walking, b.path = False, None
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
