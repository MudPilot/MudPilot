"""Live 2026-12-20 15:56 (0.8.300): the leader walked into a crushing-wheel trap, dropped below its low-HP line and
escaped with 'sys goto sil'. The two members walked into the trap room a moment later (badly hurt), the party broke and
the leader telepathed '{teleported - come to me: Temple, Halls of the Dead - map 1 room 2189}' 0.5 s later. Neither
member went: the note came before the next 'par', so the members' party list still held the old party and with
nobody followed each looked like it was *leading* — teleport_note() is ignored when leading. Both sat at the trap room
asking the leader to come back (which it never does after its own teleport) until one was at 12% HP 3 min later."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_teleport_note_member"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
from mudpilot.gamestate import RoomView

ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)

DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
CAMP, PIER = (2, 10111), (1, 1813)


def make(name):
    st = config.Settings(); st.save = lambda: None; st.my_name = name
    s = Session(st, world_path=DB); s._no_log_file = True
    sent, logs, gotos = [], [], []
    class Tel:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): sent.append(x)
        def close(self): pass
    s.telnet = Tel(); s._entered = True
    s.log = lambda m, *a, **k: logs.append(m)
    s.bot.goto_bg = lambda target, then=None, done=None, **k: gotos.append(tuple(target)) or True
    s.bot.goto = lambda target, then=None, ask=None, **k: gotos.append(tuple(target)) or True
    feed = lambda *ls: [s._line([(l, Style())]) for l in ls]
    return s, sent, logs, gotos, feed


def put(s, room, players=()):
    g = s.state
    g.set_room(room)
    g.view = RoomView(s.world.room(room).name, {"n", "s"}, [], [], list(players), time.time())
    g.view_seq += 1


def member(name, leader, other):
    F, sent, logs, gotos, feed = make(name)
    F.bot.x._following = leader
    F.bot.x._followed = leader
    F.state.party = {leader: {"t": time.time()}, name: {"t": time.time()}, other: {"t": time.time()}}
    put(F, CAMP, [leader, other])
    return F, sent, logs, gotos, feed


# 1. the real order: the party breaks, then the note comes — no 'par' in between (party list still the old one)
F, sent, logs, gotos, feed = member("Grimor", "Qzyphus", "Tomas")
feed("You are no longer following Qzyphus.")
check(f"(setup) not following anyone now ({F.bot.x._following!r})", not F.bot.x._following)
feed("Qzyphus telepaths: {teleported - come to me: Pier - map 1 room 1813}")
check(f"walks to the leader who teleported ({gotos}; {[m for m in logs if 'Comeback' in m]})",
      gotos and gotos[-1] == PIER)
rj = getattr(F, "_rejoin", None) or {}
check("…and asks to rejoin them there", rj.get("leader") == "Qzyphus")

# 1b. the leader already gone from the room we see — only the stale party list in the way
F, sent, logs, gotos, feed = member("Grimor", "Qzyphus", "Tomas")
put(F, CAMP, ["Tomas"])
feed("You are no longer following Qzyphus.")
feed("Qzyphus telepaths: {teleported - come to me: Pier - map 1 room 1813}")
check(f"stale party list alone doesn't make us a leader ({gotos})", gotos and gotos[-1] == PIER)

# 1c. room unknown (dark) and the leader listed here: as before, wait here for the invite
F, sent, logs, gotos, feed = member("Grimor", "Qzyphus", "Tomas")
feed("You are no longer following Qzyphus.")
F.state.candidates = []
feed("Qzyphus telepaths: {teleported - come to me: Pier - map 1 room 1813}")
check(f"room unknown and the leader listed here: no walk ({gotos})", not gotos)

# 2. the same with the line order of a party disband
F, sent, logs, gotos, feed = member("Grimor", "Qzyphus", "Tomas")
feed("Your party has been disbanded.")
feed("Qzyphus telepaths: {teleported - come to me: Pier - map 1 room 1813}")
check(f"disbanded first: still walks to the leader ({gotos})", gotos and gotos[-1] == PIER)

# 3. a real leader (we have our own party, people follow us) never walks off on someone's note
L, lsent, llogs, lgotos, lfeed = make("Qzyphus")
L.bot.x._own_party = True
L.state.party = {"Qzyphus": {}, "Grimor": {}}
put(L, CAMP, ["Grimor"])
lfeed("Grimor telepaths: {teleported - come to me: Pier - map 1 room 1813}")
check(f"a leader ignores a member's 'come to me' ({lgotos})", not lgotos)

# 4. someone else's note is still ignored
F, sent, logs, gotos, feed = member("Grimor", "Qzyphus", "Tomas")
feed("You are no longer following Qzyphus.")
feed("Bob telepaths: {teleported - come to me: Pier - map 1 room 1813}")
check(f"a stranger's 'come to me' is ignored ({gotos})", not gotos)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
