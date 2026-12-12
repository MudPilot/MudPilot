"""Player report, 2026-12-12 (0.8.227.96): "can't route to d-elf city (sleazy or wererat emissary) from slums
(entrance orange house)". With a level-25 party member, Preview route... said 'No route: no way found' while Go
walks it by fetching the bloodstone orb and gate key on the way. The preview now takes the same keyed fallback."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.worlddb import WorldDB
from mudpilot.routepreview import preview_route
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.char_level = 50; st.my_name = "Ranger"
s = Session(st)
s.state.inv_at = float("inf")
s.world = WorldDB(os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s.state.world = s.world
s._no_log_file = True
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): pass
s.telnet = T(); s._entered = True; s.state.level = 50
s.state.picklocks, s.state.strength = 150, 80
s.on_no_route = lambda m: None
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b = s.bot
s.state.candidates = [(15, 874)]                 # Entrance Orange House Room, the slums
s.state.carrying = "deathcoil (Weapon Hand), darkwood shield (Off-Hand), mine pass"; s.state.keys = "orange key"
s.state.inv_seq += 1
s.state.party = {"Ranger": {}, "Cleric": {}}
s.comeback.leading = lambda: True
s.partysync.peers["Cleric"] = {"lvl": 25, "t": 0}
check(f"routes on the party's lowest level ({b.route_level()})", b.route_level() == 25)
for tgt in [(8, 486), (8, 689)]:                  # sleazy shopkeeper, wererat emissary
    check(f"plain plan_route has no way to {tgt} (the case the preview hit)", b.plan_route((15, 874), tgt, None) is None)
    r, keyed = preview_route(b, (15, 874), tgt)
    check(f"preview finds the way to {tgt} ({r and len(r)} rooms, keyed={keyed})", r is not None and keyed)
    if tgt == (8, 486):                           # (one Go is enough; a second waits on an st read here)
        ok_go = b.goto(tgt)
        todo = [s.world.item_name(t["num"]) for t in ((b.errands.active or {}).get("todo") or [])]
        check(f"...and Go agrees: fetches the openers ({todo})", ok_go and "gate key" in todo)
    b.stop("Stopped by you"); b.errands.cancel()
# a plain way is still shown as it was (not flagged keyed)
s.partysync.peers.clear()
r, keyed = preview_route(b, (15, 874), (8, 486))
check(f"level 50 alone: plain way, not keyed ({r and len(r)} rooms)", r is not None and not keyed)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
