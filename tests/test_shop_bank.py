"""shop_bank hunt, 2026-12-06.
1. A boss's drops picked up by name ('Boss hunt: picking up what X dropped') took coins the cash rules skip — Miserable
   12-05 got the slave-master's, guardian golem's and Bloody Executioner's silver and copper and dropped them the same
   second (drop unwanted coins). Coins are the loot's job; an item rule's 'drop' / 'never' (the usual junk) isn't got
   either, unless an errand wants it.
2. At the shop counter a refusal ('You cannot afford …', "The shopkeeper won't buy that.", 'You cannot BUY if you are
   not in a shop') didn't stop the list: 'buy rope and grapple' ×10 with cash for 5 sent five more, 1.3 s apart.
   Practice server end to end, then the line handling on its own."""
import asyncio, os, sys, tempfile, threading, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_shop_bank"))
from mudpilot import config, simserver
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
from mudpilot.worlddb import WorldDB
from mudpilot.megamud_files import path_from_route
DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)

# ---------------------------------------------------------------- 1. boss drops
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.boss_loot_cmd = ""
st.drop_default_junk = True
s = Session(st, world_path=DB); s._no_log_file = True
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
s.combatlog.seen_drops = lambda name: (3, {"silver nobles": 2, "copper farthings": 2, "diamond": 1})
s.state.view = RoomView("Ancient Ruin", {"N"}, [], [(1, "emerald-tipped crozier"), (347, "silver nobles"),
                                                    (229, "copper farthings"), (1, "diamond")], [], time.time())
got = s.bosshunt.grab_drops(309)
check(f"boss drops: the crozier, not the coins or the usual junk ({sent})", sent == ["get emerald-tipped crozier"])
sent.clear()
s.bot.errands.wanted = lambda: {"diamond"}
s.bosshunt.grab_drops(309)
check(f"boss drops: an errand's item is got even on the junk list ({sent})", "get diamond" in sent)
s.bot.errands.wanted = lambda: set()
st.item_rules = ["emerald-tipped crozier: never"]
sent.clear()
s.bosshunt.grab_drops(309)
check(f"boss drops: an item rule 'never' is left ({sent})", "get emerald-tipped crozier" not in sent)

# ---------------------------------------------------------------- 2. the counter, line by line
T = s.trips
logs = []
s.log = lambda m, *a, **k: logs.append(m)
def trip(cmds, last):
    T.trip = {"kind": "sell", "room": (1, 334), "cmds": list(cmds), "back": None, "t": time.time(),
              "phase": "doing", "next_at": 0, "why": "test", "last": last}
trip(["buy rope and grapple"] * 5, "buy rope and grapple")
T.note_line("You cannot afford rope and grapple.")
check(f"'You cannot afford': the rest of the buys go ({T.trip['cmds']})", T.trip["cmds"] == [])
trip(["sell torch"] * 3 + ["sell lantern"] * 2, "sell torch")
T.note_line("The shopkeeper won't buy that.")
check(f"shop won't buy it: that item's sells go, the others stay ({T.trip['cmds']})",
      T.trip["cmds"] == ["sell lantern"] * 2)
trip(["sell torch"] * 3 + ["buy torch"], "sell torch")
T.note_line("You cannot SELL if you are not in a shop!")
check(f"not in a shop: every buy / sell goes ({T.trip['cmds']})", T.trip["cmds"] == [])
trip(["buy torch"] * 3, "buy torch")
T.note_line("You just bought torch for 5 copper farthings.")
T.note_line("Revolution says: You cannot afford it")
check(f"other lines leave the list alone ({T.trip['cmds']})", len(T.trip["cmds"]) == 3)
trip(["buy torch"] * 3, "buy torch")
T.trip["phase"] = "going"
T.note_line("You cannot afford torch.")
check("not at the counter yet: nothing dropped", len(T.trip["cmds"]) == 3)
T.trip = None
T.note_line("You cannot afford torch.")      # (no trip: no error)

# ---------------------------------------------------------------- 3. end to end in the practice server
real = WorldDB(DB)
PORT = int(os.environ.get("PORT", 2611))
sim = simserver.Sim(real, seed=5, mob_rate=0, start=(1, 107), gates={"level": 55, "cash": 2500, "kit": ()})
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
st.auto_buy_on, st.auto_buy = True, "rope and grapple 2-10"
s = Session(st, world_path=DB); s.password = "x"; s._no_log_file = True
s.on_alert = lambda m: None; s.on_no_route = lambda m: None
logs = []
_l = s.log
s.log = lambda m, *a, **k: (logs.append(m), _l(m, *a, **k))[1]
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
p = sim.players[-1]
sim.gates.setup(p)
buys = []
_sl = s.telnet.send_line
s.telnet.send_line = lambda x: (buys.append(x) if x.startswith("buy ") else None, _sl(x))[1]
s.send("i")
run(2)
b, w = s.bot, s.world
A, B = (1, 107), (1, 104)
b.start_path(path_from_route(w, A, w.route(A, B) + w.route(B, A), name="test loop"), loop=True)
run(60, lambda: getattr(b, "laps", 0) >= 2 and s.trips.trip is None and any("buy done" in m for m in logs))
bought = [e for e in sim.gates.events if e[0] == "bought"]
check(f"sim: bought what the cash covers ({len(bought)})", len(bought) >= 1)
check(f"sim: one refused buy, not the rest ({len(buys)} sent, {len(bought)} bought)", len(buys) == len(bought) + 1)
check("sim: says why it stopped", any("cannot afford" in m and "not sending the other" in m for m in logs))
check(f"sim: back on the loop ({b.path and b.path.title})", b.path is not None and b.path.title == "test loop")
print("ALL PASS" if ok else "SOME FAILED", flush=True)
os._exit(0 if ok else 1)
