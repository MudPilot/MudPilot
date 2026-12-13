"""12-08 report ("bless broke sneak"): sneaking along a Go to, 'nw' went out, "Sneaking..." came back, and 'dfav' was
cast before the new room arrived — it held a hill giant shaman and a war dog, and the cast ended the sneak. While
sneaking, a bless waits until the room a step leads into is in (and clear)."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
class T:
    connected = True
    def send_line(self, x): pass
    def close(self): pass
s.telnet = T(); s._entered = True
g, b = s.state, s.bot
st.auto_search = False
st.buffs = [{"cast": "bles", "enabled": True, "secs": 300, "priority": True}]
sent = []

# sneaking in a clear room, a step goes out (real note_command: it's pending until its room comes in)
g.view = RoomView("Barren Hills, Valley Wall", {"NW", "SE"}, [], [], [], time.time() - 1)
g.sneaking = True
g.note_command("nw")
s.send = lambda c, from_bot=False: sent.append(c)
b._buff_cast.clear(); sent.clear()
check(f"step in flight while sneaking: no bless ({sent})", not b.buffs_tick([], False) and "bles" not in sent)

# the room's in and it's clear: the bless goes up
g.pending.clear()
g.view = RoomView("Barren Hills, Valley Wall", {"N", "SE"}, [], [], [], time.time())
b._buff_cast.clear(); sent.clear(); b.buffs_tick([], False)
check(f"room in, clear: bless goes up ({sent})", "bles" in sent)

# not sneaking: a step in flight doesn't hold a bless
g.sneaking = False
g.note_command("se")
s.send = lambda c, from_bot=False: sent.append(c)
b._buff_cast.clear(); sent.clear(); b.buffs_tick([], False)
check(f"not sneaking: bless goes up with a step in flight ({sent})", "bles" in sent)

# a stale pending move (nothing sent for a while) doesn't block blesses forever
g.pending.clear()
g.sneaking = True
g.note_command("ne")
g.move_sent_at = time.time() - 30
b._buff_cast.clear(); sent.clear(); b.buffs_tick([], False)
check(f"stale pending move: bless still goes up ({sent})", "bles" in sent)
# 12-13 report: not marked sneaking (or not sneaking at all), a step in flight — still no bless till the room's in
g.sneaking = False; st.auto_sneak = True
g.view = RoomView("Grand Stair", {"NW", "SW"}, [], [], [], time.time() - 1)
g.note_command("nw")
b._buff_cast.clear(); sent.clear()
check(f"step in flight, not sneaking: no bless either ({sent})", not b.buffs_tick([], False) and "bles" not in sent)
g.pending.clear()
# a backstab still to land: the bless isn't sent — nor noted as cast (that taught "dfav lasts 11s")
b._bs_wait = time.time(); g.in_combat = True; st.bless_in_combat = True
b._buff_cast.clear(); sent.clear(); b.buffs_tick([], False)
check(f"backstab landing: no bless, nothing noted as cast ({sent}, {dict(b._buff_cast)})", not sent and not b._buff_cast)
b._bs_wait = None; g.in_combat = False; st.auto_sneak = False
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
