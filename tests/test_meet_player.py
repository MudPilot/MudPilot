"""Dan 12-22: '@baba' typed in your own command line asks Baba @where and goes to his room. Only for a player we know
(party sync peer, party member, Players list), never MudPilot's own @ commands; MudPilot and MegaMUD answers both
work; no answer in 20 s says so."""
import os, sys, tempfile, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_meet_player"))
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Hog"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
wire, logs, gotos = [], [], []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): wire.append(x)
    def close(self): self.connected = False
s.telnet = Tel(); s._entered = True
s.log = lambda m, *a, **k: logs.append(m)
s.bot.goto_bg = lambda room, **k: gotos.append((tuple(room), k.get("_by")))
s.players.get("Baba")
s.state.candidates = [(1, 1224)]

check("'@baba' is ours", s.meet.typed("@baba"))
check("asked Baba @where", any(x == "/Baba @where" for x in wire))
check("'@stop' is a MudPilot command, not a player", not s.meet.typed("@stop"))
check("'@nobody' isn't a player", not s.meet.typed("@nobodyhere"))
check("'@baba hi' (words after) isn't a meet", not s.meet.typed("@baba hi"))
check("a stranger off the Players list needs the full name", s.meet.resolve("bab") is None)
s.state.party = {"Baba": {}, "Hog": {}}
check("prefix for a party member: '@bab' → Baba", s.meet.resolve("bab") == "Baba")

s.meet.start("Baba")
check("someone else's answer isn't taken", not s.meet.answer("Tommy", "{Slum Street - map 1 room 1230; exits: N,S}"))
check("Baba's MudPilot answer is", s.meet.answer("Baba", "{Lava Tube - map 6 room 1210; exits: N,S}"))
check(f"Go to his room, as yours ({gotos})", gotos and gotos[-1] == ((6, 1210), "meet.you"))

s.meet.start("Baba")
s.meet.asked["t"] = time.time() - 30
s.meet.tick()
check("no answer in 20 s: says so", any("no answer to @where" in m for m in logs) and s.meet.asked is None)

s.meet.start("Baba")
check("already in his room: no Go to", s.meet.answer("Baba", "{Slum Street - map 1 room 1224; exits: N,S,E}")
      and len(gotos) == 1)
# ---- MegaMUD answers: only when it's sure of the room (Dan 12-22)
s.state.candidates = [(1, 1224)]
n0 = len(gotos)
s.meet.start("Baba")
check("MegaMUD, one room with that name and exits: goes",
      s.meet.answer("Baba", "{Warehouse Office (Exits: W,U)}") and gotos[-1][0] == (8, 713) and len(gotos) == n0 + 1)
s.meet.start("Baba")
check("MegaMUD, a name that could be many rooms: bails",
      s.meet.answer("Baba", "{Slum Street (Exits: N,S)}") and len(gotos) == n0 + 1
      and any("could be any of" in m for m in logs))
cands = sorted({tuple(c) for c in s.world.candidates("Slum Street", {"N", "S"})})
real_known = s.known_rooms
s.known_rooms = lambda: [("Slums", "Baba's spot", cands[1])]
s.meet.start("Baba")
check("...unless just one of them is in your Rooms.md",
      s.meet.answer("Baba", "{Slum Street (Exits: N,S)}") and gotos[-1][0] == cands[1])
s.known_rooms = real_known
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
