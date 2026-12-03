"""0.8.227.25 Sneak by (Dan, 2026-12-02: "a way to conveniently turn off combat for 100 rooms. Or a way to only attack
if the character can't sneak by, sneak breaks, or see hidden monsters will break sneak"). Toolbar switch: sneak every
step and walk past monsters for N rooms; fight when not sneaking, when one sees hidden (MME 57), or when hit."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
b, g = s.bot, s.state
logs = []
_log = b.log
b.log = lambda m, *a, **k: (logs.append(m), _log(m, *a, **k))

orc = ("orc", {"name": "orc", "abils": {}, "exp": 100})
seer = ("cave bear", {"name": "cave bear", "abils": {57: 0}, "exp": 100})
seer_str = ("goblin", {"name": "goblin", "abils": {"57": 0}, "exp": 100})

check("off: nothing filtered", b._sneak_by_filter([orc], False) == [orc])
st.sneak_by = True; st.sneak_by_rooms = 3
b.walking = True
g.candidates = [(1, 1)]
b._sneak_by_count()
check(f"on: counts {st.sneak_by_rooms} rooms", b._sneak_by_left == 3)
g.sneaking = True
check("sneaking: walks past an orc", b._sneak_by_filter([orc], False) == [])
check("…logged", any("sneaking past orc" in m for m in logs))
check("hit: fights", b._sneak_by_filter([orc], True) == [orc])
check("a monster that sees hidden: fights the room", b._sneak_by_filter([orc, seer], False) == [orc, seer])
check("…SeeHidden as a string key too", b._sneak_by_filter([seer_str], False) == [seer_str])
g.sneaking = False
check("sneak broke: fights", b._sneak_by_filter([orc], False) == [orc])
g.sneaking = True
b.walking = False
check("not walking (resting, following): fights as usual", b._sneak_by_filter([orc], False) == [orc])
b.walking = True

for i, room in enumerate([(1, 2), (1, 3)]):
    g.candidates = [room]; b._sneak_by_count()
check(f"two rooms on: 1 left ({b._sneak_by_left})", b._sneak_by_left == 1 and st.sneak_by)
g.candidates = [(1, 3)]; b._sneak_by_count()
check("same room doesn't count", b._sneak_by_left == 1)
g.candidates = [(1, 4)]; b._sneak_by_count()
check("third room: switches itself off", not st.sneak_by and b._sneak_by_left is None)
check("…and says so", any("rooms done" in m for m in logs))
check("off again: fights", b._sneak_by_filter([orc], False) == [orc])

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
