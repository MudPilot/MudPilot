"""Stock boards (bug hunt 2026-12-06): knocked off a loop into look-alike rooms on a board with no 'pro'. Nothing
tells the look-alikes apart while you stand still, so the loop pressed Enter for 60 s and stopped ("couldn't find the
path for 60s") — 7 of the first 15 stock loops knocked 3-6 rooms off. Now it goes to the nearest room of the loop from
the likeliest look-alike (Go to's own guess) and the loop carries on. Practice server on the Stock map; 7/507 Fungus
Forest looks like 7 other rooms."""
import os, sys, time, asyncio, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ["PROFMT"] = "Your command had no effect."      # stock: no 'pro'
from mudpilot import config, simserver
from mudpilot.session import Session
from mudpilot.worlddb import WorldDB
from mudpilot.pathbuilder import route_to_mpath
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mudpilot", "bundled", "Stock.db")
PORT = int(os.environ.get("PORT", 32481))
START, FAR, KNOCK = (7, 519), (7, 623), (7, 507)
world = WorldDB(DB)
sim = simserver.Sim(world, seed=3, mob_rate=0.0, start=START,
                    gates={"kit": [], "level": 30, "cls": "Mage", "race": "Human", "align": "Good", "timed": [],
                           "seed": 3, "cash": 100000, "strength": 60, "picklocks": 0})
g = sim.gates
_cmd = g.command
knock = []
def command(p, cmd, low, parts, d, user):
    if knock and d:                                       # the next move: "You stumble…", somewhere else
        p.room = knock.pop()
        return ["You stumble and fall, and find yourself somewhere else!", sim.render(p)]
    return _cmd(p, cmd, low, parts, d, user)
g.command = command
def serve():
    async def go():
        srv = await asyncio.start_server(lambda r, w_: simserver.handle(sim, r, w_), "127.0.0.1", PORT)
        async with srv:
            await srv.serve_forever()
    asyncio.run(go())
threading.Thread(target=serve, daemon=True).start()
time.sleep(0.5)
st = config.Settings(); st.save = lambda: None; st.board = "Stock"
st.host, st.port, st.username, st.my_name, st.auto_reconnect = "127.0.0.1", PORT, "Tester", "Tester", False
st.auto_combat = False; st.char_level = 30
s = Session(st, world_path=DB); s._no_log_file = True; s.password = "x"
s.on_alert = lambda m: None; s.on_no_route = lambda m: None
s.connect()
def run(secs, until):
    end = time.time() + secs
    while time.time() < end:
        s.poll()
        if until():
            return True
        time.sleep(0.02)
    return False
run(10, lambda: s._entered and s.state.room == START)
s.state.level = 30
sim.gates.setup(sim.players[-1])
check("starts in the loop's first room", s.state.room == START)
w = s.world
mp, why = route_to_mpath(w, START, w.route(START, FAR) + w.route(FAR, START), "Hazy Swamp test loop")
check(f"a loop on the Stock map ({len(mp.steps) if mp else why} steps)", mp is not None and mp.is_loop)
b = s.bot
b.start_path(mp, loop=True)
pl = sim.players[-1]
run(30, lambda: b.idx >= 10)
knock.append(KNOCK)
run(5, lambda: tuple(pl.room) == KNOCK)
check("knocked into a look-alike (7/507 Fungus Forest)", tuple(pl.room) == KNOCK)
run(3, lambda: False)
check(f"the tracker can't tell which ({len(s.state.candidates or [])} look-alikes)",
      s.state.room is None and len(s.state.candidates or []) >= 2)
loop_rooms = {x.room for x in mp.steps}
back = run(70, lambda: tuple(pl.room) in loop_rooms and b.walking and b.path is not None and b.path.is_loop)
check(f"back on the loop, still looping ({pl.room}, {b.status})", back)
check("it said why it went (no 'pro', Go to the path)",
      any("look-alike rooms and this board has no 'pro'" in l for l in s.logs))
