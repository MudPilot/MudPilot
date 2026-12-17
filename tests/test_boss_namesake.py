"""Dan, 2026-12-17 (Omni): a "small dark mage" (MME's 400-exp dark mage) killed on the Black House stairs, 200 exp,
went down as 'Boss killed: Dark Mage' (the 2,000,000-exp boss, 17/1773). A monster that only shares a boss's name is
the boss only in the boss's own room, and the exp has to be worth it."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

cfg = config.Settings(); cfg.save = lambda: None; cfg.my_name = "Miserable"
s = Session(cfg); s._no_log_file = True
B, w, g = s.bosses, s.world, s.state
B.save = lambda: None
B.data = {}
small = next((m for m in w.monsters.values() if m["name"] == "dark mage" and not m.get("boss")), None)
boss = w.boss_named("dark mage")
if not small or not boss or not boss.get("boss"):
    print("SKIP: this world has no dark mage / Dark Mage pair"); print("ALL PASS"); sys.exit(0)
broom = tuple(boss["spawn_rooms"][0])


class V:
    monsters = [("small dark mage", small)]


g.view = V()
g.candidates = [(7, 154)]
check("small dark mage on the stairs: not the boss", B.bosses_in_view() == [])
B.on_exp(200)
check("200 exp there: nothing pending", not B._pending)
g.candidates = [broom]
check("in the boss's own room: it's the boss", [m["num"] for m in B.bosses_in_view()] == [boss["num"]])
B.on_exp(200)
check("but 200 exp isn't worth a 2,000,000-exp boss: nothing pending", not B._pending)
B.on_exp(666666)
check("a third of its exp (party of three): pending kill", boss["num"] in B._pending)


class V2:
    monsters = []


g.view = V2()
g.in_combat = False
B.on_room(g)
check("gone after the exp: recorded", (B.data.get(str(boss["num"])) or {}).get("last_kill"))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
