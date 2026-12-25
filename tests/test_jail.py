"""Jail (12-25 report): town guards drag an evil character off to a locked cell. The walk waits there instead of
'Stopped: the door south is locked' for good, and once let out it carries on as if Rego was pressed."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
from mudpilot.gamestate import RoomView
st = config.Settings(); st.save = lambda: None; st.my_name = "Baba"
s = Session(st); s._no_log_file = True
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = Tel(); s._entered = True
s.tk_after = None
feed = lambda *ls: [s._line([(l, Style())]) for l in ls]
g, w, b = s.state, s.world, s.bot
ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)

cell = next(k for k, r in w.rooms.items() if r.name == "Jail Cell")
out_room = next(k for k, r in w.rooms.items() if r.name.startswith("Slum Street") and r.exits)
start = next(k for k, r in w.rooms.items() if r.name == "Temple Street" and r.exits)
target = next(iter(w.room(start).exits.values())).to

def walk_from(room):
    g.candidates = [room]
    g.view = RoomView(w.room(room).name, set(w.room(room).exits), t=time.time())
    b.goto(target)
    return b.walking

check(f"Go to sets off ({start} → {target})", walk_from(start))
feed("Battered and beaten, you are knocked unconscious and dragged off to jail!")
j = getattr(b, "_jail", None)
check(f"arrest: walk stops, waits for the jail time ({b.status})", not b.walking and j and not j["out"])
check("arrest: Rego still knows where we were going", b.resume and tuple(b.resume.get("target") or ()) == tuple(target))
time.sleep(0.01)
g.candidates = [cell]
g.view = RoomView("Jail Cell", set(w.room(cell).exits), t=time.time())
b.jail_tick()
check(f"in the cell: still waiting, not walking ({b.status})", not b.walking and b._jail and "jail" in b.status.lower())
time.sleep(0.01)
g.candidates = [out_room]
g.view = RoomView(w.room(out_room).name, set(w.room(out_room).exits), t=time.time())
b.jail_tick()
check(f"let out: carries on by itself ({b.status})", b.walking and getattr(b, "_jail", None) is None)

# the cell's locked door (arrest line missed): the door stop becomes the jail wait
b.stop("Stopped by test")
b._user_stop_at = 0
check(f"in_jail_cell knows the cell {cell}", b.in_jail_cell(cell) and not b.in_jail_cell(start))
b._jail = None
walk_from(start)
g.candidates = [cell]
b._arm_jail("a jail cell, the door south locked")
check(f"locked cell door: waits for the jail time instead of stopping for good ({b.status})",
      not b.walking and b._jail and b.resume)
b._user_stop_at = time.time() + 1
b.jail_tick()
check("your Stop ends the jail wait", getattr(b, "_jail", None) is None)

print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
