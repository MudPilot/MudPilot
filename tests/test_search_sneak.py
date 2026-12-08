"""12-08 report: with Search each room ×2 and Sneak on, every other room went unsneaked — 'search' breaks a sneak in
the game, but MudPilot still thought it was sneaking, so the next step left without 'sn'. Also (Dan, 12-08): a room is
searched only once it's cleared, never with monsters still standing in it."""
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
wire = []
class T:
    connected = True
    def send_line(self, x): wire.append(x)
    def close(self): pass
s.telnet = T(); s._entered = True
g, b, w = s.state, s.bot, s.world

# searching breaks a sneak (the real Session.send)
for cmd in ("search", "sea", "search north", "SEARCH"):
    g.sneaking = True
    s.send(cmd)
    check(f"'{cmd}' ends the sneak", g.sneaking is False)
for cmd in ("e", "", "seal", "say search"):
    g.sneaking = True
    s.send(cmd)
    check(f"'{cmd}' doesn't", g.sneaking is True)

# search only once the room is cleared
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
plain = [k for k, r in w.rooms.items() if not any(e.kind == "hidden" for e in r.exits.values())][:2]
st.auto_search, st.search_count = True, 2
g.candidates = [plain[0]]
g.view = RoomView("Temple Stairs", {"E", "W"}, ["amazon shaman"], [], [], time.time())
sent.clear()
b.misc_tick()
check(f"monster in the room: no search yet ({sent})", "search" not in sent)
g.view = RoomView("Temple Stairs", {"E", "W"}, [], [], [], time.time())
sent.clear()
check(f"cleared: the room's searches start ({sent})", b.misc_tick() and sent == ["search"])
g.in_combat = True
b._search_answered = True
sent.clear(); b.misc_tick()
check(f"no searching mid-fight ({sent})", "search" not in sent)
g.in_combat = False

# blesses: casting breaks a sneak — while sneaking, none in a room with monsters (Dan, 12-08)
st.auto_search = False
st.buffs = [{"cast": "bles", "enabled": True, "secs": 300, "priority": True}]
b._buff_cast.clear()
g.view = RoomView("Temple Stairs", {"E", "W"}, ["amazon shaman"], [], [], time.time())
g.sneaking = True
sent.clear()
check(f"sneaking past a monster: no bless ({sent})", not b.buffs_tick(["amazon shaman"], False) and "bles" not in sent)
g.sneaking = False
sent.clear(); b.buffs_tick(["amazon shaman"], False)
check(f"not sneaking: a priority bless still goes up with monsters here ({sent})", "bles" in sent)
b._buff_cast.clear()
g.view = RoomView("Temple Stairs", {"E", "W"}, [], [], [], time.time())
g.sneaking = True
sent.clear(); b.buffs_tick([], False)
check(f"sneaking in a clear room: bless goes up ({sent})", "bles" in sent)
# a bless from the Blesses list ends the sneak even with no spell list read yet (so the next step re-sneaks)
s.send = Session.send.__get__(s)
s.known_spell_dicts = lambda: []
g.sneaking = True
s.send("bles")
check("a bless from the Blesses list ends the sneak", g.sneaking is False)
g.sneaking = True
s.send("blessing")
check("…a different word doesn't", g.sneaking is True)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
