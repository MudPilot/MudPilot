"""Dan, 12-23: read the board's 'sys map' to tell look-alike rooms apart (tried once a board, remembered), and a solo
Go to keeps off chance jumps when there's a sensible way round (Tank: the slavers' rooftops to Crimson Fortress)."""
import os, sys, time, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DEFAULT_BOARD", "Main")
HERE = os.path.dirname(os.path.abspath(__file__))
from mudpilot import sysmap, config
from mudpilot.worlddb import WorldDB
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

w = WorldDB(os.path.join(HERE, "..", "mudpilot", "bundled", "Stock.db"))
raw = open(os.path.join(HERE, "data_sysmap_omni.txt"), encoding="utf-8", newline="").read()
block = raw.split("sys map")[1].split("[HP=")[0]
lines = [l.replace("\r", "") for l in block.split("\n")][1:]
seen = sysmap.parse(lines)
check(f"parsed: 19 rooms, 18 links ({len(seen['nodes'])}, {len(seen['edges'])})",
      len(seen["nodes"]) == 19 and len(seen["edges"]) == 18)
same = w.by_name["ancient ruin"]
check(f"'Ancient Ruin' is one of {len(same)} look-alikes", len(same) > 10)
check("the map picks 3/585 out of them", sysmap.match(w, seen, same) == (3, 585))
check("and out of the whole map", sysmap.match(w, seen, list(w.rooms)) == (3, 585))
check("a map that fits nothing: no guess", sysmap.match(w, sysmap.parse(["X--*--*--*--*"]), same) is None)

# the reader in a session: lines in, room out; 'Huh?' remembered per board
from mudpilot.session import Session
from mudpilot.ansi import Style
st = config.Settings(); st.save = lambda *a, **k: None; st.my_name = "Tank"
d = tempfile.mkdtemp()
s = Session(st); s._no_log_file = True
s.world = w; s.state.world = w
sm = s.sysmap
sm._file = lambda: os.path.join(d, "sysmap.json")
sent, logs = [], []
s.send = lambda x, *a, **k: sent.append(x)
s.log = lambda m, *a, **k: logs.append(m)
s.state.candidates = list(same)
got = []
check("asks while not known", sm.ask(got.append) and sent[-1] == "sys map")
for ln in lines + ["[HP=260/MA=370]:"]:
    sm.feed(ln)
check(f"answer: 3/585 ({got})", got == [(3, 585)])
check("remembered: the board has it", sm.known() is True)
sm._last = 0
got2 = []
sm.ask(got2.append); sm.feed("Huh?")
check("'Huh?': remembered as not there", sm.known() is False and got2 == [None])
sm._last = 0
check("not asked again on that board", not sm.ask(lambda k: None))
os.remove(os.path.join(d, "sysmap.json"))

# finding out where we are uses it first
from mudpilot.gamestate import RoomView
b, g = s.bot, s.state
g.view = RoomView("Ancient Ruin", {"N", "S", "E", "W"}, [], [], [], time.time())
g.candidates = list(same)
replans = []
b.replan = lambda *a, **k: replans.append(a)
b.walking = False
sm._last = 0
check("feelout starts", b.feelout.start((3, 562)))
b.feelout.tick()
check("it asked for the map first", sent[-1] == "sys map")
for ln in lines + ["[HP=260/MA=370]:"]:
    sm.feed(ln)
b.feelout.tick()
check(f"room fixed from the map, Go to carries on ({g.room}, {replans})", g.room == (3, 585) and replans
      and replans[0][0] == (3, 562))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
