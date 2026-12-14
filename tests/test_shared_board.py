"""12-13 (Dan): paths and rooms shared per board. Removing a wrong Goto room on one character left it on the other two
(each data-* folder had its own paths, Rooms.md and goto_places.json). Now they live in <data root>\\shared\\boards\\<board>,
and each character's own copy is merged in the first time."""
import json, os, shutil, sys, tempfile, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
root = tempfile.mkdtemp()
os.environ["MUDPILOT_DATA_DIR"] = os.path.join(root, "data-omniv1")
from mudpilot import config
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


def put(rel, text, t):
    p = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    os.utime(p, (t, t))
    return p


now = time.time()
put("data-Mystic/boards/Stock/paths/Area/loop.mp", "old", now - 300)
put("data-omniv1/boards/Stock/paths/Area/loop.mp", "new", now - 100)
put("data-omniv2/boards/Stock/paths/only2.mp", "two", now - 200)
put("data-omniv1/boards/Stock/paths/.mudpilot-match.json", "{}", now - 100)
put("data-Mystic/boards/Stock/Rooms.md", "rooms old", now - 300)
put("data-omniv2/boards/Stock/Rooms.md", "rooms new", now - 50)
put("data-Mystic/boards/Stock/goto_places.json", json.dumps(
    {"added": [["My places", "Necromancer", 9, 1129], ["My places", "Camp", 1, 5]], "removed": [], "renamed": {}}), now - 300)
put("data-omniv1/boards/Stock/goto_places.json", json.dumps(
    {"added": [["My places", "Camp", 1, 5]], "removed": ["9/1129"], "renamed": {"1/5": "Base camp"}}), now - 10)
put("data-Buddy/boards/Paradigm/paths/x.mp", "other board", now)

config.share_board("Stock")
sh = config.shared_board_dir("Stock")
rd = lambda *p: open(os.path.join(sh, *p), encoding="utf-8").read()
check("paths from every character, newest wins", rd("paths", "Area", "loop.mp") == "new" and rd("paths", "only2.mp") == "two")
check("the match cache isn't shared — kept beside that character's world.db",
      not os.path.exists(os.path.join(sh, "paths", ".mudpilot-match.json"))
      and os.path.exists(os.path.join(root, "data-omniv1", "boards", "Stock", ".mudpilot-match.json")))
check("newest Rooms.md", rd("Rooms.md") == "rooms new")
gp = json.loads(rd("goto_places.json"))
check(f"the later removal wins over an older add ({gp})", "9/1129" in gp["removed"]
      and not any(a[3] == 1129 for a in gp["added"]) and gp["renamed"].get("1/5") == "Base camp")
check("another board isn't touched", not os.path.exists(os.path.join(config.shared_board_dir("Paradigm"), "paths")))
check("old copies stay", os.path.exists(os.path.join(root, "data-Mystic", "boards", "Stock", "paths", "Area", "loop.mp")))
check("paths_dir is the shared one", os.path.normcase(config.paths_dir("Stock")) == os.path.normcase(os.path.join(sh, "paths")))
# a removal made on one character after sharing is seen by the others (same file)
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.board = "Stock"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
s.place_remove((1, 5))
check("Goto list edits go to the shared file", "1/5" in json.loads(rd("goto_places.json"))["removed"])
# a character added later gets merged in once, without undoing what's shared
put("data-New/boards/Stock/paths/new.mp", "n", now)
config._shared_done.clear()
config.share_board("Stock")
check("a new character's paths join later", rd("paths", "new.mp") == "n" and "1/5" in json.loads(rd("goto_places.json"))["removed"])
# (12-13 live) another character is still merging (its lock is fresh): wait for it, don't read a half-copied folder
import threading
put("data-Late/boards/Stock/paths/late.mp", "late", now)
lock = os.path.join(sh, ".merge.lock")
open(lock, "w").close()
def finish():
    time.sleep(3)
    os.remove(lock)
threading.Thread(target=finish, daemon=True).start()
config._shared_done.clear()
t0 = time.time()
config.share_board("Stock")
check(f"waits for the other character's merge to finish ({time.time() - t0:.1f} s), then merges its own",
      time.time() - t0 >= 2.5 and rd("paths", "late.mp") == "late")
shutil.rmtree(root, ignore_errors=True)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
