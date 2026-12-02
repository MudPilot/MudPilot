"""2026-11-30 sim walk, Hill Trolls loop (Rugged Plateau look-alikes): moved off the loop without a room showing,
the 1st 'There is no exit in that direction!' asked no 'pro' (one had gone out under 6 s before) and the 2nd walled two
real exits of the room it only thought it was in — 'Stopped: no exit nw from 2/11323 and no other way on MME's map'.
In a look-alike room the board says which room first (once), as in the dark."""
import asyncio, os, sys, tempfile, threading, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_lookalike_wall"))
from mudpilot import config, simserver
from mudpilot.session import Session
from mudpilot.worlddb import WorldDB
from mudpilot.megamud_files import path_from_route
DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)
PORT = int(os.environ.get("PORT", 2499))   # (runall.py hands each test its own)
A, B = (2, 11340), (2, 11322)
real = WorldDB(DB)
sim = simserver.Sim(real, seed=5, mob_rate=0, start=A)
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
moved = []
_o = s.send
def send(c, from_bot=False):
    p = sim.players[-1] if sim.players else None
    if p and not moved and tuple(p.room) == (2, 11323) and c == "s":
        p.room = (2, 11322)                       # moved off the loop just as the step went out, nothing shown
        moved.append(time.time())
    return _o(c, from_bot)
s.send = send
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
check("the loop goes s from 2/11323", any(x.room == (2, 11323) and x.move.lower() == "s" for x in loop.steps))
b = s.bot
b.locate_now("test start")                       # a 'pro' just went out: the next one is under the 6 s limit
run(2)
b.start_path(loop, loop=True)
run(40, lambda: (moved and time.time() - moved[0] > 12) or not b.walking)
walls = sorted(d for (r, d) in (getattr(w, "walls", None) or set()) if r == (2, 11323))     if isinstance(getattr(w, "walls", None), set) else []
stops = [m for _t, m in logs if "Stopped" in m]
check(f"moved off the loop ({moved})", moved)
check(f"asked 'pro' instead of walling ({[m for _t, m in logs if 'pro' in m or 'no exit' in m][:3]})",
      any("Location confirmed" in m for _t, m in logs if moved and _t > moved[0]))
check(f"no exit of 2/11323 walled ({[m for _t, m in logs if 'the game says so' in m][:2]})",
      not any("the game says so" in m for _t, m in logs))
check(f"still walking the loop ({stops[:1]}; {b.status})", b.walking and not stops)
print("ALL PASS" if ok else "SOME FAILED", flush=True); os._exit(0 if ok else 1)
