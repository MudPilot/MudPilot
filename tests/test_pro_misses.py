"""'pro' is only given up on after 3 misses in a row (Dan, 2026-11-29: treasure digging, one 'You are stunned!' reply in
the Dark Pit was the day's 3rd miss — 'pro' went off for the session and every pit after stopped the loop)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.locate_cmd = "pro"
s = Session(st); s._no_log_file = True
s.world.paradigm = True   # (Paradigm's 'pro' — off Paradigm it's never sent, test_stock_abil)
b, gs = s.bot, s.state

b._locate_failed = 2
check("2 misses: still on", not b.locate_off())
gs.locate_ok += 1                       # a 'pro' answer understood
check("an understood answer starts the count again", not b.locate_off() and b._locate_failed == 0)
b._locate_failed = 3
check("3 misses in a row: off", b.locate_off())
b.resume = {"kind": "loop"}
try:
    b.rego()
except Exception:
    pass
check("Rego gives 'pro' another go", not b.locate_off())

# a miss while stunned doesn't count
b._locate_failed = 0
b._locate_at = time.time() - 30; b._locate_seen = gs.locate_ok; b._unsure_since = time.time() - 10
b._stun_seen = time.time() - 2
gs.candidates = []; gs.in_combat = False
class V: name = "Dark Pit"
gs.view = V()
b.in_deadly = lambda: False
b.x.stunned = lambda: False
sent = []; b.send = lambda c, *a, **k: sent.append(c)
b.maybe_locate()
check(f"'pro' that came back 'You are stunned!' isn't a miss (failed={b._locate_failed})", b._locate_failed == 0)
b.x.stunned = lambda: True
sent.clear(); b._locate_at = time.time() - 30
check("no 'pro' while stunned", not b.maybe_locate() and "pro" not in sent)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
