"""Dan, 12-31, Omni: Miserable ping-ponged between two look-alike Black Ice Cavern, Freezing Tunnels and stopped for the
night. "omni has sys map, i wish it would just use sys map if its confused" / "or even sys back to silvermere and start
from there.... Stopping all night long instead of scripting is never an option" / "a lot of boards dont have that so we
need to have adequate plan B decision making skills for other boards".
Lost (drift): each pause asks the board's map (where it has one); then Plan B on every board — forget the guess, walk a
room or two till the room is certain (feelout), go on; if that gives up: sys goto where there is one, else carry on
anyway. Only being lost for good again inside 10 min stops."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import path_from_route
from mudpilot.gamestate import RoomView
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


def make(gotos=True, sysmap=True):
    st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
    st.sys_gotos, st.sys_goto_cmds = gotos, "kha, sil"
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
    sent = []
    class Tel:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): sent.append(x)
        def close(self): self.connected = False
    s.telnet = Tel(); s._entered = True
    b, g = s.bot, s.state
    asks = []
    if sysmap:
        s.sysmap.ask = lambda done: asks.append(done) or True
    else:
        s.sysmap.usable = lambda: False
    stopped, regos, feels = [], [], []
    real_stop = b.stop
    b.stop = lambda why="", *a, **k: stopped.append(why) or real_stop(why)
    b.rego = lambda: regos.append(1) or True
    real_start = b.feelout.start
    b.feelout.start = lambda t, th=None, ask=True: feels.append((t, th)) or real_start(t, th, ask)
    mp = path_from_route(s.world, (15, 790), s.world.route((15, 790), (15, 784)), name="Go to 15/784 x")
    def go():
        b.start_path(mp, loop=False, checked=True)
        b._goto_target = (15, 784)
    go()
    g.candidates = [(15, 790)]
    g.view = RoomView("Black Ice Cavern, Freezing Tunnel", None, t=time.time())
    g.view.exits = ["west", "southeast"]
    def drift():
        h = g.room
        b._drift = [(time.time(), "detour", h)] * 3
        return b._drifted("detour")
    return s, b, g, sent, asks, stopped, regos, feels, go, drift


s, b, g, sent, asks, stopped, regos, feels, go, drift = make()
check("1st drift: pauses", drift() and "drift" in b.holds)
check(f"…and asks the board's map ({len(asks)})", len(asks) == 1)
asks[-1]((15, 792))
check(f"the map's answer places us ({g.room})", tuple(g.room or ()) == (15, 792))
b.release("drift")
check("2nd drift: pauses again, no stop", drift() and not stopped)
check(f"…asks the map again ({len(asks)})", len(asks) == 2)
b.release("drift")
check("3rd drift: one more map before giving up, no stop", drift() and not stopped and len(asks) == 3)
b.release("drift")
check("4th drift: Plan B — walks to find out", drift() and feels)
check(f"…carries on to the Go to's end after ({feels[-1:]})", feels and feels[-1][0] == (15, 784))
check(f"…forgot the guess: every look-alike again ({len(g.candidates)})", len(g.candidates) > 1 and g.room is None)
check(f"…not a 'Stopped:' stop ({stopped})", stopped and not stopped[-1].startswith("Stopped"))
sent.clear()
b.resume = {"path": None, "loop": False, "after": None, "target": (15, 784)}
b.feelout.stop("Walked 40 rooms and still can't tell which room this is")
check(f"the walk gave up: sys goto Silvermere ({sent})", any("sys goto sil" in x for x in sent))
b.resume = {"path": None, "loop": False, "after": None, "target": (15, 784)}
b._drift_rego_at = time.time() - 1
b.walking = False
b.tick()
check(f"landed: carries on (Rego) ({regos})", regos)
go(); g.candidates = [(15, 790)]
b._drift_map_last = time.time()
check("lost for good again within 10 min: stops as before", drift() and stopped[-1].startswith("Stopped"))

# a board with no goto's and no map: Plan B, then carry on anyway — never a stop the first time
s, b, g, sent, asks, stopped, regos, feels, go, drift = make(gotos=False, sysmap=False)
b._drift_warned = b._drift_soft_at = time.time()
check("no map, no goto's: Plan B walk", drift() and feels and not asks)
b.resume = {"path": None, "loop": False, "after": None, "target": (15, 784)}
b.feelout.stop("Couldn't work out which room this is")
check(f"…walk gave up: no sys goto, carries on anyway ({regos}, {sent})",
      regos and not any("sys goto" in x for x in sent))

# the walk spreads out: a room we've stood in comes after any new one (Dan: "running between 2 rooms repeatedly isn't a
# good option … walk 4 or 5 rooms in all directions")
fo = b.feelout
A = RoomView("Black Ice Cavern, Freezing Tunnel", None, t=time.time()); A.exits = {"west", "southeast"}
B = RoomView("Black Ice Cavern, Freezing Tunnel", None, t=time.time()); B.exits = {"east", "southwest"}
j = {"peeked": {"W": B, "SE": A}, "came": None, "visited": {fo._sig(B)}}
d, _why = fo._pick(["W", "SE"], j)
check(f"been in the west one already: goes southeast instead ({d})", d == "SE")
j = {"peeked": {"W": B, "SE": A}, "came": None, "visited": set()}
d, _why = fo._pick(["W", "SE"], j)
check(f"neither seen: the usual order ({d})", d in ("W", "SE"))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
