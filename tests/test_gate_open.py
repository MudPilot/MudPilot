"""(12-29 report: a gate — "You successfully unlocked the gate." / "The gate is now open." — counts like a door.)
12-08 report: the player typed 'use white key s' at a locked south door; "You successfully unlocked the door." got
'open north' from MudPilot — the north door it had picked itself a while earlier. The open goes to the door the
last key/pick command named, whoever typed it."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
from mudpilot import config
from mudpilot.session import Session, UNLOCK_CMD_RE
from mudpilot.gamestate import RoomView
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
wire = []
s.telnet.send_line = lambda c: wire.append(c)
try:
    s.telnet.connected = True
except Exception:
    type(s.telnet).connected = property(lambda self: True)
s._entered = True
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

check("regex: 'use white key s' → s", UNLOCK_CMD_RE.match("use white key s").group(1) == "s")
check("regex: 'pick north' → north", UNLOCK_CMD_RE.match("pick north").group(1) == "north")
check("regex: 'use keyr' is not a door command", UNLOCK_CMD_RE.match("use keyr") is None)

room = (15, 850)
g.candidates = [room]
g.view = RoomView("Entrance White House Room", {"N", "S"}, [], [], [], time.time())
g.view_seq += 1
# the bot picked a north door earlier (its _opening_dir is still N) …
b._opening_dir = "N"
# … now the player keys the south door by hand
s.send("use white key s")
wire.clear()
b.note_line("You successfully unlocked the door.")
check(f"player's key on the south door → 'open south' ({wire})", wire == ["open south"])

# the bot's own pick (no player command since) still opens its own door
b._unlock_cmd = None
b._opening_dir = "W"
wire.clear()
b.note_line("You successfully unlocked the door.")
check(f"bot's own door with no fresh key command → 'open west' ({wire})", wire == ["open west"])

# a stale key command (long ago) doesn't override the bot's current door
b._unlock_cmd = ("S", time.time() - 60)
b._opening_dir = "E"
wire.clear()
b.note_line("You successfully unlocked the door.")
check(f"old key command ignored → 'open east' ({wire})", wire == ["open east"])

# 12-29 report, Black Moat: the one-use moldy key on the gate down — gate wording is read too
s.send("use moldy key down")
b._opening_dir = "D"
wire.clear()
b.note_line("You successfully unlocked the gate.")
check(f"gate unlocked → 'open down' ({wire})", wire == ["open down"])
b._opened = None
b.note_line("The gate is now open.")
check(f"'The gate is now open.' counts as open ({b._opened})", b._opened and b._opened[1] == "D")
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
