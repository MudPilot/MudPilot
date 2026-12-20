"""12-19 (Dan, Omni): stepped NW from Darkwood Forest 1/1702 into 'Entrance Green House Room' — MME has the gang house
rooms (map 15) with no names, so the tracker lost him one room in and the map went blank. A move along a known exit
into a nameless room keeps the place and the room takes the name the game shows (saved per board). Gang houses are
listed in Goto too (MegaMUD had a folder of them)."""
import os, sys, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
config.DATA_DIR = tempfile.mkdtemp(); config.BOARDS_DIR = os.path.join(config.DATA_DIR, "boards")
from mudpilot.session import Session
from mudpilot.ansi import Style
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.board = "Main"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
w, g = s.world, s.state
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
CY = Style(6, True)
def room(name, exits, extra=()):
    s._line([(name, CY)])
    for e in extra:
        s._line([(e, Style())])
    s._line([("Obvious exits: " + exits, Style(2))])
    s._line([("[HP=220/MA=165]:", Style())])
check(f"15/923 has no name in MME ({w.rooms[(15, 923)].name!r})", not w.rooms[(15, 923)].name.strip())
g.candidates = [(1, 1702)]
g.note_command("nw")
room("Entrance Green House Room", "closed door north, open door west, southeast",
     ["This is the description file for the entrance room to the house,"])
check(f"NW from 1/1702 → 15/923 ({g.candidates})", g.candidates == [(15, 923)])
check(f"…the room took the game's name ({w.rooms[(15, 923)].name!r})", w.rooms[(15, 923)].name == "Entrance Green House Room")
g.note_command("w")
room("Normal Green House Room", "open door east, northwest")
check(f"…and on in: W → 15/926 ({g.candidates})", g.candidates == [(15, 926)])
g.note_command("e")
room("Entrance Green House Room", "closed door north, open door west, southeast")
g.note_command("se")
room("Darkwood Forest", "north, northwest, southeast")
check(f"back out SE → 1/1702 ({g.candidates})", g.candidates == [(1, 1702)])
f = s.room_names_file
rows = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {}
check(f"names saved for the board ({rows})", rows.get("15/923") == "Entrance Green House Room")
gh = [(n, k) for grp, n, k in w.places() if grp == "Gang houses"]
check(f"Goto lists gang houses ({len(gh)})", len(gh) >= 20)
check(f"…the green one by its name ({[x for x in gh if x[1] == (15, 923)]})",
      any(k == (15, 923) and "Green House" in n for n, k in gh))
check("…inside doors (rubbish chambers) aren't houses", not any("Rubbish" in n for n, k in gh))
# a fresh load picks the saved names up
s.reload_world()
check(f"reload keeps the name ({s.world.rooms[(15, 923)].name!r})", s.world.rooms[(15, 923)].name == "Entrance Green House Room")
# rooms MME names are untouched by a wrong title
g.candidates = [(1, 1702)]
g.note_command("n")
room("Some Other Name", "south, north")
check(f"named rooms keep MME's name ({s.world.rooms[(1, 1701)].name!r})", s.world.rooms[(1, 1701)].name != "Some Other Name")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
