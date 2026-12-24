"""Dan, 12-24: "miserable's wearing all the +rcol gear so he's tanking in whites, most often if they aren't in whites
i want dimebag to tank (attack last)". Attack last can count everywhere, only in some areas, or everywhere but them."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, tankarea
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Dimebag"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
w, g, b = s.world, s.state, s.bot
white = next(k for k, r in w.rooms.items() if r.name and r.name.startswith("White Forest"))
other = next(k for k, r in w.rooms.items() if r.name and "white" not in r.name.lower() and r.name.startswith("Town"))
check(f"rooms to use ({w.room(white).name} / {w.room(other).name})", white and other)

check("defaults: everywhere, no areas", st.attack_last_where == "everywhere" and st.attack_last_areas == "")
st.attack_last = False
check("box off: off everywhere", not tankarea.attack_last_here(s, white))
st.attack_last = True
check("box on, everywhere: on in both", tankarea.attack_last_here(s, white) and tankarea.attack_last_here(s, other))
st.attack_last_areas = "White"
st.attack_last_where = "only"
check("Miserable: only in 'White' → on in White Forest", tankarea.attack_last_here(s, white))
check("…off in town", not tankarea.attack_last_here(s, other))
check(f"…and says so when it changes ({logs[-1:]})", logs and "Attack last off here" in logs[-1])
st.attack_last_where = "except"
check("Dimebag: except 'White' → off in White Forest", not tankarea.attack_last_here(s, white))
check("…on in town", tankarea.attack_last_here(s, other))
st.attack_last_areas = "nowhere at all; white forest"
st.attack_last_where = "only"
check("a list with ';' — 'white forest' matches", tankarea.attack_last_here(s, white))
st.attack_last_areas = ""
check("only, empty list: never", not tankarea.attack_last_here(s, white))

# a folder name matches too (the path's / Rooms.md folder for the room)
s.__dict__["_tank_area_index"] = (time.time(), {tuple(other): __import__("collections").Counter({"Cracked Plains": 3})})
s.__dict__.pop("_tank_area_cache", None)
st.attack_last_areas = "cracked plains"
check("folder name matches", tankarea.attack_last_here(s, other))

# the fight logic: re-attack after a member joins in only where it's on
st.attack_last_areas, st.attack_last_where = "White", "only"
st.auto_combat = True
g.set_room(other)
calls = []
b._attack_cmd = ("a orc", time.time()); b._last_cmd = ("a orc", time.time())
g.in_combat = True
check("Bot.attack_last_here off in town", not b.attack_last_here())
b._attack_after_party("Miserable")
check("…no re-attack queued there", not getattr(b, "_al_pending", None))
g.set_room(white)
check("Bot.attack_last_here on in White Forest", b.attack_last_here())
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
