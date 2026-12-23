"""12-22 (Omni party): Dimebag was hung up at -54 HP and came back in Temple, Halls of the Dead. The game never printed
a death line, so MudPilot never said 'Died at …' and @death didn't know the room. Now: the line dropping while
mortally wounded, then a fresh look somewhere else, counts as a death in the room we went down in. Coming back in the
same room (or hanging up with HP left) isn't a death. Also: a sys goto's 'no longer following' isn't logged as the
leader taking us out of the party."""
import os, sys, tempfile, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_hangup_mortal_death"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

def make(name="Dimebag"):
    st = config.Settings(); st.save = lambda: None; st.my_name = name; st.auto_reconnect = False
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
    logs = []
    s.log = lambda m, *a, **k: logs.append(m)
    s.bot.log = lambda m, *a, **k: logs.append(m)
    class Tel:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): pass
        def close(self): self.connected = False
    s.telnet = Tel(); s._entered = True
    return s, logs

s, logs = make()
ROAD = next(iter(k for k in s.world.rooms if s.world.rooms[k].name)) if hasattr(s.world, "rooms") else (1, 1)
OTHER = next(k for k in s.world.rooms if s.world.rooms[k].name and k != ROAD)

def down_then_back(s, logs, hp, back_room):
    st = s.state
    st.max_hp, st.hp = 246, hp
    s.bot._last_room = ROAD
    s.bot._last_mobs = ["bone snake"]
    s._on_closed("disconnected")
    time.sleep(0.01)
    st.hp = 246
    st.candidates = [back_room]
    st.view = RoomView(s.world.rooms[back_room].name, s.world.rooms[back_room].name, [], [], [], time.time() + 1)
    try:
        s.bot.tick()
    except Exception as ex:
        logs.append(f"tick error {ex}")
    return [m for m in logs if m.startswith("Died")]

died = down_then_back(s, logs, -54, OTHER)
check("hung up at -54 HP, back elsewhere: a death", len(died) == 1)
check("...in the room we went down in", died and f"({ROAD[0]}/{ROAD[1]})" in died[0])
check("...fighting what was there", died and "bone snake" in died[0])

s2, logs2 = make()
check("back in the same room: no death", not down_then_back(s2, logs2, -10, ROAD))
s3, logs3 = make()
check("hung up with HP left: no death", not down_then_back(s3, logs3, 40, OTHER))

# ---- sys goto: 'no longer following' right after our own teleport isn't the leader taking us out
s4, logs4 = make("Tank")
s4.state._sys_sent = time.time()
s4.bot.x._following = None
s4.state.candidates = [ROAD]
s4.state.view = RoomView("x", "x", [], [], ["Miserable"], time.time() + 1)
s4.comeback._left_here = ("Miserable", time.time() - 1)
s4.comeback._went_out = lambda *a: False
s4.comeback._here = lambda n: True
s4.comeback._left_here_tick()
check("sys goto: not 'took me out of the party'", not any("took me out" in m for m in logs4)
      and any("sys goto ended following Miserable" in m for m in logs4))

# ---- 12-22: the 10 s dangerous-route warning isn't a reason to sit down, and ⏩ walks on
s5, logs5 = make("Miserable")
sent5 = []
s5.bot.send = lambda c, *a, **k: sent5.append(c)
st5 = s5.state
st5.max_hp, st5.hp, st5.max_ma, st5.ma = 323, 323, 68, 66
s5.settings.auto_rest = True
s5.bot.hold("route warning", "dangerous route — 10 s to cancel")
s5.bot._route_warn_until = time.time() + 10
s5.bot.idle_regen([])
check("route warning hold: no rest at HP 100% / mana 97%", not sent5)
st5.resting = True
s5.bot.skip_rest()
check("⏩ at the route warning walks on", "route warning" not in (s5.bot.holds or {})
      and not s5.bot._route_warn_until)
s5.bot.release("route warning")
st5.resting = False
s5.bot.idle_regen([])
check("other holds still top up mana", sent5 == [s5.settings.rest_cmd] or bool(sent5))

# ---- 12-22: 'sys goto si' in a fight → "You may not be in autocombat…" → break and sys out straight away
s6, logs6 = make("Miserable")
sent6 = []
s6.bot.send = lambda c, *a, **k: sent6.append(c)
s6.state.note_command("sys goto si")
s6._line([("[HP=285/MA=68]:You may not be in autocombat when you do that.", None)])
check("refused in combat: break then the same sys goto", sent6[-2:] == [s6.settings.break_cmd or "bre", "sys goto si"])
n = len(sent6)
s6.bot.fight([("ju-ju zombie", None)])
check("no re-engaging while it goes", len(sent6) == n)
s6.state._event("sys_combat", "sys goto si")
check("only once per sys goto", len(sent6) == n)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
