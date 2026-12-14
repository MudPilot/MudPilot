"""Path import sweep (2026-12-06 bug hunt): every MegaMUD .mp the characters have, through read_mp / resolve_path.
- '@party go portal' steps were matched as written: no MME exit takes that, so 16 NPP portal paths didn't match at all
  and 32 others only by a guessed bridge (MPNPNPPV). A direction ('@party w') stays as written — the recorded leader
  stood still there (AFHDAFAP). '@party eq phoenix feather' is a command, not a move (CFMDTOFF).
- Look-alike starts that matched every step were told apart by nothing: the first won. The NPP's portal rooms are all
  DCF55500 and each portal goes somewhere else — NPPVMPNP 'went' to 1/2685, not its end room 16/9504; Sovereign St
  (SOVNSBNK) matched Shadowmere's copy 5/137 → 5/132, not Silvermere's bank. The start that ends on the end hash wins.
- A random drop (9/1291's portal with a low ability lands anywhere in 9/1292-1327): APORSPST was recorded landing in
  9/1310 — the room in the drop's range with the next step's hash, not MME's one fixed exit.
- A path whose last step leads nowhere MME knows was cached as unmatched: matched once, never after a restart.
- write_mp / Move to area folder with a character latin-1 hasn't got ('–') emptied the file.
Real .mp files in tests/fixtures/mp."""
import os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot.worlddb import WorldDB
from mudpilot import megamud_files as mf
from mudpilot.areafolder import set_folder
from mudpilot.session import RESOLVER_VERSION
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

FX = os.path.join(here, "tests", "fixtures", "mp")
w = WorldDB(os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); w.load()
learned = []
w.add_learned = lambda src, mv, dst: learned.append((tuple(src), mv, tuple(dst))) or True


def load(name):
    mp = mf.read_mp(os.path.join(FX, name))
    return mp, mf.resolve_path(w, mp)


def end_room_ok(mp):
    e = mp.steps[-1].dest
    return bool(e and w.room(e) and w.room(e).mega_hash == mp.end_hash)


# 1. '@party go portal' matches MME's portal
mp, r = load("MPNPNPPV.mp")
check(f"MPNPNPPV ('@party go portal') matches ({mp.resolve_note})", r)
check("... its portal step is MME's 'go portal' exit (no guessed bridge)",
      r and mf.step_exit(w, mp.steps[0]) is not None and not getattr(mp, "bridges", []))
check("... and it ends on its end room", r and end_room_ok(mp))
check("... nothing learned from it", not learned)

# 2. look-alike portal rooms: the one whose portal goes to the end room
mp, r = load("NPPVMPNP.mp")
check(f"NPPVMPNP matches ({mp.resolve_note})", r)
check(f"... ends in 16/9504, its end room (got {mp.steps[-1].dest})", r and tuple(mp.steps[-1].dest) == (16, 9504))
check("... by MME's portal, no bridge", r and not getattr(mp, "bridges", []))
mp, r = load("SOVNSBNK.mp")
check(f"SOVNSBNK: Silvermere's Sovereign St -> bank 1/297, not Shadowmere's copy (got {mp.steps[0].room} -> "
      f"{mp.steps[0].dest})", r and tuple(mp.steps[0].dest) == (1, 297))

# 3. '@party eq …' is a command: still here, no bridge spent
mp, r = load("CFMDTOFF.mp")
check(f"CFMDTOFF matches ({mp.resolve_note})", r)
check("... '@party eq phoenix feather' stays in its room", r and mp.steps[0].room == mp.steps[0].dest)
check("... and isn't a bridge", r and not any(b[1].startswith("@party") for b in getattr(mp, "bridges", [])))

# 4. '@party w' (a direction) stays as written: the recorded leader didn't move
mp, r = load("AFHDAFAP.mp")
check(f"AFHDAFAP matches every step exactly ({mp.resolve_note})", r and mp.resolve_note.startswith("8/8"))
check("... '@party w' leaves the leader where he was", r and mp.steps[3].room == mp.steps[3].dest)

# 5. a random drop: the room in its range the path landed in
mp, r = load("APORSPST.mp")
check(f"APORSPST matches ({mp.resolve_note})", r)
check(f"... the portal's drop lands in 9/1310 as recorded (got {mp.steps[0].dest})",
      r and tuple(mp.steps[0].dest) == (9, 1310))
if r:
    rooms = [(s.room, s.dest) for s in mp.steps]
    a = mf.anchor_path(w, mp, 0, (9, 1291))
    check("... anchor_path from the portal room keeps the drop", a and [(s.room, s.dest) for s in mp.steps] == rooms)

check("resolver version bumped (cached matches redone)", RESOLVER_VERSION >= 5)

# 5b. a path whose last step leads nowhere MME knows ('sea n') stays matched through the match cache (a restart)
import types
from mudpilot.session import Session
mp, r = load("BFBEBFOE.mp")
check(f"BFBEBFOE matches, last step ('sea n') done where you stand ({mp.resolve_note}, last dest {mp.steps[-1].dest})",
      r and mp.steps[-1].dest in (None, mp.steps[-1].room) and not mp.steps[-1].move)
fake = types.SimpleNamespace(_match_cache={}, _sig=Session._sig, _learn_step=lambda stp: None, world=w)
Session._remember_match(fake, mp)
mp2 = mf.read_mp(mp.filename)
mp2.filename = mp.filename
Session._apply_cached(fake, mp2)
check("... and is still matched after a restart (match cache)", mp2.resolved and
      [(s.room, s.dest, s.move, s.pre) for s in mp2.steps] == [(s.room, s.dest, s.move, s.pre) for s in mp.steps])

# 6. names latin-1 hasn't got don't empty the file
d = tempfile.mkdtemp()
fn = os.path.join(d, "t.mp")
mp = mf.read_mp(os.path.join(FX, "SOVNSBNK.mp"))
mp.filename = fn
mp.start_label = "Sovereign St – north"
try:
    mf.write_mp(mp, fn)
    err = None
except Exception as e:
    err = e
check(f"write_mp with a dash in a label doesn't raise ({err})", err is None)
check("... and the file is whole", os.path.getsize(fn) > 0 and len(mf.read_mp(fn).steps) == 1)
try:
    good = set_folder(mp, "Silvermere — town")
    err = None
except Exception as e:
    err, good = e, False
check(f"Move to area folder with a dash doesn't raise ({err})", err is None and good)
m2 = mf.read_mp(fn)
check(f"... the file still has its step and the new folder ({m2.start_group!r})",
      len(m2.steps) == 1 and m2.start_group.startswith("Silvermere"))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
