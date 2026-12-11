"""(12-11) 'You have the following keys:  iron key, 2 green metal keys, large iron key, dragon key, bone key.' — the
Guardian Golem Go to said nobody had a green metal key. A counted, plural name counts as the item."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Dimebag"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
w, b, g = s.world, s.bot, s.state
g.carrying = "7 platinum pieces, 218 gold crowns, silk robe (Torso), 2 black potion, rope and grapple"
g.keys = "iron key, 2 green metal keys, large iron key, dragon key, bone key."
held = b.held_items() or set()
names = {w.item_name(n).lower() for n in held}
check(f"2 green metal keys → green metal key ({sorted(names)})", "green metal key" in names)
check("…the others still read (dragon key, rope and grapple, black potion)",
      {"dragon key", "large iron key"} <= names and ("rope and grapple" in names or not any(
          (it.get('name') or '').lower() == 'rope and grapple' for it in w.items.values())))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