check("never 'couldn't find the path for 60s'", not any("couldn't find the path" in l for l in s.logs))
laps0 = b.laps
run(60, lambda: b.laps > laps0)
check(f"and the loop goes round again (laps {laps0} → {b.laps})", b.laps > laps0)

# ---- a board WITH 'pro' (Paradigm): left to 'pro', no Go to
b2 = s.bot
b2._locate_failed, b2._no_locate = 0, False
st.locate_cmd = "pro"
s.state.locate_ok += 1                                    # (it answered once: not off)
b2._cool.pop("lost_lookalike_goto", None)
s.state.candidates = [(7, 507), (7, 509)]
b2._last_progress = time.time() - 10
check("with 'pro' working it doesn't guess", not b2._lost_lookalike_goto(mp, mp.steps[0], time.time()))

# ---- an imported loop (matched by room codes), lost among rooms that only LOOK like its steps: no jumping to them
# (Undermountain Caverns on the Stock map: NE, SW, NE… 14 times "Resynced to step 48/66 / 53/66", then stopped)
import copy
mp2 = copy.copy(mp); mp2.resolve_note = "50/50 steps exact"
b2.path, b2.idx = mp2, 0
twins = [(7, 541), (7, 553), (7, 561)]                   # look like step 10 (7/648), aren't on the loop
s.state.candidates = list(twins)
b2._locate_failed = 3
check("no 'pro': a look-alike of step 10 isn't taken for step 10", b2._index_for_current(0) is None)
s.state.candidates = twins + [(7, 648)]
check("…the step's own room among them still is", b2._index_for_current(0) == 9)
s.state.candidates = list(twins)
b2._locate_failed, b2._locate_ok_mark = 0, s.state.locate_ok
check("with 'pro' working: as before (it asks 'pro' about a jump)", b2._index_for_current(0) == 9)
try:
    s.disconnect()
except Exception:
    pass

# ---- 'abil' on a board that never answers it (stock: 'Your command had no effect.'): every say/ask/push… and every
# half hour sent it again. Two unanswered and none ever answered: off for the session.
def abil_bot():
    st4 = config.Settings(); st4.save = lambda: None; st4.my_name = "Tester"; st4.board = "Stock"
    s4 = Session(st4, world_path=DB); s4._no_log_file = True
    sent = []
    s4.send = lambda c, *a, **k: sent.append(c)
    s4._connected_at = time.time() - 100
    return s4, s4.bot, sent
def read_once(s4, b4, poke=True):
    now = time.time()
    s4.state.last_prompt = now
    b4._cool.pop("abil_all", None)
    if poke and getattr(b4, "_abil_read", None):
        b4._abil_read = (b4._abil_read[0], now - 700)               # (12-11: older than QUEST_POKE_GAP)
        b4._quest_poke = now - 5                          # a say/ask/push… a few seconds ago
    return b4._read_quest_flags()
s4, b4, sent = abil_bot()
read_once(s4, b4)
b4._abil_read = ("sent", time.time() - 5)
b4._take_abil_answer(time.time())                         # no answer
read_once(s4, b4)
b4._abil_read = ("sent", time.time() - 5)
b4._take_abil_answer(time.time())                         # no answer again
n = sent.count("abil")
check(f"stock: 'abil' tried twice ({n})", n == 2 and b4.abil_off())
read_once(s4, b4)
check("…then not again after a quest-style command", sent.count("abil") == 2)
check("…nor for a Go to with no way there", not b4._reread_flags((7, 623)) and sent.count("abil") == 2)
s5, b5, sent5 = abil_bot()
read_once(s5, b5)
s5.state.abil_seen_at = time.time()                      # Paradigm answered
b5._abil_read = ("sent", time.time() - 5)
b5._take_abil_answer(time.time())
b5._abil_read = ("sent", time.time() - 5)
b5._take_abil_answer(time.time())                         # (one it missed: answered before, still on)
s5.world.paradigm = True       # (off Paradigm one answered read a session is all — Dan 12-08, test_stock_abil)
check("a board that answered 'abil' keeps reading it", not b5.abil_off() and read_once(s5, b5))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
