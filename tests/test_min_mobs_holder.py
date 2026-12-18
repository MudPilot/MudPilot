"""Dan, 2026-12-18: PVE Miserable (Min monsters 3) walked past single wraith spiders / gnaj golems in a party. In a
party, one that can hold or knock a member down is fought whatever Min monsters says (Eco's 'still fight monsters that
can hold…' box). Solo, or a monster that can't, still follows Min monsters."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b, g, w = s.bot, s.state, s.world
st.min_mobs = 3
golem, zombie = w.identify_monster("gnaj golem"), w.identify_monster("large gnaj zombie")
check(f"gnaj golem can knock down ({b.mob_holds(golem)!r}); the zombie can't ({b.mob_holds(zombie)!r})",
      b.mob_holds(golem) and not b.mob_holds(zombie))
g.party = {"Miserable": {}, "Buddy": {}}
check("party, one golem: fought despite Min monsters 3", b._min_mobs_holder([("gnaj golem", golem)]))
check("party, one zombie: Min monsters still applies", not b._min_mobs_holder([("large gnaj zombie", zombie)]))
st.eco_fight_holders = False
check("box off: Min monsters applies", not b._min_mobs_holder([("gnaj golem", golem)]))
st.eco_fight_holders = True
g.party = {}
check("solo: Min monsters applies", not b._min_mobs_holder([("gnaj golem", golem)]))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
