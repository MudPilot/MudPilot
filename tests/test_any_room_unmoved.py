"""Report 12-31 (Stock board, 'Orc Barracks (easy)' loop): an any-room (FFFFFFFF) direction step that the recording
never moved on — the next step starts in the same room — is skipped, not walked. Walked, it put the whole loop one
column over in look-alike Orc Barracks rooms and the walk stopped at a corner every lap."""
import os, sys, tempfile, time
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot.worlddb import WorldDB
from mudpilot.megamud_files import read_mp, resolve_path, anchor_path

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
w = WorldDB(os.path.join(HERE, "mudpilot", "bundled", "Stock.db"))
H = lambda r: w.room(r).mega_hash

def mp_file(steps, start, end):
    fd, fn = tempfile.mkstemp(suffix=".mp"); os.close(fd)
    with open(fn, "w", encoding="utf-8") as f:
        f.write("[Test any-room][test]\n[TEST:x:y]\n%s:%s:%d:-1:0:::\n" % (start, end, len(steps)))
        for h, m in steps:
            f.write("%s:0000:%s\n" % (h, m))
    return fn

# the column 15/110 → 15/114 (all 'Orc Barracks', N/S/E), as the loop was recorded: s, FFFFFFFF e, s, s, s, e
col = [(15, 110), (15, 111), (15, 112), (15, 113), (15, 114)]
steps = [(H(col[0]), "s"), ("FFFFFFFF", "e"), (H(col[1]), "s"), (H(col[2]), "s"), (H(col[3]), "s"), (H(col[4]), "e")]
fn = mp_file(steps, H(col[0]), H((15, 105)))
mp = read_mp(fn)
check("resolves", resolve_path(w, mp, hint=col[0]))
e = mp.steps[1]
check(f"any-room 'e' skipped (move {e.move!r}, dropped {getattr(e, '_dropped', False)})",
      e.move == "" and getattr(e, "_dropped", False) and not e.pre)
check(f"…and it stays in 15/111 ({e.room} → {e.dest})", e.room == (15, 111) and e.dest == (15, 111))
check(f"the next steps keep to the column ({[s.room for s in mp.steps[2:]]})",
      [s.room for s in mp.steps[2:]] == [(15, 111), (15, 112), (15, 113), (15, 114)])
check(f"ends at 15/105 ({mp.steps[-1].dest})", mp.steps[-1].dest == (15, 105))
check("re-anchor from step 2 in 15/111 works", anchor_path(w, mp, 2, (15, 111)) and mp.steps[5].dest == (15, 105))

# control: an any-room move whose next step is the room it leads to is still a real move
steps2 = [(H(col[0]), "s"), ("FFFFFFFF", "e"), (H((15, 108)), "s")]
mp2 = read_mp(mp_file(steps2, H(col[0]), H((15, 107))))
resolve_path(w, mp2, hint=col[0])
check(f"a real any-room move is kept ({mp2.steps[1].move!r} → {mp2.steps[1].dest})",
      mp2.steps[1].move.lower() == "e" and mp2.steps[1].dest == (15, 108))

# the walker: a dropped step sends nothing and moves on at once
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None
s = Session(st); b = s.bot
sent = []
b.send = lambda x, *a, **k: sent.append(x)
b.idx = 1
b._stay_step(e, time.time())
check(f"walker skips it: nothing sent ({sent}), next step ({b.idx})", sent == [] and b.idx == 2)

# match cache keeps it dropped (not turned into a sent command)
mp.filename = fn
s._remember_match(mp)
mp3 = read_mp(fn); mp3.filename = fn
check("match cache applies", s._apply_cached(mp3))
check(f"cached: still dropped (move {mp3.steps[1].move!r}, pre {mp3.steps[1].pre})",
      mp3.steps[1].move == "" and not mp3.steps[1].pre and getattr(mp3.steps[1], "_dropped", False))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
