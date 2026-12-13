"""12-13 (a player's report): stitched zombies split when killed — zombie → torso + waist, waist → two legs, torso →
arms + head. Killing the big ones first filled the room with pieces all swinging at once. Monsters that split go after
the ones that don't; learned from the split lines, kept per board for every character."""
import os, sys, tempfile, types
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_DATA_DIR"] = os.path.join(tempfile.mkdtemp(), "data")
from mudpilot.config import Settings
from mudpilot.extras import Extras
from mudpilot import splitters
fails = 0


def check(name, cond):
    global fails
    print(("PASS " if cond else "FAIL ") + name)
    fails += 0 if cond else 1


def pick(cfg, mobs):
    x = Extras.__new__(Extras)
    x.b = types.SimpleNamespace(cfg=cfg, st=types.SimpleNamespace(party={}))
    x._leader_target = None
    return [m[0] for m in x.leader_target(mobs)]


cfg = Settings(); cfg.board = "Paradigm"
room = [("torso", {"name": "large severed torso", "exp": 1333}), ("leg", {"name": "severed leg", "exp": 300}),
        ("leg2", {"name": "severed leg", "exp": 300}), ("waist", {"name": "severed waist", "exp": 1333})]
got = pick(cfg, room)
check(f"legs before the torso and waist that split ({got})", got[:2] == ["leg", "leg2"])
cfg.monster_order = {"large severed torso": "first"}
check("your own 'first' still wins", pick(cfg, room)[0] == "torso")
cfg.monster_order = {}
# learning a new one from its split line
r2 = [("blob", {"name": "big ooze blob", "exp": 5000}), ("rat", {"name": "rat", "exp": 10})]
check("not known yet: biggest first", pick(cfg, r2)[0] == "blob")
check("a death line isn't a split", not splitters.note(cfg, "The head, split in two, falls to pieces on the ground.",
                                                       ["big ooze blob"]))
fam = splitters.note(cfg, "The blob splits into three smaller blobs!", ["big ooze blob", "rat"])
check(f"split line learned by family ({fam})", fam == "ooze blob")
check("now fought after the rat", pick(cfg, r2) == ["rat", "blob"])
other = Settings(); other.board = "Paradigm"
check("another character on the board knows too", splitters.is_splitter(other, "small ooze blob"))
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
