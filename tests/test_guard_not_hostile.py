"""Dan, 12-23: "guards are non hostile unless evil" — the elite guardsman was learned as 'attacks on sight' when it
cleaved an evil member of another party (12-22), and Town Square 1/224 then showed as a dangerous lair for Tommy."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


st = config.Settings(); st.save = lambda: None; st.board = "Stock"; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
b.send = lambda x: None
good = next(m for m in w.monsters.values() if m.get("align") is not None and int(m["align"]) in b.GOOD_ALIGNS
            and m.get("name"))
bad = next(m for m in w.monsters.values() if m.get("align") is not None
           and int(m["align"]) not in b.GOOD_ALIGNS | b.NEUTRAL_ALIGNS and m.get("name") and m["name"] != good["name"])
b._aggr_file = lambda: os.devnull
gl = good["name"].lower()
# a stale entry from before the fix (a bare time: can't tell who it went for)
b._aggr_set = {gl: int(time.time())}
b._party_evil = lambda: False
check(f"an old entry for a good monster ({good['name']}) isn't 'attacks on sight' with no evil member",
      not b.is_aggressive(good))
b._party_evil = lambda: True
check("…but is with an evil member", b.is_aggressive(good))
b._party_evil = lambda: False

# learning
known = {"baba": "Villain", "tank": "Lawful"}
b._evil_name = lambda n: (None if n.lower() not in known else "villain" in known[n.lower()].lower())
b._aggr_set = {}
b._learn_aggressive(good["name"], good, victim="Baba")
check("a good monster on an evil member isn't learned", gl not in b._aggr_set)
b._learn_aggressive(good["name"], good, victim="Stranger")
check("…nor on one whose alignment we don't know", gl not in b._aggr_set)
b._learn_aggressive(good["name"], good, victim="Tank")
check("…on a member known not evil: learned", gl in b._aggr_set and b.is_aggressive(good))
b._aggr_set = {}
g.alignment = "Neutral"
b._learn_aggressive(good["name"], good)
check("…on us (not evil): learned, and counts", b.is_aggressive(good))
b._aggr_set = {}
g.alignment = "Villain"
b._learn_aggressive(good["name"], good)
check("…on us when we're evil: not learned", gl not in b._aggr_set)
b._learn_aggressive(bad["name"], bad, victim="Baba")
check(f"an evil monster is still learned ({bad['name']})", bad["name"].lower() in b._aggr_set)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
