"""Dan, 2026-12-09 (Miserable blind on the Mummy Loop, 1/1297 <-> 1/1309): blind, MudPilot walked s/n past the mummy for a
minute and only joined in when Dimebag 'moves to attack mummy'. A monster that's back the moment it dies, in its own
set room (the mummy, the cave worm…), is there every time you walk in: blind or dark, attack it by name."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
w, g = s.world, s.state
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
def line(t):
    s._line([(t, Style())])
def mons():
    return [sh for sh, _r in (g.view.monsters if g.view else [])]

g.candidates = [(1, 1297)]
g.note_command("n")
line("You are blind.")
check(f"blind into the mummy's tomb: on 1/1309 ({g.candidates})", g.candidates == [(1, 1309)])
check(f"…the mummy's on the list to attack ({mons()})", "mummy" in mons())
line("[HP=106/MA=6]:You don't see mummy here!")
check(f"'You don't see mummy here' takes it off ({mons()})", "mummy" not in mons())
g.note_command("s")
line("You are blind.")
check(f"blind into 1/1297 (no set spawn): nothing assumed ({mons()})", g.candidates == [(1, 1297)] and not mons())
g.candidates = [(1, 865)]
g.note_command("w")
line("The room is pitch black - you can't see anything")
check(f"dark into the Dark Cave 1/866: cave worm listed ({g.candidates} {mons()})", "cave worm" in mons())
k = next((r for r in w.rooms if any(m["name"] == "Giovanni" for m, _h in w.room_spawns(r))), None)
nb = next((e.to for e in w.room(k).exits.values()), None) if k else None
back = next((d for d, e in w.room(nb).exits.items() if e.to == k), None) if nb else None
if back:
    g.candidates = [nb]
    g.note_command(back.lower())
    line("You are blind.")
    check(f"blind into Giovanni's shop {k}: a shopkeeper isn't attacked ({g.candidates} {mons()})",
          g.candidates == [k] and not mons())
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
