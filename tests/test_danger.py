"""Bug hunt 2026-11-29 (danger): a shortcut's item dropper is weighed as a fight somewhere else. _risky_source used
danger.fight_estimate, which reads what you took in the lair you're standing in — so standing in a hard lair vetoed
every shortcut with THAT lair's damage ("skipping the shortcut — the king crab would do ~6000 damage")."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_level = 47; st.char_class = "Mage"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
g, b, w = s.state, s.bot, s.world
g.level, g.max_hp, g.hp, g.ac, g.dr = 47, 674, 674, 60, 8
g.known_spells = ["mmis", "magm", "simp", "dfir", "esto"]
mild = w.monster_names.get("king crab") or next(m for m in w.monsters.values() if 0 < int(m.get("hp") or 0) < 60)
strong = w.monster_names.get("lord of the hunt")
check(f"monsters found ({mild and mild['name']}, {strong and strong['name']})", mild and strong)
lair = next(k for k, r in w.rooms.items() if r.lair)
g.candidates = [lair]                                   # standing in a lair…
s.danger.observed = lambda room: 6000 if tuple(room) == tuple(lair) else None   # …that mauled us before
src = lambda m: {"kind": "monster", "what": f"drop: {m['name']} 50%", "dist": 20}
check(f"a mild dropper ({mild['name']}) isn't risky because the lair you stand in is",
      not b._risky_source(src(mild)))
check("the Lord of the Hunt still is", b._risky_source(src(strong)))
g.candidates = []
check("…and the mild one isn't anywhere else either", not b._risky_source(src(mild)))
check("a shop source is never risky", not b._risky_source({"kind": "shop", "what": "sold: x"}))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
