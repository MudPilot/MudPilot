"""Dan, 12-21 (Omni, stock map): the gang houses were in the imported Rooms.md but never in the Goto list. MME's stock map
has those rooms with exits but no name, so their MegaMUD code starts '000' and an entry with no number
('Entrance Black House Room', 57800814) matched nothing. board_fixes.BLANK_ROOMS gives the stock numbers; used only when
the room has no name and the exits part of its code matches."""
import os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
md = os.path.join(tempfile.mkdtemp(), "Rooms.md")
with open(md, "w", encoding="utf-8") as f:
    f.write("57800814:00000000:0:0:0:GNGK:Gang Houses:Entrance Black House Room\n"
            "70700009:00000000:0:0:0:GNGW:Gang Houses:Entrance White House Room\n"
            "39500004:00000000:0:0:0:MRSK:Gang Houses:Main Road Shop, Black House\n"
            "1B700046:00000000:0:0:0:GNGS:Gang Houses:Entrance Silver House Room\n"
            "42D00001:00000000:0:0:0:MRGR:Gang Houses:Main Road Shop, Green House\n"
            "39500099:00000000:0:0:0:MRBX:Gang Houses:Main Road Shop, Blue House\n")   # (exits part doesn't match)
Session.rooms_md_path = property(lambda self: md)
st = config.Settings(); st.save = lambda: None
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
s.places = lambda: {}
s._apply_places = lambda out, pl: out
rooms = {n: k for _g, n, k in s.known_rooms()}
check(f"Entrance Black House Room -> 15/933 ({rooms.get('Entrance Black House Room')})",
      rooms.get("Entrance Black House Room") == (15, 933))
check(f"Entrance White House Room -> 15/850 ({rooms.get('Entrance White House Room')})",
      rooms.get("Entrance White House Room") == (15, 850))
check(f"Main Road Shop, Black House -> 15/979 ({rooms.get('Main Road Shop, Black House')})",
      rooms.get("Main Road Shop, Black House") == (15, 979))
check(f"Entrance Silver House Room -> 15/909 ({rooms.get('Entrance Silver House Room')})",
      rooms.get("Entrance Silver House Room") == (15, 909))
check(f"Main Road Shop, Green House -> 15/976, not the look-alike 15/835 ({rooms.get('Main Road Shop, Green House')})",
      rooms.get("Main Road Shop, Green House") == (15, 976))
check("a code whose exits part doesn't fit the room: not placed", "Main Road Shop, Blue House" not in rooms)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
