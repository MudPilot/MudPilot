"""Lost mid-walk (bug hunt 2026-11-29, Dan: "getting stuck out in the middle of nowhere"). On a board without 'pro'
(stock MajorMUD), a room shown that the tracker can't pin down to one of its look-alikes stood the Go to still,
pressing Enter, until "Stopped: couldn't tell where we are for 60s". Now the Go to plans on from the most likely
look-alike and lets the next room it walks into tell them apart. Also: a dark stretch walked by dead reckoning with no
'pro' to ask."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
from mudpilot.worlddb import DIRS, DIR_WORDS, norm_dir
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROMPT = "[HP=684/MA=473]:"
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_level = 47
st.auto_spells = st.auto_bless = st.auto_rest = st.auto_heal = False
st.check_needed_items = False; st.stop_before_boss = False; st.danger_check = False
st.locate_cmd = ""                    # a stock board: no 'pro'
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
from mudpilot.automation import Automation as _A
_A.DEFAULT_PROMPT_AREAS = (); _A.DEFAULT_PROMPT_MAP_AREAS = ()
b, w, g = s.bot, s.world, s.state
q = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): q.append(x)
    def close(self): self.connected = False
s.telnet = Tel(); s._entered = True
feed = lambda *ls: [s._line([(l, Style())]) for l in ls]
logs = []
_l = s.log
s.log = lambda m, *a, **k: (logs.append(m), _l(m, *a, **k))[1]


class Real:
    def __init__(self, k):
        self.k, self.slips, self.log, self.dark = k, {}, [], set()

    def show(self, k=None):
        k = k or self.k
        r = w.room(k)
        ex = [d for d, e in r.exits.items() if d in DIRS and e.visible]
        exits = "Obvious exits: " + (", ".join(DIR_WORDS[d].lower() for d in ex) or "none")
        if k in self.dark:
            return [PROMPT + "The room is very dark - you can't see anything", exits]
        return [PROMPT + r.name, exits]

    def handle(self, c):
        low = c.strip().lower()
        r = w.room(self.k)
        self.log.append((self.k, low))
        if low in ("", "l", "look"):
            return self.show()
        d = norm_dir(low) if low and len(low.split()) == 1 else None
        if d:
            slip = self.slips.pop((self.k, d), None)
            if slip:
                self.k = slip
                return self.show()
            e = r.exits.get(d)
            if e and e.to in w.rooms and e.visible:
                self.k = e.to
                return self.show()
            return ["There is no exit in that direction!"]
        if low.startswith(("@", "/", "invite ", ".", "par")):
            return []
        return ["Huh?"]


def setup(start):
    real = Real(start)
    b.stop("reset"); b.resume = None
    g.candidates = [start]
    feed(*real.show())
    g.candidates = [start]
    g.pending.clear()
    logs.clear()
    return real


def run(real, until, secs=30):
    end = time.time() + secs
    while time.time() < end:
        for k in list(b._cool):
            b._cool[k] = (time.time() if k in ("par", "stat", "spells", "abil") else 0)
        g.in_combat = False
        b.tick()
        while q:
            c = q.pop(0)
            feed(*real.handle(c), PROMPT)
        if until():
            return True
        time.sleep(0.005)
    return False


# ------------------------------------------------- 1. a room shown out of the blue: one of two Estwall Streets
# Go to 1/6 from 1/102 (E, E, N, N, N, N). The first E lands in 1/100 instead (dragged, a missed screen): the tracker
# has 1/3 and 1/100 — both 'Estwall Street' N/S, both two rooms from 1/101 — and no 'pro' to tell them apart.
S0, T0 = (1, 102), (1, 6)
real = setup(S0)
real.slips[((1, 101), "E")] = (1, 100)
check("Go to 1/6 starts", b.goto(T0) and b.pilot.on())
seen = []
arrived = run(real, lambda: (seen.append(tuple(g.candidates)) if len(g.candidates) > 1 else None) or not b.walking,
              secs=25)
check(f"the tracker couldn't tell 1/3 from 1/100 ({set(seen)})", ((1, 3), (1, 100)) in seen)
check(f"…no 'couldn't tell where we are' stop ({[l for l in logs if 'Stopped' in l]})",
      not any("couldn't tell where we are" in l for l in logs))
check(f"…plans on from the likelier one and arrives ({real.k}, {b.status})", arrived and real.k == T0 and g.room == T0)
check(f"…from 1/3, the one on the way, and said so ({[l for l in logs if 'most likely' in l]})",
      any("most likely, 1/3;" in l for l in logs))

# ------------------------------------------------- 2. the guess is the target: don't call it arrived
# Go to 1/3 from 1/102: dropped into 1/100 — one of the two is the target itself. Never "Arrived" in 1/100.
real = setup(S0)
real.slips[((1, 101), "E")] = (1, 100)
b.goto((1, 3))
arrived = run(real, lambda: not b.walking, secs=25)
check(f"Go to 1/3: arrives in 1/3, not in its look-alike 1/100 ({real.k}, {b.status})", arrived and real.k == (1, 3))

# ------------------------------------------------- 3. a dark stretch, no 'pro': walked by dead reckoning
r0 = w.route(S0, T0, level=47)
real = setup(S0)
real.dark = {e.to for e in r0[1:5]}           # 1/1, 1/3, 1/4, 1/5 dark
for k_ in real.dark:                          # …dark on the map too: a lit room gone dark holds the walk (12-13)
    w.room(k_).light = -200
b.goto(T0)
arrived = run(real, lambda: not b.walking, secs=25)
check(f"dark stretch: arrives ({real.k}, {b.status})", arrived and real.k == T0)
check(f"…without stopping ({[l for l in logs if 'Stopped' in l]})", not any("Stopped" in l for l in logs))

# ------------------------------------------------- 5. dragged somewhere else in the dark: the exits give it away
# The same drop into 1/100, but 1/1 … 1/6 and 1/100 are dark. Dead reckoning says 1/1 (N, S, E, W) but the dark room
# shows only north and south: not 1/1. It mustn't walk on a room behind and call 1/5 "Arrived" at 1/6.
real = setup(S0)
real.dark = {(1, 1), (1, 3), (1, 4), (1, 5), (1, 6), (1, 100), (1, 99)}
for k_ in real.dark:                          # dark on the map (a lit room gone dark holds the walk, 12-13)
    w.room(k_).light = -200
real.slips[((1, 101), "E")] = (1, 100)
b.goto(T0)
arrived = run(real, lambda: not b.walking, secs=25)
check(f"dark drop: never 'Arrived' anywhere but 1/6 ({real.k}, {b.status})", not arrived or real.k == T0)
check(f"…and gets there ({real.k}, {b.status})", arrived and real.k == T0)

# ------------------------------------------------- 4. a move that fails from the guess rules it out
pl = b.pilot
pl.target, pl.trusted, pl._guess = (1, 6), (1, 101), None
two = [(1, 3), (1, 100)]
check(f"guess: 1/3 first ({pl._likeliest(two)})", pl._likeliest(two) == (1, 3))
g.move_failed += 1
check(f"…its step failed: 1/100 next ({pl._likeliest(two)})", pl._likeliest(two) == (1, 100))
pl.target = (1, 100)
check(f"…never the target, nothing left: no guess ({pl._likeliest(two)})", pl._likeliest(two) is None)
check("more than 12 look-alikes: no guess", pl._likeliest([(1, n) for n in range(200, 215)]) is None)

print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
