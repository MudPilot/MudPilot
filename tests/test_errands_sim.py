"""2026-12-01 errands in the practice server (simserver gates now has a bank and a shop counter: deposit / withdraw /
sell). Real end-to-end trips:
 - Go to 16/1095 from 8/978 with 0 copper: the bank (Khazarad) first, then the rope, then on (live_1201's bug);
 - the same with 5,000 copper: the rope from the Musty Store (8/486) — the cheapest-way memo from 8/978, re-routed
   from the shop, went through the Dark Tower's glowing-key door: "Not walking …: you need glowing key";
 - the same with an empty bank account: it walked to the shop with 0 copper, failed 3 buys, "Stopped: couldn't buy
   the rope and grapple (enough cash?)" — now it says why before walking anywhere;
 - a loop's end-of-lap deposit and sell trips go and come back to the loop, without "careful — 8 dangerous lair(s)"
   notes from weighing banks / shops it didn't pick."""
import asyncio, os, sys, tempfile, threading, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_errands_sim"))
from mudpilot import config, simserver
from mudpilot.session import Session
from mudpilot.worlddb import WorldDB
from mudpilot.megamud_files import path_from_route
DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)
real = WorldDB(DB)


def start(port, room, gates, cfg=None):
    sim = simserver.Sim(real, seed=5, mob_rate=0, start=room, gates=gates)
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
    for k, v in (cfg or {}).items():
        setattr(st, k, v)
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
    s.send("i")
    run(2)
    return sim, s, p, logs, run


def rope_goto(port, cash, bank):
    sim, s, p, logs, run = start(port, (8, 978), {"level": 55, "strength": 250, "bash_rate": 1.0, "search_rate": 1.0,
                                                  "cash": cash, "kit": (), "bank": bank})
    b = s.bot
    b.goto((16, 1095))
    t0 = time.time()
    run(150, lambda: any("Walking path: Go to 16/1095" in m for m in logs) or
        (not b.walking and not getattr(b, "_planning", False) and b.errands.active is None and s.trips.trip is None
         and time.time() - t0 > 20))
    ev = [e[0] for e in sim.gates.events]
    return logs, ev, p, b


BASE = int(os.environ.get("PORT", 2481))   # (runall.py hands each test its own block of ports)
logs, ev, p, b = rope_goto(BASE, 0, 10000000)
check(f"broke: withdrew at the bank ({ev})", "withdraw" in ev)
check(f"broke: bought the rope ({ev})", "bought" in ev)
check(f"broke: on with the Go to ({[m for m in logs if 'Not walking' in m or 'Stopped' in m][:1]})",
      any("Walking path: Go to 16/1095" in m for m in logs))

logs, ev, p, b = rope_goto(BASE + 1, 5000, 10000000)
check(f"cash: bought the rope ({ev})", "bought" in ev)
check(f"cash: no 'need glowing key' after the shop ({[m for m in logs if 'Not walking' in m][:1]})",
      not any("Not walking" in m for m in logs))
check("cash: on with the Go to from the shop", any("Walking path: Go to 16/1095" in m for m in logs))

logs, ev, p, b = rope_goto(BASE + 2, 0, 0)
check(f"empty bank: went to the bank ({ev})", "withdraw" not in ev and any("to the bank at" in m for m in logs))
check("empty bank: says the bank gave nothing", any("the bank gave nothing" in m for m in logs))
check(f"empty bank: never walked to the shop broke ({[m for m in logs if 'couldn' in m][:1]})",
      not any("Detouring to" in m for m in logs) and not any("couldn't buy" in m for m in logs))
check(f"empty bank: says why ({[m for m in logs if 'Not walking' in m][:1]})",
      any("Not walking" in m and "no bank trip" in m for m in logs))

# a loop's end-of-lap trips: deposit at the bank, sell at the shop — and back to the loop
A, B = (1, 107), (1, 104)
for port, kind, cfg, kit, cash in ((BASE + 3, "deposit", {"auto_deposit_on": True, "deposit_at_copper": 100000}, (), 200000),
                                   (BASE + 4, "sell", {"auto_sell_on": True, "auto_sell_items": ["torch"]}, ("torch",) * 3,
                                    5000)):
    sim, s, p, logs, run = start(port, A, {"level": 55, "cash": cash, "kit": kit}, cfg=cfg)
    b, w = s.bot, s.world
    loop = path_from_route(w, A, w.route(A, B) + w.route(B, A), name="test loop")
    b.start_path(loop, loop=True)
    run(60, lambda: getattr(b, "laps", 0) >= 3)
    ev = [e[0] for e in sim.gates.events]
    want = {"deposit": "deposit", "sell": "sold"}[kind]
    check(f"{kind}: done at the counter ({ev})", want in ev)
    check(f"{kind}: back on the loop ({getattr(b, 'laps', 0)} laps, {b.path and b.path.title})",
          getattr(b, "laps", 0) >= 3 and b.path is not None and b.path.title == "test loop")
    noise = [m for m in logs if "dangerous lair" in m or "Going round the water" in m]
    check(f"{kind}: no route notes about shops / banks it didn't pick ({noise[:1]})", not noise)
    if kind == "deposit":
        check(f"deposit: the cash went in ({p.cash} on you, {p.bank} in the bank)", p.cash == 0 and p.bank > 10000000)
print("ALL PASS" if ok else "SOME FAILED", flush=True); os._exit(0 if ok else 1)
