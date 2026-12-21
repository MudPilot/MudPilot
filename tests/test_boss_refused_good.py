"""Hunt 12-20 (fight2): a good boss the game won't let you attack isn't a boss to stop before or route round.
Dimebag (stock board, priest, 'Also attack good monsters' ticked), 12-20: 10:38:43 "The game won't let you attack
templar (your evil warnings are on) — leaving every good monster alone this session", then 10:59:04 "Going round Mayor
Godfrey, boatman's room (107 more rooms, 239 steps)", and round the Mayor again at 13:49 / 16:04 after the next
refusal. The bot can't fight them any more and they don't go for a non-evil character: no wall, no stop, no prep.
An evil character (the Mayor's guards go for you) and the session before any refusal: as before."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Dimebag"; st.auto_combat = True
st.attack_good = True; st.stop_before_boss = True; st.boss_route_round = True; st.boss_no_stop = []
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): pass
s.telnet = T(); s._entered = True
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
g, b = s.state, s.bot
g.max_hp, g.hp = 227, 227
MAYOR, PIER = (1, 101), (1, 1813)
names = lambda L: sorted({x["name"] for x in L})
check(f"before any refusal: the Mayor is a boss to go round ({names(b._boss_avoids(MAYOR))})",
      "Mayor Godfrey" in names(b._boss_avoids(MAYOR)))
check(f"…and the boatman ({names(b._boss_avoids(PIER))})", "boatman" in names(b._boss_avoids(PIER)))
# the game refuses a good monster: every good monster is left alone this session
b._good_refused = True
check(f"after the refusal: no wall at the Mayor ({names(b._boss_avoids(MAYOR))})", not b._boss_avoids(MAYOR))
check(f"…nor the boatman ({names(b._boss_avoids(PIER))})", not b._boss_avoids(PIER))
check(f"…and no stop-for boss there ({names(b._boss_stops(MAYOR))})", not b._boss_stops(MAYOR))
class Step:
    dest, room, move, dir = MAYOR, (1, 100), "n", "n"
b.path = None
check("…_boss_ahead walks on", b._boss_ahead(Step()) is False)
# an evil character: the Mayor's lot go for you — still a boss to keep clear of
g.alignment = "Villain"
check(f"evil character: the Mayor is still walled ({names(b._boss_avoids(MAYOR))})",
      "Mayor Godfrey" in names(b._boss_avoids(MAYOR)))
g.alignment = ""
# only the refused kind: an evil boss is untouched by the refusal
r = s.world.bosses_by_room()
evil = next(((k, x) for k, L in r.items() for x in L
             if int(x.get("align") or 0) not in b.GOOD_ALIGNS | b.NEUTRAL_ALIGNS and x.get("exp", 0) > 0), None)
check(f"an evil boss after the refusal: still a boss ({evil[1]['name'] if evil else None})",
      evil and b._boss_avoids(evil[0]))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
