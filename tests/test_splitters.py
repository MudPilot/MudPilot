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
# 12-20 (Dan, a gibbering horror fight): large → 2 gibbering horrors → 2 small each. Smallest of a splitting family
# first; the crawl-out line teaches a new one; the leader's target doesn't beat that
cfg.monster_order = {"small gibbering horror": "normal"}     # (without the shipped 'first' rule: the ranking alone)
gh = [("large", {"name": "large gibbering horror", "exp": 9000}), ("mid", {"name": "gibbering horror", "exp": 4000}),
      ("small", {"name": "small gibbering horror", "exp": 1500}), ("orc", {"name": "orc", "exp": 100})]
got = pick(cfg, gh)
check(f"orc, then small, gibbering, large ({got})", got == ["orc", "small", "mid", "large"])
cfg.monster_order = {}
fam = splitters.note(cfg, "A baby spider crawls out of the giant brood mother's corpse!", [])
check(f"crawl-out line learned for the parent ({fam})", fam == "brood mother" or splitters.is_splitter(cfg, "giant brood mother"))
x = Extras.__new__(Extras)
x.b = types.SimpleNamespace(cfg=cfg, st=types.SimpleNamespace(party={}))
import time as _t
x._leader_target = ("mid", _t.time())
two = [("mid", {"name": "gibbering horror", "exp": 4000}), ("small", {"name": "small gibbering horror", "exp": 1500})]
got = [m[0] for m in x.leader_target(two)]
check(f"the leader's gibbering horror doesn't beat the small one ({got})", got[0] == "small")
x._leader_target = ("leg2", _t.time())
got = [m[0] for m in x.leader_target(room)]
check(f"…but picks between equals ({got})", got[0] == "leg2")
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
