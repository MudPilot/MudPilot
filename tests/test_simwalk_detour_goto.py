"""2026-11-30 sim walk: knocked off a loop far from it, the way back is a plain detour (a list of exits). It only does
what's done in the room it's in, and knows nothing of boats:
 - Hill Giant Chief loop (16/800 <-> 16/801): the way back went through 16/551 N, a hidden exit opened by 'tear bark'
   in 16/569 — it walked into the wall, walled it, 'Stopped: no exit n from 16/551 and no other way';
 - Tidepool (13/503): the way back from Town Gates takes the Terra Fuego boat — aboard the Swiftwind it was 'off the
   path' with no route: 'Stopped: lost and no route back to the path' (Stonecaps, the feral courser loop… the same).
Now such a way back is a Go to (it tours to the bark, it knows voyages), and the loop picks up when it gets there."""
import asyncio, os, sys, tempfile, threading, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_detour_goto"))
from mudpilot import config, simserver
from mudpilot.session import Session
from mudpilot.worlddb import WorldDB
from mudpilot.megamud_files import path_from_route
DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)
real = WorldDB(DB)


def scenario(port, A, B, knock_to, secs):
    sim = simserver.Sim(real, seed=5, mob_rate=0, start=A, gates={"level": 55, "strength": 250, "bash_rate": 1.0,
                                                                "search_rate": 1.0, "cash": 5000000})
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
    s.log = lambda m, *a, **k: (logs.append((time.time(), m)), _l(m, *a, **k))[1]
    s.connect()
    def run(secs_, until=None):
        end = time.time() + secs_
        while time.time() < end:
            s.poll()
            if until and until():
                return True
            time.sleep(0.02)
        return False
    run(8, lambda: s.state.room is not None and s._entered)
    s.state.level = 55
    sim.gates.setup(sim.players[-1])
    w = s.world
    loop = path_from_route(w, A, w.route(A, B) + w.route(B, A), name="test loop")
    b = s.bot
    b.start_path(loop, loop=True)
    run(3)
    p = sim.players[-1]
    p.room = knock_to                                 # knocked off the loop (nothing on screen says where)
    s.send("")
    t0 = time.time()
    run(secs, lambda: (tuple(p.room) in (A, B) and time.time() - t0 > 2) or
        (not b.walking and not getattr(b, "_planning", False) and time.time() - t0 > 20))
    back = tuple(p.room) in (A, B)
    l0 = getattr(b, "laps", 0)
    run(30, lambda: getattr(b, "laps", 0) >= l0 + 2)
    laps_ok = getattr(b, "laps", 0) >= l0 + 2 and b.path is not None and b.path.title == "test loop"
    return sim, b, logs, back, laps_ok, p


sim, b, logs, back, laps_ok, p = scenario(int(os.environ.get("PORT", 2496)), (16, 800), (16, 801), (16, 550), 240)
stops = [m for _t, m in logs if "Stopped" in m]
check(f"bark: back on the loop ({p.room}; {stops[:1]})", back)
check(f"bark: torn in 16/569 ({[e for e in sim.gates.events if 'bark' in str(e)][:1]})",
      any("tear bark" in str(e) for e in sim.gates.events))
check(f"bark: never walled 16/551 N ({[m for _t, m in logs if 'the game says so' in m][:1]})",
      not any("the game says so" in m for _t, m in logs))
check(f"bark: the loop goes on ({b.status})", laps_ok)

sim, b, logs, back, laps_ok, p = scenario(int(os.environ.get("PORT", 2496)) - 1, (13, 503), (13, 502), (1, 1), 300)
stops = [m for _t, m in logs if "Stopped" in m]
check(f"boat: back on the loop ({p.room}; {stops[:1]})", back)
check(f"boat: crossed by boat ({[m for _t, m in logs if 'Boarding' in m or 'Landed' in m][:2]})",
      any("Landed" in m for _t, m in logs))
check(f"boat: the loop goes on ({b.status})", laps_ok)
print("ALL PASS" if ok else "SOME FAILED", flush=True); os._exit(0 if ok else 1)
