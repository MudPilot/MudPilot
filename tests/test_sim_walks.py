"""sim_walks hunt 2026-12-06: walking Go tos / loops end to end — what stalled or stopped.

1. Searching for a hidden exit from a look-alike twin: 14/1506 City Sewers has a searchable S; its twin 14/1507 shows
   the same name and exits. Knocked into 1507 just as the step went out, the walk searched south 20 times ('checking the
   room' after 3 was a plain look, which can't tell them apart) and stopped 'searched south 20 times, no exit'.
2. Practice server: a hidden exit opened by saying something ('say midnight reveals secret knowledge' 6/2563 W, 'say
   faith' 10/3 N) was eaten as chat since 12-01 (party play), so every sim walk through them stopped 'no exit'.
(The watchdog-at-sea case found here too went in with loops_paths / party_live.)"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import path_from_route

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
st.auto_rest = False; st.auto_combat = False; st.auto_bless = False; st.auto_spells = False
DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mudpilot", "bundled", "Paradigm.db")


ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n)


# ---- 1. search from a look-alike twin (practice server with gates: the hidden exit is real there)
import asyncio, threading, tempfile
from mudpilot import simserver
from mudpilot.worlddb import WorldDB
PORT = int(os.environ.get("PORT", 2498))
real = WorldDB(DB)
TWIN, HID, BELOW = (14, 1507), (14, 1506), (14, 1707)
sim = simserver.Sim(real, seed=5, mob_rate=0, start=TWIN,
                    gates={"level": 55, "cls": "Mage", "race": "Human", "align": "Good", "search_rate": 1.0,
                           "cash": 1000, "kit": []})


def run_server():
    async def go():
        srv = await asyncio.start_server(lambda r, w_: simserver.handle(sim, r, w_), "127.0.0.1", PORT)
        async with srv:
            await srv.serve_forever()
    asyncio.run(go())


threading.Thread(target=run_server, daemon=True).start()
time.sleep(0.5)
st2 = config.Settings(); st2.save = lambda: None; st2.board = "Paradigm"; st2.my_name = "Tester"
st2.host, st2.port, st2.username = "127.0.0.1", PORT, "Tester"
st2.auto_reconnect = False; st2.auto_combat = False; st2.auto_rest = False
s2 = Session(st2, world_path=DB); s2.password = "x"; s2._no_log_file = True
s2.on_alert = lambda m: None; s2.on_no_route = lambda m: None
logs2 = []
_l2 = s2.log
s2.log = lambda m, *a, **k: (logs2.append(m), _l2(m, *a, **k))[1]
s2.connect()


def run(secs, until=None):
    end = time.time() + secs
    while time.time() < end:
        s2.poll()
        if until and until():
            return True
        time.sleep(0.02)
    return False


run(8, lambda: s2.state.room is not None and s2._entered)
w2, b2 = s2.world, s2.bot
check("1506 and 1507 look alike", w2.look_alike(HID) and w2.look_alike(TWIN))
lp2 = path_from_route(w2, HID, w2.route(HID, BELOW) + w2.route(BELOW, HID), name="sewer loop")
check(f"the loop searches south from 1506 ({[(x.room, x.move, x.pre) for x in lp2.steps][:1]})",
      any(x.room == HID and x.move.lower() == "s" for x in lp2.steps))
b2.locate_now("test start")                       # a 'pro' just went out: the next is under the 6 s limit
run(1.5)
s2.state.candidates = [HID]                         # the tracker thinks 1506; really in its twin 1507
b2.start_path(lp2, loop=True, checked=True)
run(30, lambda: sim.players and tuple(sim.players[-1].room) == BELOW or not b2.walking)
stops = [m for m in logs2 if "Stopped" in m]
check(f"got down the hidden south exit ({sim.players[-1].room}; {stops[:1]})",
      tuple(sim.players[-1].room) == BELOW)
check(f"no 'searched south 20 times' stop ({b2.status})", not any("searched" in m for m in stops))

# ---- 2. the practice server opens a hidden exit for its 'say' command (not chat)
p2 = simserver.Player(real, (6, 2563))
sim.players.append(p2)
said = sim.party_cmd(p2, "say midnight reveals secret knowledge", "say midnight reveals secret knowledge",
                     "say midnight reveals secret knowledge".split())
check(f"'say midnight reveals secret knowledge' in 6/2563 isn't chat ({said})", said is None)
chat = sim.party_cmd(p2, "say hello", "say hello", ["say", "hello"])
check(f"other 'say' is still chat ({chat})", chat and "You say" in chat[0])
sim.players.remove(p2)
print("ALL PASS" if ok else "SOME FAILED", flush=True)
os._exit(0 if ok else 1)
