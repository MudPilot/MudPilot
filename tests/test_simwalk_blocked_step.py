"""2026-11-30 sim walk (sim_1123 D2): a loop step answered 'Your path is blocked.' put the walk one step back on
each try ('Resynced to step 16/30'), and each of those counted as being knocked off the path — 7 in a few seconds,
'Drift: … pausing 10 s', the loop held ~30 s before it went round. A move that didn't go isn't drift: the resend
guard goes round it straight away."""
import asyncio, os, sys, tempfile, threading, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_blocked_step"))
from mudpilot import config, simserver
from mudpilot.session import Session
from mudpilot.worlddb import WorldDB
from mudpilot.megamud_files import path_from_route
DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)
PORT = int(os.environ.get("PORT", 2497))   # (runall.py hands each test its own)
A, B = (1, 1), (1, 16)
real = WorldDB(DB)
sim = simserver.Sim(real, seed=11, mob_rate=0, start=A)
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
st.auto_reconnect = False; st.auto_combat = False; st.auto_rest = False
s = Session(st, world_path=DB); s.password = "x"; s._no_log_file = True
s.on_alert = lambda m: None; s.on_no_route = lambda m: None
logs = []
_l = s.log
s.log = lambda m, *a, **k: (logs.append((time.time(), m)), _l(m, *a, **k))[1]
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
w = s.world
loop = path_from_route(w, A, w.route(A, B) + w.route(B, A), name="test loop")
i = next(k for k, x in enumerate(loop.steps) if x.room == B)
blk = real.room(B).exits[loop.steps[i].dir]
blk.kind = "restricted"                                  # the plain server answers 'Your path is blocked.'
b = s.bot
b.start_path(loop, loop=True)
run(60, lambda: any("going round" in m or "way round" in m for _t, m in logs) or not b.walking)
drift = [m for _t, m in logs if m.startswith("Drift:")]
rs = [t for t, m in logs if "Resynced" in m]
rd = [t for t, m in logs if "going round" in m]
check(f"went round the blocked {loop.steps[i].dir} at {B} ({[m for _t, m in logs if 'round' in m][:2]})", rd)
check(f"no 'Drift' pause for a move that didn't go ({drift[:1]})", not drift)
check(f"round it within 10 s of the first block ({(rd[0] - rs[0]) if rd and rs else None})",
      rd and rs and rd[0] - rs[0] < 10)
check(f"still walking ({b.status})", b.walking)
print("ALL PASS" if ok else "SOME FAILED", flush=True); os._exit(0 if ok else 1)
