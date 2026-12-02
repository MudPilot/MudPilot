"""Pyramid sim (2026-12-01): the practice server plays MME's pyramid timer — spell 685 'timer' (80 rounds) cast going
up from 12/1239, its end-cast 686 throws you down a level-1 pit into the Scorched Cavern (12/1239/1255/1263/1278),
and 687 (cast by the fire sphinx's answer and by every level-2 room's spell 692) takes it off you. Plus: a room's own
'say <word>' command (Small Pyramid 12/1188 'say gazmuldduhaz') isn't swallowed as chat, and a relog keeps what you
carry and your timers. The bot side: hurrying() lets go on level 2 (the timer's gone there)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import simserver, board_fixes
from mudpilot.worlddb import WorldDB
ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n, flush=True)


w = WorldDB(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mudpilot", "bundled", "Paradigm.db"))
board_fixes.apply(w, "paradigm")
sim = simserver.Sim(w, seed=3, mob_rate=0, start=(12, 1239), gates={"abil": {134: 9}, "round_secs": 0.01})
g = sim.gates
p = simserver.Player(w, (12, 1239)); g.setup(p); p.name = "Tester"; sim.players.append(p)

# ---- 1. up from the firepit: the timer starts, says so, and throws you out when it runs out on level 1
out = []
check("12/1239 U crossed", g.cross(p, w.room((12, 1239)).exits["U"], out) and tuple(p.room) == (12, 1800))
check(f"'time is running out' shown ({out[:1]})", any("time is running out" in x for x in out))
check(f"timer set ({p.timers})", 685 in p.timers)
time.sleep(0.9)
out = g.tick(p)
check(f"thrown out into the Scorched Cavern ({p.room})", tuple(p.room) in {(12, 1239), (12, 1255), (12, 1263), (12, 1278)})
check("…and the new room is shown", out and "Scorched Cavern" in out[-1])
check("timer gone", 685 not in p.timers)

# ---- 2. level 2 takes the timer off (its room spell 692 casts 687)
g.cross(p, w.room((12, 1239)).exits["U"], [])
out = []
p.room = (12, 1921); g.arrive(p, out)
check(f"on level 2: no timer ({p.timers})", 685 not in p.timers)
time.sleep(0.9)
check("…so no throw-out later", not g.tick(p) and tuple(p.room) == (12, 1921))

# ---- 3. 'say gazmuldduhaz' in 12/1188 is the room's command (opens N), not chat
p.room = (12, 1188)
check("'say gazmuldduhaz' is a room word here", sim._room_word(p, "say gazmuldduhaz"))
check("…plain 'say hello' is still chat", not sim._room_word(p, "say hello")
      and sim.party_cmd(p, "say hello", "say hello", ["say", "hello"]) == ['You say "hello"'])
check("party_cmd leaves 'say gazmuldduhaz' alone", sim.party_cmd(p, "say gazmuldduhaz", "say gazmuldduhaz",
                                                                ["say", "gazmuldduhaz"]) is None)
check("the room command opens 12/1188 N", g.room_command(p, "say gazmuldduhaz", []) and g.is_open((12, 1188), "N"))

# ---- 4. a relog keeps the kit and the timer
p.items[1175] = 1
p.timers[685] = (time.time() + 99, 686)
sim.logged_off(p)
check("kept on logging off", sim.kept.get("Tester", {}).get("items", {}).get(1175) == 1
      and 685 in sim.kept["Tester"]["timers"])

# ---- 5. the bot: a room block it can't name ('?') isn't "out of the pyramid" — the timer stays on
from types import SimpleNamespace as NS
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
b = s.bot
b._hurry = {"until": time.time() + 1200, "area": "great pyramid", "up_from": None, "ups": 0, "seen": True}
b.st.view = NS(name="Great Pyramid")
check("hurrying in the pyramid", b.hurrying())
b.st.view = NS(name="?")
check("an unnamed room block ('?') doesn't end it", b.hurrying())
b.st.view = NS(name="(dark)")
check("…nor a dark room", b.hurrying())
b.st.view = NS(name="Scorched Cavern")
check("out in the Scorched Cavern: over", not b.hurrying())

# ---- 6. a quest-flag question left from the start of a party trip never restarts an old walk after a stop
from mudpilot.megamud_files import path_from_route
wb = s.world
old = path_from_route(wb, (1, 1), wb.route((1, 1), (1, 20)), name="Go to 1/20 old")
b.partyflags.asking = {"mp": old, "loop": False, "target": (1, 20), "ids": [134], "t": time.time() - 60, "ans": {},
                       "q": {"Revolution": {134}}}
b.stop("Stopped by Revolution (@stop)")
check("a stop forgets the flag question", b.partyflags.asking is None)
started = []
b.start_path = lambda *k, **kw: started.append(k)
check("…so its tick starts nothing", not b.partyflags.tick() and not started)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
