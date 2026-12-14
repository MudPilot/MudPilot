"""Player report 12-13: sneaking by on a Go to, the last step walked out of a room with a tunnel horror, and
'bs tunnel horror' went out before the next room came in ("Your command had no effect."). The hold after a move was
3 s and needed the move still listed as pending. Now: no fight starts from the room display we just walked out of
until the next room shows (8 s at most — a refused move shows no room)."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
T = [time.time()]
time.time = lambda: T[0]
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
b, g = s.bot, s.state
b.log = lambda m, *a, **k: None
st.auto_combat = True; st.attack_cmd = "a {target}"; st.auto_spells = False
st.char_level = 50; g.level = 50; g.max_hp = g.hp = 617
ATK = ("bs", "a", "attack", "backstab", "k", "kill")


def feed(*ls):
    for ln in ls:
        s._line([(ln, Style())])


def tick(secs, step=0.25):
    end = T[0] + secs
    while T[0] < end:
        T[0] += step
        b.tick()


def room(*mobs):
    feed("[HP=617/MA=225]:", "Undermountain Caverns", *([f"Also here: {', '.join(mobs)}."] if mobs else []),
         "Obvious exits: north, south, west, northeast", "[HP=617/MA=225]:")


def attacks():
    return [c for c in sent if c and c.split()[0] in ATK]


# control: standing in the horror's room, it's attacked
room("tunnel horror")
check("in the horror's room: not stale", not g.stale_view())
tick(2)
check(f"control: a monster in our room is attacked ({attacks()})", attacks())
feed("*Combat Off*")
# walked out (the move's answer slow, the pending list cleared by something else)
room("tunnel horror")
sent.clear()
g.note_command("sw"); g.pending.clear()
check("move sent, no room yet: stale", g.stale_view())
tick(5)
check(f"no attack on the room we walked out of, 5 s on ({attacks()})", not attacks())
check("…but not forever (a refused move shows no room)", not g.stale_view(T[0] + 9))
feed("Sneaking...")
room()
check("the next room came in: not stale", not g.stale_view())
tick(2)
check(f"…and nothing attacked there ({attacks()})", not attacks())
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
