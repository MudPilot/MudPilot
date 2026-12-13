"""Multi Go to (Dan, 12-13): stops walked in order, commands typed at each; a command with 'wait for' text is sent
again until the text shows (peruse a book that doesn't always work), and the trip stops if it never does. Your Stop
ends it. The list is kept per board."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, multigoto
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def __init__(self): self.sent = []
    def send_line(self, x): self.sent.append(x)
    def close(self): pass
st = config.Settings(); st.save = lambda: None; st.my_name = "Leader"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet = Tel(); s._entered = True
b, g, mg = s.bot, s.state, s.multigoto
sent = s.telnet.sent
alerts = []
s.on_alert = lambda m, *a, **k: alerts.append(m)
multigoto.SETTLE_SECS = 0
multigoto.START_GRACE = 0

goes = []
def fake_goto(room, *a, **k):
    goes.append(tuple(room)); b.walking = True; return True
b.goto = fake_goto
b.goto_outside = lambda room, ask=None: goes.append(("out", tuple(room))) or setattr(b, "walking", True) or True
b.outside_of = lambda room: (room[0], room[1] - 1)

def arrive(room):
    g.candidates = [tuple(room)]
    b.walking = False

def tick(n=1):
    for _ in range(n):
        mg.tick()

# the list, kept on disk per board
mg.load(); mg.stops = []
mg.add((9, 1431), "Necromancer")
mg.add((9, 1425), "Morukai")
mg.add((9, 1427), "Lake of Fire", outside=False)
mg.stops[1]["cmds"] = [{"cmd": "ask morukai information", "wait": "basalt key", "tries": 3},
                       {"cmd": "i", "wait": "", "tries": 1}]
mg.stops[2]["cmds"] = [{"cmd": "throw egg", "wait": "", "tries": 1}]
mg.save()
mg2 = multigoto.MultiGoto(s)
check("the list is saved and read back", [x["name"] for x in mg2.load()] == ["Necromancer", "Morukai", "Lake of Fire"]
      and mg2.stops[1]["cmds"][0]["wait"] == "basalt key")

g.candidates = [(1, 1813)]
check("starts", mg.start() == "" and mg.running())
tick()
check(f"stop 1: Go to the necromancer ({goes})", goes == [(9, 1431)] and mg.run["phase"] == "walking")
tick()
check("…walking: waits", mg.run["i"] == 0)
arrive((9, 1431)); tick()
check("arrived: settles", mg.run["phase"] == "settle")
tick(3)
check(f"no commands there: on to Morukai ({goes})", goes[-1] == (9, 1425))
arrive((9, 1425)); tick(3)
check(f"at Morukai: asks ({sent[-1:]})", sent[-1:] == ["ask morukai information"])
mg.feed_line("ask morukai information")            # our own echo doesn't count
mg.run["sent"] -= multigoto.WAIT_SECS + 1
tick()
check(f"no 'basalt key' in 8 s: asked again ({sent.count('ask morukai information')})",
      sent.count("ask morukai information") == 2)
mg.feed_line("Morukai gives you a basalt key.")
tick()
check("saw it: next command", mg.run["c"] == 1)
tick()
check(f"…'i' sent ({sent[-1:]})", sent[-1:] == ["i"])
mg.run["sent"] -= multigoto.GAP_SECS + 0.1
tick(3)
check(f"on to the Lake of Fire ({goes})", goes[-1] == (9, 1427))
arrive((9, 1427)); tick(3)
check(f"throws the egg ({sent[-1:]})", sent[-1:] == ["throw egg"])
mg.run["sent"] -= multigoto.GAP_SECS + 0.1
tick(3)
check(f"all stops done ({alerts[-1:]})", not mg.running() and alerts and "done" in alerts[-1])

# 'Repeat when done': back to the first stop, round 2
mg.repeat = True
mg.stops = [{"room": [9, 1431], "name": "Necromancer", "outside": False, "cmds": []},
            {"room": [9, 1425], "name": "Morukai", "outside": False, "cmds": []}]
goes.clear(); g.candidates = [(1, 1813)]
mg.start(); tick()
arrive((9, 1431)); tick(3)
arrive((9, 1425)); tick(4)
check(f"repeat: round 2 starts at the first stop ({goes}, {mg.run})",
      mg.running() and mg.run["i"] == 0 and mg.run["lap"] == 2 and "round 2" in mg.status_text())
mg.save(); mg3 = multigoto.MultiGoto(s)
check("repeat is saved with the list", mg3.load() and mg3.repeat)
b.stop("Stopped by you")
check("…and Stop still ends it", not mg.running())
mg.repeat = False

# 'Back to my loop when done': the loop running when it started is walked again after the last stop
from types import SimpleNamespace as NS
loopmp = NS(title="Tidepool", resolved=True, steps=[NS(room=(1, 100))])
b.walking, b.loop, b.path = True, True, loopmp
mg.back_loop = True
mg.stops = [{"room": [9, 1431], "name": "Necromancer", "outside": False, "cmds": []}]
backs, starts = [], []
b.goto_bg = lambda room, then=None, done=None, **k: backs.append((tuple(room), then))
b.start_path = lambda mp, loop=False, **k: starts.append((mp, loop))
g.candidates = [(1, 1813)]
mg.start(); b.walking = False; tick()
arrive((9, 1431)); tick(4)
check(f"back to the loop: Go to its start, then the loop ({backs})", backs == [((1, 100), loopmp)] and not mg.running())
mg.back_loop = False

# a command that never works: stops after its tries, saying so
mg.stops = [{"room": [9, 1425], "name": "Morukai", "outside": False,
             "cmds": [{"cmd": "peruse red book", "wait": "you learn", "tries": 2}]}]
arrive((9, 1425)); mg.start(); tick(3)
check("already there: commands straight away", sent[-1] == "peruse red book")
for _ in range(3):
    if mg.running():
        mg.run["sent"] -= multigoto.WAIT_SECS + 1
        tick()
check(f"never saw it after 2 tries: stopped and said why ({alerts[-1:]})",
      not mg.running() and "never got 'you learn'" in alerts[-1] and sent.count("peruse red book") == 2)

# combat holds the commands
mg.stops[0]["cmds"][0]["tries"] = 5
mg.start(); tick()
g.in_combat = True; n0 = len(sent); tick(3)
check("in a fight: commands wait", len(sent) == n0)
g.in_combat = False

# your Stop ends it
b.stop("Stopped by you")
check("your Stop ends the trip", not mg.running())

# 'outside' stop: walks next door
goes.clear()
mg.stops = [{"room": [9, 1431], "name": "Necromancer", "outside": True, "cmds": []}]
g.candidates = [(1, 1813)]
mg.start(); tick()
check(f"'stop next door' uses Go to outside ({goes})", goes == [("out", (9, 1431))])
arrive((9, 1430)); tick(4)
check("…arrives next door and finishes", not mg.running())

# a leg that stops short: the trip stops (not stuck forever)
goes.clear()
mg.stops = [{"room": [9, 1431], "name": "Necromancer", "outside": False, "cmds": []},
            {"room": [9, 1425], "name": "Morukai", "outside": False, "cmds": []}]
g.candidates = [(1, 1813)]
mg.start(); tick()
b.walking = False; g.candidates = [(3, 1)]
tick()
mg.run["idle"] -= multigoto.STALL_SECS + 1
tick()
check(f"stopped short of a stop: trip ends, saying so ({alerts[-1:]})",
      not mg.running() and "stopped short" in alerts[-1])
# no route: says why
b.goto = lambda room, *a, **k: setattr(b, "no_route_msg", "no walkable route") or False
mg.start(); tick()
check(f"no route: stops with the reason ({alerts[-1:]})", not mg.running() and "no walkable route" in alerts[-1])
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
