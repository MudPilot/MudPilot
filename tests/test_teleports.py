"""teleports hunt 2026-12-06 (practice server with gates):
0. A room spell that throws your class straight back out (the Grand Hallway's 'battle filter', 17/2991 and 22 more:
   'class 5:teleport 2982 17' … class 13; thief / magic / spellcaster filters) wasn't a wall: a Mage Go to walked S into
   it 8 times, bounced back each time, and stopped "isn't getting anywhere". Now it's planned round (or refused).
1. A boat passage that didn't take ('secure passage to terra fuego' refused: short of the fare on hand, below its level,
   a quest flag) left the walk 'At sea — about 465 s to go' standing on the Blackwater pier for the whole voyage + 90 s
   (~10 min), and the watchdog counts 'at sea' as held. Boarding puts you in a cabin within a second, so still on the
   pier 5 s later (after a look) = it didn't take: the step's own retries decide (4 → look, 8 → round it / stop).
2. A boarding that works still sails and lands as before.
3. A random drop (the Warped Asylum's 'W' from 9/1194) that landed in a look-alike was taken for the map's room on the
   tracker's word — 'Arrived: Go to 9/1198' standing in 9/1204. Its step is never 'plain' now: the board says where."""
import asyncio, os, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
try:
    sys.stdout.reconfigure(errors="replace")
except Exception:
    pass
from mudpilot import simserver, config
from mudpilot.session import Session
from mudpilot.worlddb import WorldDB

ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n, flush=True)


DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mudpilot", "bundled", "Paradigm.db")
PORT = int(os.environ.get("PORT", 2887))
PIER, BEFORE, LAND = (14, 759), (14, 433), (14, 1812)
world = WorldDB(DB)

# ---- 0. a room spell that throws your class back out is a wall (the Grand Hallway's 'battle filter', 17/2991:
#         'class 5:teleport 2982 17' … class 13 — a Mage bounced to 17/2982 eight times, then stopped)
HALL, FILTER, PAST = (17, 2982), (17, 2991), (17, 2992)
every = set(world.items)
for cls, party, want in ((12, [], False), (1, [], True), (1, [12], False), (None, [], True)):
    world.char = {"class": cls, "party_classes": party}
    world.forget_routes()
    r = world.route(HALL, PAST, level=99, have=every)
    who = f"{world.classes.get(cls, {}).get('Name') if cls else 'class unknown'}" + (" leading a Mage" if party else "")
    check(f"{who}: {'walks' if want else 'not planned'} through the battle filter ({[e.to for e in r] if r else r})",
          bool(r and FILTER in [e.to for e in r]) == want)
world.char = {"class": 12, "gate_any": True}
check("…the map-only 'any way in?' check still sees the way", world.class_bounced(FILTER) is False)
world.char = {}
world.forget_routes()

sim =simserver.Sim(world, seed=5, mob_rate=0, start=BEFORE, gates={"level": 60, "cash": 50000000, "kit": []})


def run_server():
    async def go():
        srv = await asyncio.start_server(lambda r, w_: simserver.handle(sim, r, w_), "127.0.0.1", PORT)
        async with srv:
            await srv.serve_forever()
    asyncio.run(go())


threading.Thread(target=run_server, daemon=True).start()
time.sleep(0.5)
st = config.Settings(); st.save = lambda: None; st.board = "Paradigm"; st.my_name = "Tester"
st.host, st.port, st.username = "127.0.0.1", PORT, "Tester"
st.auto_reconnect = False; st.auto_combat = False; st.auto_rest = False; st.char_level = 60
s = Session(st, world_path=DB); s.password = "x"; s._no_log_file = True
s.on_alert = lambda m: None; s.on_no_route = lambda m: None
logs = []
_l = s.log
s.log = lambda m, *a, **k: (logs.append(m), _l(m, *a, **k))[1]
s.connect()


def run(secs, until=None):
    end = time.time() + secs
    while time.time() < end:
        s.poll()
        if until and until():
            return True
        time.sleep(0.02)
    return False


run(6, lambda: s.state.room is not None and s._entered)
s.state.level = 60
pl = sim.players[-1]
iq = s.state.inv_seq
s.send("i")
run(4, lambda: s.state.inv_seq != iq)

# ---- 1. the passage is refused: not 'at sea' on the pier for ten minutes
s.bot.goto(LAND)
run(8, lambda: tuple(pl.room) == PIER)
pl.cash = 100                                       # spent since: the fare can't be paid
t0 = time.time()
run(25, lambda: any("didn't get us aboard" in m for m in logs))
check(f"still on the pier ({pl.room}) — no boat", tuple(pl.room) == PIER)
check(f"'didn't get us aboard' within 25 s ({time.time() - t0:.0f} s)", any("didn't get us aboard" in m for m in logs))
check(f"not 'At sea' any more ({s.bot.status!r})", not str(s.bot.status).startswith("At sea"))
run(90, lambda: not s.bot.walking)
check(f"the step's retries end it in under 2 minutes, not ~10 per try ({s.bot.status!r})",
      not s.bot.walking and "isn't getting anywhere" in str(s.bot.status))

# ---- 2. it can pay now: boards, sails, lands — no false 'didn't get aboard'
pl.cash = 50000000
iq = s.state.inv_seq
s.send("i")
run(4, lambda: s.state.inv_seq != iq)
logs.clear()
s.world.failed_edges.clear() if getattr(s.world, "failed_edges", None) else None
s.bot.goto(LAND)
run(60, lambda: tuple(pl.room) == LAND and not s.bot.walking)
check(f"sailed and landed at {LAND} ({pl.room})", tuple(pl.room) == LAND)
check("'Boarding' then 'Landed'", any(m.startswith("Boarding") for m in logs) and "Landed" in logs)
check("no 'didn't get us aboard' on a good boarding", not any("didn't get us aboard" in m for m in logs))

# ---- 3. a random drop that lands in a look-alike: the board's room number, not 'Arrived' a room off
#         (the Warped Asylum: 'W' from 9/1194 is a drop anywhere in 9/1183-1206; the map says 9/1198)
DROP_FROM, DROP_MAP, DROP_REAL = (9, 1194), (9, 1198), (9, 1204)
pl.room = DROP_FROM
s.state.candidates = [DROP_FROM]
s.send("")
run(4, lambda: s.state.room == DROP_FROM)
forced = [DROP_REAL]
_choice = sim.gates.rng.choice
sim.gates.rng.choice = lambda seq: forced.pop() if (forced and DROP_REAL in seq) else _choice(seq)
logs.clear()
s.bot.goto(DROP_MAP)
run(45, lambda: not s.bot.walking and s.bot.path is None)
check(f"the drop landed in {DROP_REAL} and the board was asked ({[m for m in logs if 'pro' in m][:2]})",
      any(f"confirmed by 'pro': {DROP_REAL[0]}/{DROP_REAL[1]}" in m for m in logs))
check(f"'Arrived' only once really there ({pl.room}, {s.bot.status!r})",
      not any(m.startswith("Arrived: Go to") for m in logs) or tuple(pl.room) == DROP_MAP)

print("ALL PASS" if ok else "SOME FAILED", flush=True)
os._exit(0 if ok else 1)
