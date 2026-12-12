"""12-12 report: at 1/1810 Gigantic Cavern going west, 'use large iron key west' → "Your command had no effect." The
key door is 1/1794 E (Key 476); its far side, 1/1810 W, is a plain '[11 picklocks/strength]' door MME pairs with it
(world.key_twin). Dan: most key doors take the key from one side only — the far side you can bash / pick is bashed /
picked, the twin key only where nobody can (Fiery Lair 16/2118 E for a weak walker). And a key that got 'no effect'
at a door is remembered (per board) and never tried there again."""
import os, sys, tempfile, shutil
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_key_far_side"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import Step
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.char_level = 50
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
logs, sent = [], []
s.log = lambda m, *a, **k: logs.append(m)
s.send = lambda c, from_bot=False: sent.append(c)
b, g, w = s.bot, s.state, s.world
try:
    os.remove(b._key_dud_file())
except OSError:
    pass
b._key_dud_set = None
g.carrying = "longsword (Weapon Hand)"
g.keys = "large iron key"
g.inv_seq += 1

far = w.room((1, 1810)).exits["W"]
check(f"1/1810 W is the far side of the large iron key door ({far.etype})",
      far.kind == "door" and w.key_twin(far) is not None and w.exit_need(w.key_twin(far))[0] == 476)

# strong enough to bash it: no key try, straight to bash / pick
g.strength, g.picklocks = 60, 0
s.route_char()
check(f"strength 60: no twin-key try at 1/1810 W ({b._door_key((1, 1810), 'W')!r})",
      b._door_key((1, 1810), "W") is None)
check("…the key side (1/1794 E) still uses the key", b._door_key((1, 1794), "E") == "large iron key")

# can't bash or pick it: the twin key is still tried
g.strength, g.picklocks = 5, 1
s.route_char()
check(f"strength 5, picklocks 1: the twin key is tried ({b._door_key((1, 1810), 'W')!r})",
      b._door_key((1, 1810), "W") == "large iron key")

# Fiery Lair inside door (the case the twin try was added for), weak walker: still the key
fl = w.room((16, 2118)).exits.get("E")
tw = w.key_twin(fl) if fl is not None else None
if tw is not None:
    g.keys = w.item_name(w.exit_need(tw)[0])
    g.inv_seq += 1
    check(f"Fiery Lair 16/2118 E, can't bash it: twin key kept ({b._door_key((16, 2118), 'E')!r})",
          b._door_key((16, 2118), "E") == g.keys)
    g.keys = "large iron key"
    g.inv_seq += 1

# the key tried at the door, 'Your command had no effect.': remembered, next try is a bash / pick
g.candidates = [(1, 1810)]
b._lock_room, b._lock_tries, b._unlocked = (1, 1810), {}, None
b._locked_dir, b._door_wait_until, b._timed_dir = "W", 0, None
b.walking, b.path = True, type("P", (), {"steps": [Step("W", 0, "W", [], (1, 1810), (1, 1794))], "title": "old path",
                                         "is_loop": False, "filename": "", "needed_item": "", "resolved": True})()
b.idx = 0
sent.clear()
try:
    b.walk([], True)
except Exception as e:
    print("walk:", e)
check(f"weak walker: the door try sends the key ({sent})", any(c.startswith("use large iron key") for c in sent))
check("…and notes the key try", getattr(b, "_key_try", None) is not None)
b.note_line("Your command had no effect.")
check("'no effect' → remembered for 1/1810 W", b._key_dud((1, 1810), "W", 476))
check("…no key for that door any more", b._door_key((1, 1810), "W") is None)
check(f"…logged ({logs[-1:]})", any("doesn't work on the door" in l for l in logs))
check("…the door gets tried again", b._locked_dir == "W")
sent.clear()
b._door_wait_until = 0
try:
    b.walk([], True)
except Exception as e:
    print("walk:", e)
check(f"…next try is not the key ({sent})", sent and not any(c.startswith("use ") for c in sent))
check("…the key side still uses it", b._door_key((1, 1794), "E") == "large iron key")
b.walking, b.path = False, None

# kept on disk for the next session
b._key_dud_set = None
check("persisted to the board's key_no_effect.json", b._key_dud((1, 1810), "W", 476))
try:
    os.remove(b._key_dud_file())
except OSError:
    pass
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
