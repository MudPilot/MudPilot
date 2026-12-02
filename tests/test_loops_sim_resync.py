"""loops_sim hunt (2026-12-01): knocked off a loop into look-alikes of two loop rooms far apart.

Brackenfen NW loop (14/9813): 9811 looks just like the loop's 9822 (exits NW, SE) and 9810 like its 9826 (E, NW).
Knocked into 9811 while the tracker was sure it was 9822, the walk resynced to 9822's step and went SE — into 9810,
"9826", a step 50 away, so NW — back into 9811… 14 times "Resynced to step 10/67 / 60/67", then two drift holds:
45 s before it was back on the loop. Now a resync that jumps back or far ahead in a look-alike room asks 'pro' first
(Paradigm), and walks back from where it really is."""
import asyncio, os, sys, tempfile, threading, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_loops_sim_resync"))
from mudpilot import config, simserver
from mudpilot.session import Session
from mudpilot.worlddb import WorldDB
from mudpilot.megamud_files import path_from_route
DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)
real = WorldDB(DB)
A, B, C = (14, 9813), (14, 9823), (14, 9827)
port = int(os.environ.get("PORT", 2487))   # (runall.py hands each test its own)
sim = simserver.Sim(real, seed=5, mob_rate=0, start=A, gates={"level": 55, "strength": 250, "cash": 5000000})
def run_server():
    async def go():
        srv = await asyncio.start_server(lambda r, w_: simserver.handle(sim, r, w_), "127.0.0.1", port)
        async with srv:
            await srv.serve_forever()
    asyncio.run(go())
threading.Thread(target=run_server, daemon=True).start()
time.sleep(0.5)
st = config.Settings(); st.save = lambda: None; st.board = "Paradigm"; st.my_name = "Tester"
st.host, st.port, st.username = "127.0.0.1", port, "Tester"
st.auto_reconnect = False; st.auto_combat = False; st.auto_rest = False; st.char_level = 55
s = Session(st, world_path=DB); s.password = "x"; s._no_log_file = True
s.on_alert = lambda m: None; s.on_no_route = lambda m: None
logs = []
_l = s.log
s.log = lambda m, *a, **k: (logs.append(m), _l(m, *a, **k))[1]
sent = []
_o = s.send
s.send = lambda c, from_bot=False: (sent.append(c), _o(c, from_bot))[1]
s.connect()
def run(secs, until=None):
    end = time.time() + secs
    while time.time() < end:
        s.poll()
        if until and until():
            return True
        time.sleep(0.02)
    return False
run(8, lambda: s.state.room is not None and s._entered)
s.state.level = 55
sim.gates.setup(sim.players[-1])
w, b, g = s.world, s.bot, s.state
# (the real loop's shape: out past 9822 once, round by 9826 and back the other way)
seq = [9813, 9814, 9815, 9816, 9817, 9818, 9819, 9820, 9821, 9822, 9823, 9824, 9825, 9826, 9827, 9826, 9825, 9824,
       9887, 9886, 9885, 9815, 9814, 9813]
rt = []
for a_, b_ in zip(seq, seq[1:]):
    rt += w.route((14, a_), (14, b_))
loop = path_from_route(w, A, rt, name="test loop")
i22 = next(i for i, x in enumerate(loop.steps) if x.room == (14, 9822))
i26 = next(i for i, x in enumerate(loop.steps) if x.room == (14, 9826) and x.move.upper() == "NW")
check(f"9822 is on the loop once ({[x.room for x in loop.steps].count((14, 9822))})",
      [x.room for x in loop.steps].count((14, 9822)) == 1)
check(f"the loop has 9822 (step {i22 + 1}) and 9826 NW (step {i26 + 1}) far apart", i26 - i22 > 5)
b.start_path(loop, loop=True)
run(4, lambda: b.idx > i26 + 1)
p = sim.players[-1]
run(10, lambda: not g.pending and b.idx > i26 + 1)
# knocked into 9811, and the tracker's sure it's 9822 (a look-alike, nothing on screen to tell them apart)
b.hold("test", "knock")
run(1.5)
p.room = (14, 9811)
g.candidates = [(14, 9822)]
g.pending.clear()
b.idx = i26 + 3                                       # (the walk was a few steps past 9826)
n0, l0 = len(sent), len(logs)
b.release("test")
loop_rooms = {x.room for x in loop.steps}
run(25, lambda: tuple(p.room) in loop_rooms and g.room == tuple(p.room) and len(sent) > n0 + 2)
resyncs = [m for m in logs[l0:] if "Resynced" in m]
pro_at = next((i for i, c in enumerate(sent[n0:]) if c == "pro"), None)
moves = [c for c in sent[n0:n0 + (pro_at or 0)] if c in ("se", "nw", "n", "s", "e", "w", "ne", "sw")]
check(f"asked 'pro' before walking off on the look-alike's step ({sent[n0:n0 + 6]})", pro_at is not None and not moves)
check(f"back on the loop at {tuple(p.room)}", tuple(p.room) in loop_rooms)
check(f"no ping-pong ({len(resyncs)} resyncs) and no drift hold",
      len(resyncs) <= 2 and not any("Drift:" in m for m in logs[l0:]))
print("ALL PASS" if ok else "SOME FAILED", flush=True); os._exit(0 if ok else 1)
