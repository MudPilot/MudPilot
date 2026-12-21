"""Live 2026-12-20 15:08 (Paradigm PVE loop, auto-update restart): step 23 'w' from 13/523 went out 1 s before
MudPilot closed. resume.json already leaves the room out when a move is in flight (hunt 12-20 loops), but the last
room saved in the settings (13/523, the room being left) still broke the look-alike tie after logging back in: the
tracker said 13/523 while we stood in 13/524, and the loop walked one room past the end of the beach ('Off path at
13/529 — 1-step detour back'). Closed mid-move, the saved last room is not trusted either."""
import json, os, sys, tempfile, time, queue
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style

DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

d = tempfile.mkdtemp()


def make(last_room=""):
    st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"; st.last_room = last_room
    s = Session(st, world_path=DB); s._no_log_file = True
    s.send = lambda c, from_bot=False: None
    s.control._p = lambda name: os.path.join(d, name)
    return s


s = make()
s._want_connected = True


def write(moving):
    s.state.candidates = [(13, 523)]
    s.state.pending.clear()
    if moving:
        s.state.note_command("w")                     # step 23 'w' went out, no room back yet
    s.control.write_resume()
    return json.load(open(os.path.join(d, "resume.json"), encoding="utf-8"))


r = write(True)
check(f"(setup) a move in flight: no room in resume.json ({r.get('room')})", r.get("room") is None)
s2 = make("13/523")
check("(setup) the settings' last room is the one we were leaving", s2.state.last_known == (13, 523))
s2.control.load_resume()
check(f"closed mid-move: the saved last room isn't trusted after the restart ({s2.state.last_known})",
      s2.state.last_known is None)
# back in: the beach room (11 look-alikes) is not taken for the room we were leaving
for ln in ["Shoreline, Sandy Beach", "Also here: scorpion crab.", "Obvious exits: north, east, west, northwest"]:
    s2._line([(ln, Style())])
check(f"…the first room shown isn't taken for 13/523 ({s2.state.room}, {len(s2.state.candidates)} candidates)",
      s2.state.room != (13, 523))

r = write(False)
check(f"standing still: the room is kept ({r.get('room')})", r.get("room") == [13, 523])
s3 = make("13/523")
s3.control.load_resume()
check(f"…and so is the saved last room ({s3.state.last_known})", s3.state.last_known == (13, 523))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
