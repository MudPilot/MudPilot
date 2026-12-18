"""Dan, 2026-12-18: PVE Miserable and Revolution wouldn't attack the ancient tapestry (MME: 0 exp, 9999 HP — read as
'can't be killed', like the pyramid's stone sphinx). '@enemy ancient tapestry' and a typed 'a tap' didn't help: it broke
combat every 4 s. Set to enemy = fight it; the stone sphinx left alone is unchanged."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.auto_combat = True
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
s.bot.send = lambda c, *a, **k: sent.append(c)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b, g, w = s.bot, s.state, s.world
tap = w.identify_monster("ancient tapestry")
check(f"MME: 0 exp, 9999 HP ({tap.get('exp')}, {tap.get('hp')})", b._unkillable(tap))
g.view = RoomView("Hall", {"n"}, monsters=[("ancient tapestry", tap)], t=time.time())
check("not set: left alone, as before", b.attackable() == [])
st.monster_attitude = {"ancient tapestry": "enemy"}
check(f"set to enemy: it's a target ({b.attackable()})", [sh for sh, _r in b.attackable()] == ["ancient tapestry"])
st.skip_zero_exp = True
check("…even with 'skip 0-exp monsters' on", [sh for sh, _r in b.attackable()] == ["ancient tapestry"])
check("…and combat isn't broken off on it", b._marked_enemy(tap))
st.monster_attitude = {}
check("enemy mark removed: not a target again", b.attackable() == [])
# Dan, 12-18: "nothing should override an @do when i tell it to attack something" — '@do a tap' from a party member
g.room_known = True
g.candidates = [(5, 100)]
g.view = RoomView("Hall", {"n"}, monsters=[("ancient tapestry", tap)], t=time.time())
s.remote._channel = "telepath"
st.remote_players = {"Buddy": {"allow": ["do"]}}
b._ordered = None
try:
    s.remote.c_do("Buddy", "a tap")
except Exception as e:
    print("c_do:", e)
check(f"'@do a tap': the tapestry is a target in this room ({b.attackable()})",
      [sh for sh, _r in b.attackable()] == ["ancient tapestry"])
check("…and a hand fight holds MudPilot's own attacks", b.manual.active)
b.manual.end("test timeout", takeover=True)
check("…still a target after the hand-fight timer runs out", [sh for sh, _r in b.attackable()] == ["ancient tapestry"])
g.candidates = [(5, 101)]
check("left the room: forgotten", b.attackable() == [])
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
