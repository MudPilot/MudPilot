"""Dan, 12-13: three MudPilots scripting the nanati together — set the attack order on one, push it to the others.
Game Data → Monsters 'Send to party' sends '/<member> @order a=first; b=last; c=normal'; '@order' sets it there."""
import os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.mkdtemp(), "data"))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, gamerules as GR
from mudpilot.session import Session
from mudpilot.gamedata import send_order
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
def mk(name):
    st = config.Settings(); st.save = lambda: None; st.my_name = name; st.board = "Stock"
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
    sent = []
    s.send = lambda c, *a, **k: sent.append(c)
    return s, sent
A, asent = mk("Miserable")
A.state.party = {"Miserable": {}, "Dimebag": {}, "Tommy": {}}
A.settings.monster_order = {"nanati sorceress": "first", "nanati shadow": "last"}
from mudpilot.gamedata import area_monsters
A.state.candidates = [(15, 227)]
area, names = area_monsters(A)
check(f"the area here: {area} — {names}", area == "White Corridor" and "nanati sorceress" in names
      and all("nanati" in n or "lady" in n for n in names))
A.settings.monster_order["cave bear"] = "first"            # set long ago, somewhere else
n, what = send_order(A)
check("…another area's order isn't sent", not any("cave bear" in x for x in asent))
check(f"sent to both members ({n}: {what})", n == 2)
check(f"one message each ({asent})", len(asent) == 2 and all(x.startswith(("/Dimebag @order", "/Tommy @order")) for x in asent))
msg = asent[0].split(" @order ", 1)[1]
check("first / last / normal all in it", "nanati sorceress=first" in msg and "nanati shadow=last" in msg and "nanati=normal" in msg)
B, bsent = mk("Tommy")
B.state.party = {"Miserable": {}, "Dimebag": {}, "Tommy": {}}
B.settings.monster_order = {"nanati": "first"}
check("a party member may send @order", B.remote.allowed("Miserable", "settings", "@order"))
check("a stranger may not", not B.remote.allowed("Stranger", "settings", "@order"))
r = B.remote.c_order("Miserable", msg)
o = GR.eff(B.settings, "monster_order")
check(f"applied there ({r}: {o})", o.get("nanati sorceress") == "first" and o.get("nanati shadow") == "last"
      and not o.get("nanati"))
check("'@order' alone lists it", "nanati sorceress first" in B.remote.c_order("Miserable", ""))
check("an unknown monster is said", "not known" in B.remote.c_order("Miserable", "glorp=first"))
A.state.party = {"Miserable": {}}
check("not in a party: says so", send_order(A)[0] is None)
# a loop's monsters: the 2-max nanati loop's rooms
from mudpilot.gamedata import loop_monsters
from mudpilot.megamud_files import read_mp, resolve_path
LOOP = '[Nanati 2-max loop (black diamonds)][MudPilot]\n[WCCR:Black House:White Corridor, Crystal]\n9C000410:9C000410:22:-1:0:::\n9C000410:0000:E\n9C000055:0000:N\n9C000014:0000:E\n9C000055:0000:E\n9C000051:0000:E\n9C000041:0000:N\n9C000044:0000:W\n9C000055:0000:N\n9C000055:0000:N\n9C000055:0000:N\n9C000054:0000:W\n9C000054:0000:S\n9C000055:0000:S\n9C000015:0000:S\n9C000015:0000:S\n9C000055:0000:S\n9C000055:0000:E\n9C000044:0000:S\n9C000051:0000:W\n9C000051:0000:W\n9C000015:0000:N\n9C000055:0000:W\n'
fn = os.path.join(tempfile.mkdtemp(), "WCCRLOO3.mp")
open(fn, "w", encoding="latin-1", newline="").write(LOOP)
mp = read_mp(fn)
check("loop matched to the map", resolve_path(A.world, mp))
ln = loop_monsters(A, mp)
check(f"the loop's monsters ({ln})", "nanati sorceress" in ln and "cave bear" not in ln and all("nanati" in n or "lady" in n for n in ln))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
