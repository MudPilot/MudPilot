"""Dan, 2026-12-17 (Omni): after the party died at 3/560, Tommy walked 155 rooms alone (and a sys goto) chasing
Miserable round town, and Dimebag — Miserable hadn't entered the realm yet, so no @where answer — walked straight back
into 3/560 "where we last saw them". Dan: "followers shouldn't goto the leader at all, the leader should come to them ... unless
summoned" — a follower stays put and asks them to come. No answer = wait, don't go looking."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

cfg = config.Settings(); cfg.save = lambda: None; cfg.my_name = "Tommy"; cfg.party_comeback = True
s = Session(cfg, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g, cb, w = s.bot, s.state, s.comeback, s.world
sent, gone = [], []
s.send = lambda c, from_bot=False: sent.append(c)
b.goto_bg = lambda room, done=None, **k: gone.append(tuple(room))
start = (1, 224)
g.candidates = [start]
near = far = None
for k in list(w.rooms)[:4000]:
    if k == start:
        continue
    rt = w.route(start, k)
    if rt is None:
        continue
    if near is None and 3 <= len(rt) <= 10:
        near = k
    if far is None and len(rt) > 60:
        far = k
    if near and far:
        break
print("near", near, "far", far)

cb._ask_where("Miserable"); cb.fetch["no_invite"] = True
sent.clear()
cb.answer("Miserable", "{Somewhere - map %d room %d; exits: n}" % far)
check(f"leader far away: no walk ({gone})", not gone)
check(f"…asks them to come instead ({sent})", any(c.startswith("/Miserable @comeback") for c in sent))
check("…and stops looking", cb.fetch is None)

cb._ask_where("Miserable"); cb.fetch["no_invite"] = True
cb.answer("Miserable", "{Somewhere - map %d room %d; exits: n}" % near)
check(f"leader close by: still stays put — the leader comes ({gone})", not gone)

gone.clear(); cb.fetch = None
cb._ask_where("Miserable"); cb.fetch["no_invite"] = True
cb.__dict__.setdefault("last_seen", {})["miserable"] = (near, time.time() - 60)
cb.fetch["t"] = time.time() - 12
cb.tick()
check(f"no answer (at the login menu): doesn't walk back to where it last saw them ({gone})", not gone)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
