"""Dan, 12-17: Buddy walked Gnaj's pitch-black tunnels with no light. Gnaj zombies hit him ("big gnaj zombie fires a
blast of energy at you for 24 damage!" — no capital, so it wasn't read as a monster at all) and he took the next step
anyway; they followed and piled up until he hung up at 16%. Now: an attack or a monster walking in while we're in the
dark holds the walk until it's been quiet a few seconds, and the lowercase spell line puts the monster on the list."""
import os, sys, time, queue
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
try:
    sys.stdout.reconfigure(errors="replace")
except Exception:
    pass
T = [time.time()]
time.time = lambda: T[0]
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView

ok = True
def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n, flush=True)

st = config.Settings(); st.save = lambda: None; st.my_name = "Buddy"
st.auto_combat = True; st.auto_spells = False; st.auto_rest = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
class Tel:
    connected = True
    events = queue.Queue()
    def send_line(self, x): sent.append(x)
    def send_raw(self, x): pass
    def close(self): pass
s.telnet = Tel(); s._entered = True
s.bot.log = lambda m, *a, **k: None
g, b = s.state, s.bot
g.max_hp = g.hp = 936; g.level = 50

def rx(txt, secs=0.3):
    s.telnet.events.put(("data", txt))
    end = T[0] + secs
    while T[0] < end:
        T[0] += 0.05
        s.poll()

def names():
    return [sh for sh, _r in (g.view.monsters if g.view else [])]

g.candidates = [(15, 1405)]
g.view = RoomView("(dark)", None, [], [], [], T[0])
check("dark and quiet: walk not held", not b._dark_threat_hold(g.view, T[0]))
rx("[HP=851/MA=50]:big gnaj zombie fires a blast of energy at you for 24 damage!\r\n[HP=827/MA=50]:")
check(f"lowercase spell line: big gnaj zombie on the dark room's list ({names()})", "big gnaj zombie" in names())
check("…and the walk holds to fight it", b._dark_threat_hold(g.view, T[0]))
T[0] += 6
check("quiet for 6 s: walks on", not b._dark_threat_hold(g.view, T[0]))

g.candidates = [(15, 1432)]
g.view = RoomView("(dark)", None, [], [], [], T[0])
g.pending.append(("move", "E"))
rx("A big gnaj golem stomps in from the east!\r\n")
check("a monster walking in while we step, in the dark: holds", b._dark_threat_hold(g.view, T[0]))
g.pending.clear()
T[0] += 6
rx("The big gnaj golem swings at you with its arm!\r\n")
check(f"its swing: on the list ({names()}) and held", "big gnaj golem" in names() and
      b._dark_threat_hold(g.view, T[0]))
for _ in range(25):                                   # something we can't name keeps at us: not for ever
    T[0] += 2
    rx("The big gnaj golem swings at you with its arm!\r\n", 0.05)
check("…at most ~40 s in one dark room", not b._dark_threat_hold(g.view, T[0]))

# Dan, 12-17: three walked in as he stepped into a dark room — none swung, he stepped on
g.candidates = [(15, 1432)]
g.view = RoomView("(dark)", None, [], [], [], T[0])
T[0] += 60
b._dark_threat = None
g.pending.append(("move", "NE"))
rx("[HP=890/MA=134]:A large ghoul lopes into the room from the northeast!\r\n"
   "[HP=890/MA=134]:A small undead priest strides in from nowhere.\r\n"
   "[HP=890/MA=134]:A shade materializes in the room.\r\n"
   "[HP=890/MA=134]:The room is very dark - you can't see anything\r\n[HP=890/MA=134]:", 0.5)
check(f"arrivals while stepping into the dark: on the new room's list ({names()})",
      {"large ghoul", "shade"} <= set(names()))
check("…and the walk holds", b._dark_threat_hold(g.view, T[0]))

g.candidates = [(1, 1)]
g.view = RoomView("Town Square", {"N"}, [], [], [], T[0])
g.mon_threat_at = T[0]
check("lit room: not this hold (the fight logic sees the monster)", not b._dark_threat_hold(g.view, T[0]))
rx("Lexia walks into the room from the north.\r\n")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
