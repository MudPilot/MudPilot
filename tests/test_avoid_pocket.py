"""Hunt 12-20 pathing_sim: a start room boxed in by an avoided area counts as being inside it. The Mausoleum
(17/246…, ~230 rooms, with the Death Minion's Tomb 17/347) on map 17 can only be left through the Graveyard (a
built-in prompt area since 12-13): every Go to out of there asked "the only way goes through Graveyard" (Miserable PVE
12-14 10:11, leaving the Tomb), and with no one to ask (Rego, Comeback, back to the loop) it refused — stuck in there
(sim walk stockA #7: 17/2115 → anywhere refused). Standing IN an avoided room already just walks out; a pocket only the
avoided area leads into is the same thing. Going INTO such a pocket from outside still asks (unchanged)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot import board_fixes
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_level = 55; st.avoid_mode = "ask"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
board_fixes.apply(s.world)
b, g, w = s.bot, s.state, s.world
g.level = 55
b.held_items = lambda: set()
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

TOMB, TOWN, GRAVE = (17, 246), (1, 1), (17, 248)   # Mausoleum, Entrance
av = b.avoid_set()
check("Graveyard 17/248 is a built-in avoided room, the Mausoleum 17/246 isn't", GRAVE in av and TOMB not in av)
check("the Mausoleum has no way out but through the Graveyard",
      w.route(TOMB, TOWN, level=55, avoid=av) is None and w.route(TOMB, TOWN, level=55) is not None)
asked = []
def ask_no(short, scenic, area):
    asked.append(area); return False
r = b.plan_route(TOMB, TOWN, ask_no)
check(f"out of the Mausoleum: walks out through the Graveyard, no prompt ({asked})", r is not None and not asked)
r = b.plan_route(TOMB, TOWN, ask=None)
check("…and unattended (Rego / Comeback / loop): still a route", r is not None)
b._avoid_blocked = None
check("back_route (back on track) from the Mausoleum finds a way", b.back_route(TOMB, TOWN) is not None)
# the area round the pocket only: Black Wasteland / NPP stay avoided
av2 = b.avoid_for(TOWN, here=TOMB)
check("only the Graveyard is let go (other avoided areas stay)",
      GRAVE not in av2 and any(w.room(k) and "black wasteland" in w.room(k).name.lower() for k in av2))
# into the pocket from outside: unchanged (the Graveyard is the danger Dan avoids) — still asks
asked.clear(); b._trip_allow, b._trip_deny = {}, {}
r = b.plan_route(TOWN, TOMB, ask_no)
check(f"into the Mausoleum from town still asks ({asked})", bool(asked))
# a big open area next to an avoided one is no pocket: town still routes round / asks as before
check("town is no pocket", b._avoid_pocket(TOWN, av) == frozenset())
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
