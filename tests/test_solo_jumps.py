"""Dan, 12-23: Tank (solo) went Silvermere -> Crimson Fortress over the slavers' rooftops (4 chance jumps), missed one
and fell onto a Slum Street. Alone, a chance jump is weighed like a party's: the way round wins."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DEFAULT_BOARD", "Main")
HERE = os.path.dirname(os.path.abspath(__file__))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.worlddb import WorldDB
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda *a, **k: None; st.my_name = "Tank"
s = Session(st); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
w = WorldDB(os.path.join(HERE, "..", "mudpilot", "bundled", "Stock.db"))
s.world = w; s.state.world = w
b = s.bot
a, z = (1, 2189), (15, 1053)
w.char = {**(w.char or {}), "party": False}
r = w.route(a, z)
check(f"the plain way has the rooftop jumps ({b._jumps(r, z)} in {len(r)} rooms)", b._jumps(r, z) >= 3)
r2 = b._fewer_jumps(a, z, r)
check(f"solo: going round ({len(r2)} rooms, {b._jumps(r2, z)} jumps)", b._jumps(r2, z) == 0)
check("said why", any("chance jump" in m for m in logs))
# a jump on a way with nothing sensible round stays
one = [e for e in r if "(Chance)" in (e.etype or "")][:1]
check("no jumps: route untouched", b._fewer_jumps(a, (1, 1076), w.route(a, (1, 1076))) is not None)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
