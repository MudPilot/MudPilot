"""Bug hunt 2026-12-06 (merged_review): the 20 patches merged that morning, read together.
1. dark_rooms keeps the monsters of our dark room when we look again there (Enter mid-fight) — but it kept them for
   ANY dark display that wasn't a move we typed, so a room display nobody asked for (teleported / summoned / a fear
   run into the next dark room) or a follow banner with no direction carried the old room's monsters into the new
   one, and every look after kept them.
2. None / empty inputs through the new helpers of the merged patches don't raise (errands._near_lairs,
   shoptrips._within, bosshunt._room_for, bosses.on_exp, extras._owed_ok, remote.c_where, abil_off)."""
import os, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Buddy"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.send = lambda c, *a, **k: None
g = s.state

def rx(data):
    for segs in s.ansi.feed(data):
        s._line(segs)
    g.feed_partial(s.ansi.partial_text())

E = "\u001b"
P = "[HP=45/MA=10]:"
DARK = f"\r\nThe room is very dark - you can't see anything\r\n{E}[0;32mObvious exits: up{E}[0m\r\n" + P
HIT = "\r\nThe angry dark-elf sentry swings at you with their falchion!\r\n" + P

def mons():
    return [w for w, _r in g.view.monsters]

# 1. fighting the unseen sentry in a dark room, then carried off into another dark room (no command of ours)
g.pending.clear()
g.party = {"Revolution": {}, "Buddy": {}}
g.candidates = [(8, 470)]
g.note_command("")
rx(DARK)
rx(HIT)
check(f"setup: unseen attacker on the list ({mons()})", any("sentry" in w for w in mons()))
g.note_command("")
rx(DARK)
check(f"our own look in the same dark room keeps it ({mons()})", any("sentry" in w for w in mons()))
g.pending.clear()
rx(DARK)                                   # a room display nobody asked for: we were moved
check(f"a dark room we were carried into doesn't inherit it ({mons()})", not any("sentry" in w for w in mons()))
g.note_command("")
rx(DARK)
check(f"...nor at the look after ({mons()})", not any("sentry" in w for w in mons()))

# 1b. a follower dragged into the next dark room by a follow banner with no direction (a 'look' entry, but we moved)
g.pending.clear()
g.candidates = [(8, 470)]
g.note_command("")
rx(DARK)
rx(HIT)
rx("\r\n-- Following your Party leader --\r\n")
rx(DARK)
check(f"follow banner into another dark room: not inherited ({mons()})", not any("sentry" in w for w in mons()))

# 2. None / empty inputs
b = s.bot
def safe(name, fn):
    try:
        fn()
        check(name, True)
    except Exception:
        traceback.print_exc()
        check(name, False)
g.candidates = []
safe("errands._near_lairs from nowhere", lambda: b.errands._near_lairs([(1, 2), (1, 3)], (1, 1), None, 5))
safe("errands._near_lairs, 30 rooms", lambda: b.errands._near_lairs([(1, k) for k in range(2, 32)], (1, 1), (1, 1), 5))
safe("shoptrips._within: no limit / 0 / a room not on the map",
     lambda: (s.trips._within((1, 1), None), s.trips._within((1, 1), 0), s.trips._within((99, 99999), 3)))
safe("abil_off on a fresh session", lambda: b.abil_off())
safe("extras._owed_ok with nothing owed", lambda: b.x._owed_ok())
safe("bosshunt._room_for: no spawn rooms, no record", lambda: s.bosshunt._room_for({"num": 1, "name": "x"}, {}))
safe("bosses.on_exp with no boss data", lambda: s.bosses.on_exp(100))
safe("@where with no room and no view", lambda: s.remote.c_where("Bob", ""))

print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
