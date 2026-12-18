"""Dan, 2026-12-18: "attack a monster in a dark room if it sees the party engage". In the dark the room list is
empty; a caster engages with a gesture ("Revolution clenches a fist and points a finger at scorpion crab.") and a
fighter with a hit ("Revolution slashes the barrow wight for 40 damage!") — both now put the monster on the list,
and the bot fights it. Strangers' lines, friendly looks and lit rooms don't."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Buddy"; st.auto_combat = True
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = T(); s._entered = True
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
g, b = s.state, s.bot
g.party = {"Revolution": {}, "Buddy": {}}
g.candidates = [(8, 470)]
def line(t):
    g.feed_line([(t, None)])
def mons():
    return [sh for sh, _r in (g.view.monsters if g.view else [])]
line("The room is very dark - you can't see anything")
line("Somebody clenches a fist and points a finger at tall dark-elf sentry.")
check(f"a stranger's gesture: ignored ({mons()})", not mons())
line("Revolution looks at tall dark-elf sentry.")
check(f"a member looking: ignored ({mons()})", not mons())
line("Revolution clenches a fist and points a finger at tall dark-elf sentry.")
check(f"member's spell gesture at it → on the list ({mons()})", "tall dark-elf sentry" in mons())
line("Revolution slashes the angry dark-elf sentry for 40 damage!")
check(f"member's hit → on the list ({mons()})", "angry dark-elf sentry" in mons())
line("Revolution casts lightning bolt at the dark-elf sentry for 50 damage!")
check(f"member's spell hit, damage dropped from the name ({mons()})", "dark-elf sentry" in mons())
sent.clear()
for _ in range(12):
    b.tick()
    time.sleep(0.3)
check(f"…and it fights ({sent[:8]})", any("sentry" in c for c in sent))
# a lit room: the gesture adds nothing (the room list is the truth there)
from mudpilot.gamestate import RoomView
g.view = RoomView("Somewhere", {"n"}, t=time.time())
line("Revolution clenches a fist and points a finger at tall dark-elf sentry.")
check(f"lit room: not added ({mons()})", not mons())
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
