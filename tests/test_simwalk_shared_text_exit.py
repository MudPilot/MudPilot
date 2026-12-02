"""2026-11-30 sim walk: a key-farm hop through Rhudaur. 'go alley' at 2/2519 is one command two exits share (E to
2/2540, W to 2/2530); the game took the other one, and every re-plan sent it again, back and forth, until the drift
guard stopped the Go to. A text step that lands where another exit with the same command goes: plan round it."""
import asyncio, os, sys, tempfile, threading, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_shared_text"))
from mudpilot import config, simserver
from mudpilot.session import Session
from mudpilot.worlddb import WorldDB
from mudpilot.megamud_files import path_from_route
DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)
PORT = int(os.environ.get("PORT", 2498))   # (runall.py hands each test its own)
real = WorldDB(DB)
sim = simserver.Sim(real, seed=5, mob_rate=0, start=(2, 2519), gates={"level": 55, "strength": 250, "bash_rate": 1.0})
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
st.auto_reconnect = False; st.auto_combat = False; st.auto_rest = False; st.char_level = 55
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
s.state.level = 55
b = s.bot
trail = []
TGT = (2, 2531)
b.goto(TGT)
def done():
    p = sim.players[-1]
    if not trail or trail[-1] != tuple(p.room):
        trail.append(tuple(p.room))
    return tuple(p.room) == TGT or not b.walking
run(150, done)
bounces = sum(1 for k in trail if k == (2, 2540))
check(f"arrived at {TGT} ({sim.players[-1].room}; {b.status})", tuple(sim.players[-1].room) == TGT)
check(f"'go alley' to 2/2540 at most twice ({bounces}; trail {trail[:12]})", bounces <= 2)
check(f"no drift stop ({[m for _t, m in logs if 'Drift' in m or 'Stopped' in m][:2]})",
      not any("Drift" in m or "Stopped" in m for _t, m in logs))
print("ALL PASS" if ok else "SOME FAILED", flush=True); os._exit(0 if ok else 1)
