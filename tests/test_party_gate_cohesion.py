"""cohesion_gates 12-20: gates each walker passes on their own, where the leader only checked itself.

1. A loop / imported path led through a level gate (or class / race / alignment) a member can't pass: a Go to plans
   round those, but start_path walked a loop straight through — the member was turned back and left on the near side
   (party sim: Miserable lapped 1/72 <-> 1/168 for 2 minutes with a level-5 Revolution standing at 1/72, nobody
   noticed). Now the loop isn't started and says who can't go through.
2. A member turned back by a gate while following (level, class, alignment, quest flag, item — the real game tells
   only them: Dimebag 12-20 08:51 got the toll line, Miserable heard nothing) says so: '@mpsync gate <room> <line>'.
   The leader makes that exit a wall for the party's routing, goes back for them, and a loop through it stops with
   the reason instead of leaving them there every lap.
Not the toll case (its own '@mpsync toll' — another fix)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
from mudpilot.megamud_files import path_from_route
from mudpilot.ansi import Style
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n, flush=True)


def mk(name):
    st = config.Settings(); st.save = lambda: None; st.my_name = name
    s = Session(st, world_path=DB); s._no_log_file = True
    s.telnet.sock = object(); s._entered = True
    sent = []; s.telnet.send_line = lambda c: sent.append(c)
    logs, alerts = [], []
    s.log = lambda m, *a, **k: logs.append(str(m))
    s.on_alert = lambda m: alerts.append(str(m))
    s.on_no_route = lambda m: alerts.append(str(m))
    return s, sent, logs, alerts


def view(s, name, players):
    s.state.view = RoomView(name, {"N", "S"}, [], [], players, time.time()); s.state.view_seq += 1


A, B = (1, 72), (1, 168)                     # 1/72 N -> 1/168 is '(Level: 10 to 999)'

# --- 1. a loop through a level gate a known level-5 member can't pass: not walked
s, sent, logs, alerts = mk("Miserable")
b, g, w = s.bot, s.state, s.world
g.candidates = [A]; g.level = 55; g.carrying = "waterskin"; g.inv_at = time.time()
g.party = {"Revolution": {"t": time.time()}}
view(s, w.room(A).name, ["Revolution"])
b.x._own_party = True
s.partysync.peers = {"Revolution": {"lvl": 5, "t": time.time()}}
loop = path_from_route(w, A, w.route(A, B, level=55) + w.route(B, A, level=55), name="gate loop")
b.start_path(loop, loop=True)
check(f"loop through a level gate a member can't pass: not walked ({b.walking})", not b.walking)
why = " ".join(alerts)
check(f"…and it says who and where ({why[:160]})", "Revolution (level 5)" in why and "1/72" in why)
# the same loop with everyone big enough walks
s.partysync.peers = {"Revolution": {"lvl": 20, "t": time.time()}}
alerts.clear()
b.start_path(loop, loop=True)
check(f"…everyone big enough: walked ({b.walking}, {alerts[:1]})", b.walking)
b.stop("test")
# solo, below it yourself: left to the walk, as before (no party member to stop for)
g.party = {}
g.level = 5
b.x._own_party = False
b.start_path(loop, loop=True)
check(f"solo: the path check doesn't stop for your own level ({b.walking})", b.walking)
b.stop("test")

# --- 2. the follower turned back at a gate while following: tells the leader where
f, fsent, flogs, _fa = mk("Revolution")
f.state.candidates = [(3, 814)]
f.bot.x._following = "Miserable"
f.partysync.peers = {"Miserable": {"t": time.time()}}
f._line([("You may not go through this exit.", Style())])
tg = [c for c in fsent if "@mpsync gate" in c]
check(f"follower turned back: '@mpsync gate' to the leader ({tg})", tg and tg[0].startswith("/Miserable @mpsync gate 3/814 "))
fsent.clear()
f._line([("You may not go through this exit.", Style())])
check("…once a minute, not every line", not any("@mpsync gate" in c for c in fsent))
# the toll line keeps its own message (not this one)
f.bot._cool.pop("mpsync_gate", None)
fsent.clear()
f._line([("You do not have enough to cover the toll of 5 gold crowns.", Style())])
check(f"a toll refusal isn't sent as a gate ({fsent})", not any("@mpsync gate" in c for c in fsent))
# a move typed by hand that the gate refused is ours, not the leader's way
f.bot._cool.pop("mpsync_gate", None)
fsent.clear()
f.state.pending.append(("move", "NE", [(3, 814)]))
f._line([("You may not go through this exit.", Style())])
check(f"our own typed move refused: not sent as the leader's gate ({fsent})", not any("@mpsync gate" in c for c in fsent))
# walking its own path (not following): its own walk deals with it
f.bot._cool.pop("mpsync_gate", None)
f.bot.x._following = None
fsent.clear()
f._line([("You may not go through this exit.", Style())])
check("not following: nothing sent", not any("@mpsync gate" in c for c in fsent))

# --- 3. the leader hears it: the exit is a wall for the party, it goes back for them, a loop through it stops
QA, QB = (3, 814), (3, 815)                  # 3/814 NE -> 3/815 '(Ability: 200 w/value 4 to 999)'
s, sent, logs, alerts = mk("Miserable")
b, g, w, cb = s.bot, s.state, s.world, s.comeback
g.candidates = [QA]; g.level = 55; g.carrying = "waterskin"; g.inv_at = time.time()
g.party = {"Revolution": {"t": time.time()}}
view(s, w.room(QA).name, ["Revolution"])
b.x._own_party = True
cb.tick()
q = path_from_route(w, QA, [w.room(QA).exits["NE"], w.room(QB).exits["SW"]], name="quest loop")
b.start_path(q, loop=True)
check(f"quest-gate loop starts ({b.walking})", b.walking)
b.idx = 1
g.candidates = [QB]; g.history.append(QA); g.history.append(QB)
view(s, w.room(QB).name, [])
s.partysync.command("Revolution", "gate 3/814 You may not go through this exit")
ex = w.room(QA).exits["NE"]
check(f"the exit is a wall for the party's routing now ({(w.refused_doors or {}).get(id(ex))})",
      (w.refused_doors or {}).get(id(ex), 0) > time.time())
check(f"…noted for the walk ({getattr(b, '_party_gates', None)})", (QA, "NE") in (getattr(b, "_party_gates", None) or {}))
check(f"…and it goes back for them ({cb.fetch}, {[m for m in logs if 'Comeback' in m][:1]})",
      cb.fetch and cb.fetch.get("name") == "Revolution")
# back with them at 3/814, the loop's next step is that exit again: stop and say why, don't leave them there again
cb.reset()
b.walking, b.paused = True, False
b.path, b.loop, b.idx = q, True, 0
g.candidates = [QA]
view(s, w.room(QA).name, ["Revolution"])
alerts.clear(); sent.clear()
b._party_gate_ahead(q.steps[0], QA)
check(f"loop at that gate again: stopped, not walked ({b.walking}, {alerts[:1]})",
      not b.walking and any("Revolution can't get through" in a for a in alerts))
check(f"…no 'ne' sent ({sent})", "ne" not in sent)
# a Go to through it (planned before we knew): planned again round it, not walked into; a second time, stopped
gq = path_from_route(w, QA, [w.room(QA).exits["NE"]], name="Go to 3/815")
b.walking, b.paused, b.path, b.loop, b.idx = True, False, gq, False, 0
b._party_gates[(QA, "NE")].pop("replanned", None)
b.pilot.active, b.pilot.need_plan = True, False
alerts.clear()
r1 = b._party_gate_ahead(gq.steps[0], QA)
check(f"Go to at that gate: planned again, not walked or stopped ({r1}, {b.pilot.need_plan}, {b.walking})",
      r1 and b.pilot.need_plan and b.walking and not alerts)
r2 = b._party_gate_ahead(gq.steps[0], QA)
check(f"…the new plan still goes that way: stopped ({r2}, {b.walking})", r2 and not b.walking)
b.pilot.active = False
# the member left the party: their wall doesn't stop the walk
b.walking, b.path, b.loop = True, q, True
g.party = {}
check("member gone from the party: walked as usual", not b._party_gate_ahead(q.steps[0], QA))
# a stranger can't make walls
s2, _s2, _l2, _a2 = mk("Miserable")
s2.bot.x._own_party = True
s2.state.party = {"Revolution": {"t": time.time()}}
s2.state.candidates = [QA]
s2.partysync.command("Stranger", "gate 3/814 You may not go through this exit")
check("a non-member's '@mpsync gate' is ignored",
      not (s2.world.refused_doors or {}).get(id(s2.world.room(QA).exits["NE"])) and not getattr(s2.bot, "_party_gates", None))

# --- 4. the two MudPilots on the practice server: a quest-gated loop, the follower without the flag
import partysim as ps
from mudpilot import simserver
PORT = int(os.environ.get("PORT", 2690))
simserver.BLOCKED = "You may not go through this exit."     # (the realm's refusal, not the sim's catch-all)
sim = ps.server(PORT, QA, gates={"level": 55, "abil": {200: 5}}, opts={"Revolution": {"abil": {}}})
ld = ps.Char(sim, "Miserable", "Revolution"); fo = ps.Char(sim, "Revolution", "Miserable")
ld_alerts = []
ld.s.on_alert = lambda m: ld_alerts.append(str(m))
check("party formed", ps.form_party(ld, fo))
ps.run([ld, fo], 3)
ld.b.start_path(path_from_route(ld.s.world, QA, [ld.s.world.room(QA).exits["NE"], ld.s.world.room(QB).exits["SW"]],
                                name="quest loop"), loop=True)
ps.run([ld, fo], 75, lambda: any("can't get through" in a for a in ld_alerts))
ps.run([ld, fo], 2)
check(f"sim: the follower said it was turned back ({fo.said('Turned back')[:1]})", fo.said("Turned back following"))
check(f"sim: the leader heard it ({ld.said('turned back at')[:1]})", ld.said("was turned back at"))
check(f"sim: the loop stopped instead of lapping without them ({ld.b.walking}, {ld_alerts[-1:]})",
      not ld.b.walking and any("Revolution can't get through" in a for a in ld_alerts))
check(f"sim: together at the end ({ld.p().room}, {fo.p().room})", tuple(ld.p().room) == tuple(fo.p().room))
if os.environ.get("GATE_DEBUG"):
    for c in (ld, fo):
        print("----", c.name); [print(f"  {m}") for _t, m in c.logs[-40:]]
for c in (ld, fo):
    try:
        c.s.disconnect()
    except Exception:
        pass
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
