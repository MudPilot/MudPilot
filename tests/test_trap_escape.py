"""12-20 (Dan, #57 + #62 â€” Omni party 15:56): the leader walked into a 200-damage wheel trap with 227 max HP ("more than
you can spare even at full HP; going on"), the hit took it to 38/227 in an empty room, 'HP dropping' counted as a
threat, it sys-goto'd out and split the party.
#57: a known trap that would take you under the escape line even at full HP â€” go round it when there's another way,
     else stop before it (Rego walks in anyway). Disarming set up: as before.
#62: a trap's own hit with nothing in the room doesn't escape / hang up â€” unless a monster shows up or HP keeps falling."""
import os, sys, tempfile, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_trap_escape"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import path_from_route
from mudpilot.gamestate import RoomView
from mudpilot.ansi import Style
ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n)


st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.char_level = 55
st.hangup_low_hp, st.hangup_hp_pct, st.auto_rest, st.disarm_traps = True, 25, True, False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
b, w, g = s.bot, s.world, s.state
b._trap_helper = lambda: None

# ---- #57: 14/8543 E is a 400-damage trap with a 39-room way round
g.max_hp, g.hp, g.level = 450, 450, 55
g.max_hp_read = True
s.route_char()
src = (14, 8543)
ex = w.room(src).exits["E"]
dest = tuple(ex.to)


def trip():
    mp = path_from_route(w, src, [ex], name=f"Go to {dest[0]}/{dest[1]}")
    b.path, b.idx, b.loop = mp, 0, False
    g.candidates = [src]
    return mp


mp = trip()
check("the step is the trap", b._trap_wall.__self__ is b and mp.steps[0].dest == dest)
del logs[:]
held = b._trap_wall(mp.steps[0])
traps_left = [x for x in (b.path.steps if b.path else []) if x.room == src and x.dest == dest]
check(f"450 max HP, 400-damage trap, 25% line: goes round it ({held}, {logs[-3:]})",
      held and any("going round it" in m for m in logs))
check(f"â€¦the new route doesn't take the trap ({len(b.path.steps) if b.path else None} steps)",
      b.path is not None and not traps_left)
w.forget_routes()
getattr(w, "failed_edges", {}).pop((src, "E"), None)

# no other way: stop before it
mp = trip()
stops = []
b.route_around = lambda *a, **k: False
real_stop = b.stop
b.stop = lambda why="Stopped": stops.append(why)
held = b._trap_wall(mp.steps[0])
check(f"no other way: stops before the trap ({held}, {stops})",
      held and stops and "escape line" in stops[0] and "Rego" in stops[0])
check("â€¦and remembers which trap", b._trap_stopped == (src, dest))

# your Rego walks in
b._user_started = lambda n=5: True
b._rego_goto = lambda *a, **k: True
b.resume = {"target": dest, "after": None}
b.rego()
check(f"Rego (yours) lets that trap through ({b._trap_go})", b._trap_go and b._trap_go[0] == (src, dest))
stops.clear()
check("â€¦the next check goes on", not b._trap_wall(mp.steps[0]) and not stops)
b._trap_go = None

# not for traps full HP can take, nor with disarming on
g.max_hp = g.hp = 3000
check("3000 max HP: the trap isn't a wall (rest-to-full logic as before)", not b._trap_wall(mp.steps[0]))
g.max_hp = g.hp = 450
st.disarm_traps = True
check("disarming set up: disarm first, no stop", not b._trap_wall(mp.steps[0]) and not stops)
st.disarm_traps = False
st.hangup_low_hp = False
check("no low-HP line set: as before", not b._trap_wall(mp.steps[0]) and not stops)
st.hangup_low_hp = True
b.stop = real_stop

# the walker notes the trap step for safety
b._note_trap_step(mp.steps[0])
check("the walker notes the trap step", b._trap_step[:2] == (src, dest))


# ---- #62: the trap's own hit in an empty room
def make():
    st2 = config.Settings(); st2.save = lambda: None; st2.my_name = "Tester"
    st2.hangup_low_hp, st2.hangup_hp_pct = True, 25
    s2 = Session(st2, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s2._no_log_file = True
    lg, hangs = [], []
    s2.log = lambda m, *a, **k: lg.append(m)

    class FakeTel:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): pass
        def close(self): self.connected = False
    s2.telnet = FakeTel(); s2._want_connected = True; s2._entered = True; s2._connected_at = time.time() - 100
    s2.state.max_hp_read = True
    s2.safety.hangup = lambda reason: hangs.append(reason)
    feed = lambda *ls: [s2._line([(l, Style())]) for l in ls]
    feed("[HP=227/MA=100]:")
    s2.state.max_hp = 227
    s2.safety._low_hp_check()
    return s2, lg, hangs, feed


def empty_room(s2, name="Darkened Tunnel"):
    s2.state.view = RoomView(name, {"E", "W"}, t=time.time())
    s2.state.in_combat = False


def drop(s2, feed, hp):
    feed(f"[HP={hp}/MA=100]:")
    s2.state.hp = hp
    s2.safety._low_hp_check()


# a walked trap step (the walker's note), out of the room it left, nothing here
s2, lg, hangs, feed = make()
empty_room(s2)
s2.state.candidates = [(3, 656)]
s2.bot._trap_step = ((3, 655), (3, 656), time.time())
drop(s2, feed, 38)
check(f"trap hit to 38/227 in an empty room: no escape / hang-up ({hangs}, {lg[-1:]})",
      not hangs and any("not escaping" in m for m in lg))
# â€¦HP keeps falling: escape
drop(s2, feed, 10)
check(f"â€¦HP keeps falling: escapes ({hangs})", hangs and "falling" in hangs[0])

# a trap line ('Spikes shoot outâ€¦'), then a monster shows up
s2, lg, hangs, feed = make()
empty_room(s2)
s2.state.candidates = [(9, 150)]
feed("Spikes shoot out and stab you viciously!")
drop(s2, feed, 40)
check(f"trap line + empty room: no escape ({hangs})", not hangs)
time.sleep(0.01)
s2.state.view = RoomView("Darkened Tunnel", {"E", "W"}, monsters=[("orc", {"name": "orc", "exp": 50})],
                         t=time.time())
drop(s2, feed, 38)
check(f"â€¦a monster shows up: escapes ({hangs})", hangs and "showed up" in hangs[0])

# no trap: HP drop in an empty room still escapes as before
s2, lg, hangs, feed = make()
empty_room(s2)
s2.state.candidates = [(3, 656)]
drop(s2, feed, 38)
check(f"no trap: an HP drop still escapes ({hangs})", hangs)

# a trap line but a monster in the room: escapes as before
s2, lg, hangs, feed = make()
s2.state.view = RoomView("Darkened Tunnel", {"E"}, monsters=[("orc", {"name": "orc", "exp": 50})], t=time.time())
s2.state.candidates = [(9, 150)]
feed("Spikes shoot out and stab you viciously!")
drop(s2, feed, 40)
check(f"trap line with a monster here: escapes as before ({hangs})", hangs)

# the walker's note but still in the room it left (the step didn't go): escapes as before
s2, lg, hangs, feed = make()
empty_room(s2)
s2.state.candidates = [(3, 655)]
s2.bot._trap_step = ((3, 655), (3, 656), time.time())
drop(s2, feed, 38)
check(f"note but still in the room before the trap: escapes as before ({hangs})", hangs)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
