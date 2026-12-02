"""Stock-board Go to sweep (bug hunt 2026-12-01): a wandering boss has a row of rooms (the Bloody Executioner,
17/590-611 on the Winding Trail). Alt+R went in, and the walk stopped again before each of the next ~20 rooms — one
Go to needed Alt+R 11-24 times. Now Alt+R covers that boss for the rest of the walk (5 min); another boss, another
walk, or Stop still stops as before.
Also: a Go to started in a look-alike room on a board with no 'pro' said "press Enter and try again" (which can't
help) — 0 of 26 such starts went. Now it plans from the twin nearest the target and the pilot sorts out which it was;
a guessed room whose step gets no move answer (stock "Huh?" to 'go path') is ruled out after the step time-out."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mudpilot", "bundled", "Stock.db")
st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.board = "Stock"
st.stop_before_boss = True
s = Session(st, world_path=DB); s._no_log_file = True
s.on_alert = lambda m: None
s.send = lambda c, *a, **k: None
b, gs, w = s.bot, s.state, s.world
gs.max_hp = gs.hp = 300                                  # (a level-35-ish character: the Executioner is a stop)
byr = w.bosses_by_room()
row = sorted(k for k, bs in byr.items() if any(x["name"].lower() == "bloody executioner" for x in bs))
check(f"the Bloody Executioner has a row of rooms ({len(row)})", len(row) >= 5)
Step = type("Step", (), {})
def step(dest):
    x = Step(); x.dest = dest; x.dir = "E"; x.cmd = "e"
    return x
b.path = type("P", (), {"steps": [], "title": "Go to 6/837 Marble Tomb Corridor"})()
b.walking = False
b._goto_target = (6, 837)
check("stops before his first room", b._boss_ahead(step(row[0])) and b._boss_hold == row[0])
check("Alt+R goes in", b.resume_boss())
check("…and his next room on this walk doesn't stop again", not b._boss_ahead(step(row[1])))
check("…nor the one after", not b._boss_ahead(step(row[2])))
# another walk: stops again
b.path = type("P", (), {"steps": [], "title": "Go to 17/866 Blackwood Forest"})()
b._goto_target = (17, 866)
check("another Go to stops before him again", b._boss_ahead(step(row[3])))
b.resume_boss()
check("(Alt+R on that walk)", not b._boss_ahead(step(row[4])))
b._boss_go = (b._boss_go[0], b._boss_go[1], time.time() - b.BOSS_GO_SECS - 1)
check("five minutes later: stops again", b._boss_ahead(step(row[4])))
b.resume_boss()
b.stop("Stopped by you")
b.path = type("P", (), {"steps": [], "title": "Go to 17/866 Blackwood Forest"})()
check("after Stop: stops again", b._boss_ahead(step(row[1])))
# a different boss isn't covered by his Alt+R
b.resume_boss()
other = next((k for k, bs in byr.items() if k not in row and any(x.get("exp", 0) > 0 and b.hostile(x)
                                                                  and x["name"].lower() != "bloody executioner"
                                                                  for x in bs)
              and b._boss_stops(k)), None)
check(f"another boss ({other}) still stops", other is not None and b._boss_ahead(step(other)))

# ---- a Go to from a look-alike room on a no-'pro' board (practice server, Stock map)
import asyncio, threading
from mudpilot import simserver
from mudpilot.worlddb import WorldDB
PORT = int(os.environ.get("PORT", 32461))
os.environ["PROFMT"] = "Your command had no effect."      # stock: no 'pro'
world = WorldDB(DB)
sim = simserver.Sim(world, seed=3, mob_rate=0.0, start=(12, 1038))   # Rocky Trail: 12/1032 looks the same
def serve():
    async def go():
        srv = await asyncio.start_server(lambda r, w_: simserver.handle(sim, r, w_), "127.0.0.1", PORT)
        async with srv:
            await srv.serve_forever()
    asyncio.run(go())
threading.Thread(target=serve, daemon=True).start()
time.sleep(0.5)
st3 = config.Settings(); st3.save = lambda: None; st3.board = "Stock"
st3.host, st3.port, st3.username, st3.my_name, st3.auto_reconnect = "127.0.0.1", PORT, "Tester", "Tester", False
st3.auto_combat = False; st3.char_level = 35
s3 = Session(st3, world_path=DB); s3._no_log_file = True; s3.password = "x"
s3.on_alert = lambda m: None; s3.on_no_route = lambda m: None
s3.connect()
def run(secs, until):
    end = time.time() + secs
    while time.time() < end:
        s3.poll()
        if until():
            return True
        time.sleep(0.02)
    return False
run(10, lambda: s3._entered and s3.state.candidates)
s3.state.level = 35
check(f"the start is a look-alike the tracker can't tell apart ({sorted(s3.state.candidates)})",
      len(s3.state.candidates) >= 2 and (12, 1038) in s3.state.candidates and s3.state.room is None)
b3 = s3.bot
b3.goto((12, 1065))
pl = sim.players[-1]
got = run(60, lambda: tuple(pl.room) == (12, 1065) and not b3.walking)
check(f"the Go to went and arrived ({pl.room}, {b3.status})", got)
check("it said it was going on from a guess, not 'press Enter'",
      any("look-alike rooms this is" in l for l in s3.logs) and not any("Can't route" in l for l in s3.logs))
try:
    s3.disconnect()
except Exception:
    pass

# ---- a guessed room whose step gets no move answer (a stock "Huh?") is ruled out after the step time-out
pi = b.pilot
pi.target = (6, 1429); pi.mp = None; pi._guess = None
b._step_timeouts = 0
c2 = [(17, 223), (17, 231)]
first = pi._likeliest(c2)
b._step_timeouts += 1
check(f"after a step time-out the guess moves on ({first} → {pi._likeliest(c2)})",
      first is not None and pi._likeliest(c2) not in (None, first))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
