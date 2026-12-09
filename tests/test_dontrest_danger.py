"""Dan's report, 2026-12-08 (Stock, CaveWorm loop 1/866 <-> 1/865): the step out of 1/865 is marked don't-rest
(DONTREST, 0004). 'Danger ahead — resting to 87% HP first' held the walk in 1/865 while should_rest refused to sit
down there: he stood 1-4 minutes a lap waiting on natural regen. And after a fight in the lair 1/866 he walked out to
'rest in a quieter room' — that same don't-rest room. Now: the danger hold doesn't wait in a don't-rest room, and a
don't-rest room isn't picked as the quieter room to rest in (he rests in the lair instead)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import MPath, Step
st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"
s = Session(st); s._no_log_file = True
sent, logs = [], []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = T(); s._entered = True
s.log = lambda m, *a, **k: logs.append(m)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b, g = s.bot, s.state
b.send = lambda c, *a, **k: sent.append(c)
b.log = lambda m, *a, **k: logs.append(m)
st.auto_rest, st.rest_cmd, st.use_meditate = True, "rest", False
st.rest_below_hp, st.rest_until_hp, st.rest_below_ma, st.rest_until_ma = 85, 85, 0, 0
st.safe_rest_steps, st.danger_check = 3, True
st.smart_rest = st.auto_regen_gear = st.rest_on_tick = st.rest_on_tick_walk = False

class R:
    def __init__(self, lair): self.lair = lair; self.exits = {}; self.light = 0
LAIR, QUIET = (1, 866), (1, 865)
rooms = {LAIR: R("(Max 1): 1,2"), QUIET: R("")}
s.world.room = lambda k: rooms.get(tuple(k)) if k else None

def mk(flag2):
    a = Step("01E00010", 0, "e"); a.room, a.dest = LAIR, QUIET
    c = Step("01E01040", flag2, "w"); c.room, c.dest = QUIET, LAIR
    mp = MPath("CaveWorm", "Dan", "01E00010", "01E00010", steps=[a, c], resolved=True)
    return mp

def walk(mp, idx, room):
    b.path, b.loop, b.walking, b.idx = mp, True, True, idx
    g.set_room(room); g.pending.clear(); g.in_combat = False; g.resting = False
    b._danger_hp, b._fled, b._rest_begun = 0, False, False
    b._cool.clear()

g.max_hp, g.max_ma, g.ma = 64, 14, 14
s.danger.needed_pct = lambda dest: (87, {"observed": True, "count": 1, "mob": "carrion beast", "dpr": 0, "dmg": 22})

# 1. danger hold in the don't-rest room: walk on, don't stand there
walk(mk(0x4), 1, QUIET); g.hp = 41
check("don't-rest room: rest barred", b._rest_barred())
check("…no danger hold (it wouldn't sit down here anyway)", not b._danger_ahead(b.path.steps[1], []))
check("…and should_rest doesn't sit down", not b.should_rest([], False))

# same room, step not flagged: the danger hold still rests first
walk(mk(0), 1, QUIET); g.hp = 41
check("normal room: not barred", not b._rest_barred())
check("…danger hold rests first", b._danger_ahead(b.path.steps[1], []))
sent.clear()
check("…and sits down", b.should_rest([], False) and "rest" in sent)

# 2. hurt in the lair: the next room is don't-rest, so rest here instead of walking out to it
walk(mk(0x4), 0, LAIR); g.hp = 50                  # 78% (under 85, over the 'too hurt to walk' 60)
check("lair, next room don't-rest: not 'resting in a quieter room'", not b._rest_elsewhere([]))
sent.clear()
check("…rests right here", b.should_rest([], False) and "rest" in sent)
walk(mk(0), 0, LAIR); g.hp = 50
check("lair, next room fine to rest in: walks on to it", b._rest_elsewhere([]))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
