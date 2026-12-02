"""Doors bug hunt (2026-11-30): every kind of exit on Paradigm's map that isn't a plain move, planned the way a Go to
plans it — what the walk types for each (door, lever door, key, item, ticket, toll, trap, cast, hidden passable /
searchable / opened by an action here or elsewhere, text exits, teleports, chance jumps, level / class gates).
The bug it found: 12/2169 N ('Needs 2 Actions, any order') opens with 'push button' in 12/2173 AND in 12/2174 —
both listed as action #1, so only one was kept, action_cmds() came back empty and the wall never planned. Then
that wall walked for real on the practice server with honest gates."""
import asyncio, os, sys, tempfile, threading, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_doors"))
from mudpilot import config, simserver
from mudpilot.session import Session
from mudpilot.worlddb import WorldDB
from mudpilot.megamud_files import path_from_route, STEPF
DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.char_level = 55
s = Session(st, world_path=DB); s._no_log_file = True
s.log = lambda m, *a, **k: None
b, w = s.bot, s.world


def step(room, d):
    """The first step a path through this one exit starts with."""
    ex = w.rooms[room].exits[d]
    return ex, path_from_route(w, room, [ex]).steps


# ---- one of each kind: what the walk types
ex, sp = step((14, 2004), "S")                       # (Door)
check(f"plain door: just the move ({sp[0].move}, {sp[0].pre})", sp[0].move == "S" and not sp[0].pre)
ex, sp = step((9, 6), "S")                           # 1000-door a lever here opens
check(f"lever door: 'pull lever' first ({sp[0].pre})", sp[0].pre == ["pull lever"] and sp[0].move == "S")
ex, sp = step((7, 150), "SE")                        # door whose lever is in another room
check(f"remote lever door: walks to the lever and back ({[(x.room, x.pre) for x in sp if x.pre]})",
      any("pull lever" in (x.pre or []) and x.room == (7, 152) for x in sp) and sp[-1].room == (7, 150)
      and sp[-1].move == "SE")
ex, sp = step((17, 1962), "S")                       # (Hidden/Passable)
check(f"hidden passable: the move, nothing first ({sp[0].pre})", sp[0].move == "S" and not sp[0].pre)
ex, sp = step((1, 883), "W")                         # (Hidden/Searchable)
check(f"hidden searchable: searched first ({sp[0].pre})", sp[0].pre == ["search w"])
ex, sp = step((10, 3), "N")                          # (Hidden/Needs 1 Actions) said here
check(f"hidden, opened here: the action first ({sp[0].pre})", sp[0].pre == ["say faith"])
ex, sp = step((15, 1958), "W")                       # (Text: go fissure …)
check(f"text exit: its command is the move ({sp[0].move})", sp[0].move == "go fissure")
ex, sp = step((2, 115), "@go hole")                  # a textblock teleport
check(f"teleport command: typed as the move ({sp[0].move})", sp[0].move == "go hole")
ex, sp = step((17, 3429), "N")                       # (Trap, 600 damage)
check("trap: the step disarms", sp[0].flags & STEPF["DISARM"])

# ---- what plans (can_use) for a level-55 mage, strength 75, picklocks 0
w.char = {"class": 5, "race": 1, "align": "good", "wealth": 10 ** 6, "door_power": (0, 75), "max_hp": 700}
key = w.rooms[(1, 2235)].exits["W"]                  # (Key: 341) — no pick or bash
check("a key-only door: not without the key", not w.can_use(key, level=55, have=set()))
check("…planned with it", w.can_use(key, level=55, have={341}))
item = w.rooms[(6, 86)].exits["D"]                   # (Item: 191) rope and grapple
check("an item exit: not without the item", not w.can_use(item, level=55, have=set()))
check("…planned with it", w.can_use(item, level=55, have={191}))
toll = w.rooms[(1, 1382)].exits["W"]                 # (Toll: 5)
check("a toll you can pay plans", w.can_use(toll, level=55, have=set()))
w.char = dict(w.char, wealth=1)
check("…not when you're broke", not w.can_use(toll, level=55, have=set()))
w.char = dict(w.char, wealth=10 ** 6)
lvl = w.rooms[(1, 2363)].exits["S"]                  # (Level: 0 to 3)
check("a low-level gate: not at 55", not w.can_use(lvl, level=55, have=set()))
check("…planned at 2", w.can_use(lvl, level=2, have=set()))
cls_ = w.rooms[(1, 2254)].exits["NW"]                # (Class: 4 OK, 0 NO)
check("a class gate: not for a mage", not w.can_use(cls_, level=55, have=set()))
jump = w.rooms[(8, 721)].exits["@jump east"]         # (Chance)
w._no_chance = True
check("a chance jump: kept off on a party's first try", not w.can_use(jump, level=55, have=set()))
w._no_chance = False
check("…otherwise allowed (costs more)", w.can_use(jump, level=55, have=set()) and w.exit_cost(jump) > 1)

# ---- 12/2169 N: two buttons, one in each side room
w.char = {}
ex = w.rooms[(12, 2169)].exits["N"]
check(f"both buttons are steps ({[(a.get('at'), a['cmds'][0]) for a in ex.steps_needed()]})",
      sorted(tuple(a["at"]) for a in ex.steps_needed()) == [(12, 2173), (12, 2174)])
check(f"…so it has commands and plans ({ex.action_cmds()})", ex.action_cmds() and w.can_use(ex, level=55, have=set()))
p = b.pilot
p.target, p.done, p.prog, p.pending = (12, 2175), {}, {}, None
steps = p._build((12, 2169)) or []
pushed = [x.room for x in steps if "push button" in (x.pre or [])]
check(f"the Go to pushes the button in 12/2173 and in 12/2174 ({pushed})", sorted(pushed) == [(12, 2173), (12, 2174)])
check("…then goes north from 12/2169", steps and steps[-1].room == (12, 2169) and steps[-1].move == "N")
# a one-action exit MME lists from both sides is still done once (10/42 W 'push stone', 17/248 S 'push button')
check("a step listed twice for a 1-action exit is still one step",
      len(w.rooms[(10, 42)].exits["W"].steps_needed()) == 1 and len(w.rooms[(17, 248)].exits["S"].steps_needed()) == 1)

# ---- 12/2169 N walked on the practice server with honest gates
PORT = int(os.environ.get("PORT", 2493))   # (runall.py hands each test its own)
real = WorldDB(DB)
sim = simserver.Sim(real, seed=5, mob_rate=0, start=(12, 2169), gates={"level": 55, "search_rate": 1.0})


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
st2.auto_reconnect = False; st2.auto_combat = False; st2.char_level = 55
st2.char_class, st2.char_race, st2.char_alignment = "Mage", "Human", "Good"
s2 = Session(st2, world_path=DB); s2.password = "x"; s2._no_log_file = True
s2.on_alert = lambda m: None; s2.on_no_route = lambda m: None
sent = []
_o = s2.send
s2.send = lambda c, from_bot=False: (sent.append(c), _o(c, from_bot))[1]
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
s2.state.level = 55
s2.bot.goto((12, 2175))
check("the walk starts", s2.bot.walking)
run(120, lambda: not s2.bot.walking)
pl = sim.players[-1]
check(f"arrived in 12/2175 (in {pl.room[0]}/{pl.room[1]}; status: {s2.bot.status})", pl.room == (12, 2175))
check(f"pushed both buttons ({sent.count('push button')})", sent.count("push button") >= 2)
print("ALL PASS" if ok else "SOME FAILED")
sys.stdout.flush()
os._exit(0 if ok else 1)
