"""Bug hunt 12-20 (roomid_stock): 0.8.295 names gang-house rooms (MME has them nameless) after the first step into one.
A step taken while the tracker was a room off named 15/923 after the room really shown ('Mossy Tunnel'): saved for the
board, every real visit after lost the place there, and Mossy Tunnel gained a look-alike. Now: a name MME gives another
room is never learned (also dropped from a saved file); a learned name that turns out wrong is replaced on the next
step along a known exit; a description line (no cyan title) is never learned; odd values in the file are skipped."""
import os, sys, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
config.DATA_DIR = tempfile.mkdtemp(); config.BOARDS_DIR = os.path.join(config.DATA_DIR, "boards")
from mudpilot.session import Session
from mudpilot.ansi import Style
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.board = "Main"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
CY = Style(6, True)
def room(name, exits, extra=(), cyan=True):
    s._line([(name, CY if cyan else Style())])
    for e in extra:
        s._line([(e, Style())])
    s._line([("Obvious exits: " + exits, Style(2))])
    s._line([("[HP=220/MA=165]:", Style())])
def step(frm, d, name, exits, **kw):
    s.state.candidates = [frm]
    s.state.note_command(d)
    room(name, exits, **kw)
GH = (15, 923)
w = s.world
check(f"15/923 has no name in MME ({w.rooms[GH].name!r})", not w.rooms[GH].name.strip())
# 1. the tracker a room off: the game shows a real MME room that happens to fit 15/923's exits
step((1, 1702), "nw", "Mossy Tunnel", "north, west, southeast", extra=["A damp tunnel."])
check(f"a real room's name isn't learned for 15/923 ({w.rooms[GH].name!r})", w.rooms[GH].name == "")
check("…Mossy Tunnel gains no look-alike", GH not in w.by_name.get("mossy tunnel", []))
step((1, 1702), "nw", "Entrance Green House Room", "closed door north, open door west, southeast")
check(f"…the real visit keeps the place ({s.state.candidates})", s.state.candidates == [GH])
check(f"…and names it ({w.rooms[GH].name!r})", w.rooms[GH].name == "Entrance Green House Room")
# 2. a file saved by 0.8.295 with that bad name in it: dropped on load
f = s.room_names_file
json.dump({"15/923": "Mossy Tunnel", "15/926": ["junk"], "bad": "x", "15/850": {"a": 1}}, open(f, "w", encoding="utf-8"))
s.reload_world(); w = s.world
check(f"a saved real-room name is dropped on load ({w.rooms[GH].name!r})", w.rooms[GH].name == "")
check("…odd values in the file are skipped", w.rooms[(15, 926)].name == "" and w.rooms[(15, 850)].name == "")
# 3. a wrong learned name that isn't anyone's MME name: replaced on the next step in along the known exit
json.dump({"15/923": "Normal Red House Room"}, open(f, "w", encoding="utf-8"))
s.reload_world(); w = s.world
check(f"loaded the wrong name ({w.rooms[GH].name!r})", w.rooms[GH].name == "Normal Red House Room")
step((1, 1702), "nw", "Entrance Green House Room", "closed door north, open door west, southeast")
check(f"…the real visit keeps the place ({s.state.candidates})", s.state.candidates == [GH])
check(f"…and takes the name shown ({w.rooms[GH].name!r})", w.rooms[GH].name == "Entrance Green House Room")
check("…the old name is gone from the lookup", GH not in w.by_name.get("normal red house room", []))
rows = json.load(open(f, encoding="utf-8"))
check(f"…saved ({rows})", rows.get("15/923") == "Entrance Green House Room")
# 4. no cyan title (colour off): the description line isn't learned as the name
json.dump({}, open(f, "w", encoding="utf-8"))
s.reload_world(); w = s.world
step((1, 1702), "nw", "Entrance Green House Room", "closed door north, open door west, southeast",
     extra=["This is the description file for the entrance room."], cyan=False)
check(f"no title colour: nothing learned ({w.rooms[GH].name!r})", w.rooms[GH].name == "")
check(f"…still tracked ({s.state.candidates})", s.state.candidates == [GH])
# 5. MME-named rooms are never renamed
step((1, 1702), "n", "Some Other Name", "south, north")
check(f"named rooms keep MME's name ({w.rooms[(1, 1701)].name!r})", w.rooms[(1, 1701)].name != "Some Other Name")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
