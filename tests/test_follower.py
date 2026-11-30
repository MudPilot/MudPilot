"""Follower room tracking (bug hunt 2026-11-30, Buddy following Evolution 11-27): the leader's step ('-- Following your
Party leader east --' + the new room, printed together) is the next room shown, even with a look or a peek of ours
still waiting for its answer ('Heard something east — looking' = 'l e', a bare Enter). It was queued behind them: the
follow room was taken as the peek, the peek's 'no exits' reply dropped the follow step as a failed move, and every
later follow step was placed one room behind."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
from mudpilot.worlddb import DIR_WORDS
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None
s = Session(st); s._no_log_file = True
w, gs = s.world, s.state
feed = lambda *ls: [gs.feed_line([(l, Style())]) for l in ls]

def normal(r):
    return {d: e for d, e in r.exits.items() if e.kind == "normal" and e.to in w.rooms}

def unique(k):
    r = w.room(k)
    return r and w.is_room_name(r.name) and len(w.by_name.get(r.name.lower(), [])) == 1

# three rooms in a row, each name used once on the map: a -d1-> b -d2-> c
chain = None
for a, ra in w.rooms.items():
    if not unique(a):
        continue
    for d1, e1 in normal(ra).items():
        if e1.to == a or not unique(e1.to):
            continue
        for d2, e2 in normal(w.room(e1.to)).items():
            if e2.to not in (a, e1.to) and unique(e2.to):
                chain = (a, d1, e1.to, d2, e2.to)
                break
        if chain:
            break
    if chain:
        break
a, d1, b, d2, c = chain

def show(k):
    r = w.room(k)
    feed(r.name, "Obvious exits: " + (", ".join(DIR_WORDS[x] for x in normal(r)) or "none"))

def other_dir(k, not_d):
    return next((d for d in DIR_WORDS if d not in w.room(k).exits and d != not_d), "u")

# 1. a peek waiting when the leader moves us
gs.candidates = [a]; gs.pending.clear()
pd = other_dir(a, d1)
gs.note_command(f"l {DIR_WORDS[pd]}")
feed(f"-- Following your Party leader {DIR_WORDS[d1]} --")
show(b)
check(f"peek waiting: the follow room is where we are ({gs.room} vs {b})", gs.room == b)
fails = gs.move_failed
feed(f"There are no exits to the {DIR_WORDS[pd]}!")
check("…the peek's 'no exits' answer doesn't count as a failed move", gs.move_failed == fails and gs.room == b)
feed(f"-- Following your Party leader {DIR_WORDS[d2]} --")
show(c)
check(f"…and the next follow step lands right too ({gs.room} vs {c})", gs.room == c)

# 2. a bare Enter waiting when the leader moves us: its answer (the new room) comes after
gs.candidates = [a]; gs.pending.clear()
gs.note_command("")
feed(f"-- Following your Party leader {DIR_WORDS[d1]} --")
show(b)
show(b)
check(f"Enter waiting: follow room placed, the Enter's answer keeps it ({gs.room} vs {b})", gs.room == b)
feed(f"-- Following your Party leader {DIR_WORDS[d2]} --")
show(c)
check(f"…next follow step ({gs.room} vs {c})", gs.room == c and not gs.pending)

# 3. two follow steps with no room shown in between (a fight): taken in order
gs.candidates = [a]; gs.pending.clear()
gs.note_command("")
feed(f"-- Following your Party leader {DIR_WORDS[d1]} --", f"-- Following your Party leader {DIR_WORDS[d2]} --")
show(b)
show(c)
check(f"two banners, then two rooms: in order ({gs.room} vs {c})", gs.room == c)

# 4. plain follow step still works
gs.candidates = [a]; gs.pending.clear()
feed(f"-- Following your Party leader {DIR_WORDS[d1]} --")
show(b)
check(f"plain follow step ({gs.room} vs {b})", gs.room == b and not gs.pending)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
