"""Dan, 2026-12-05 (party, Negative Power Plane): Goto 13/13 picked by mistake needed a runic key (fallen angel, 8/1040,
244 rooms away). Stop, Goto 13/354 (already there), Rego, then the Tidepool loop picked — and the party still went for
the key: Rego kept aiming at 13/13, and Rego's Go to, still being worked out, came back a second after the loop
started. A comeback on the way then forgot the Go to the errand was for, so they stood at 8/1040 for 10 hours.
  - your own Go to clears Rego's target and any errand
  - a loop you pick drops anything parked / being worked out (Rego's Go to never starts)
  - a comeback mid-errand carries on to where the errand was for"""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
b, g, cb = s.bot, s.state, s.comeback
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


P = type("P", (), {})
loop = P(); loop.title, loop.steps = "Tidepool (Full)-13 503", []
errand = {"todo": [{"num": 1, "kind": "farm", "room": (8, 1040), "what": "drop: fallen angel 100%"}],
          "then": (P(), None), "target": (13, 13), "after": None, "at": None, "tries": 0}
errand["then"][0].title, errand["then"][0].steps = "Go to 13/13 Temple Hallway", []

# 1. your own Go to (already standing there) — Rego no longer goes back to 13/13
g.candidates = [(13, 354)]
b.resume = {"path": None, "loop": None, "after": None, "target": (13, 13)}
b.errands.active = dict(errand)
b._goto_by_next = "app.<lambda>"
b.goto((13, 354))
check(f"your Go to: Rego's old target gone ({b.resume})", b.resume is None)
check("…and the old errand dropped", b.errands.active is None)

# 2. a loop you pick: Rego's Go to still being worked out never starts
b.resume = {"path": None, "loop": None, "after": None, "target": (13, 13)}
b._await_inv = (errand["then"][0], None, g.inv_seq, time.time())
b.errands.active = dict(errand)
seq0 = b._stop_seq if hasattr(b, "_stop_seq") else 0
b.user_walk()
check("loop picked: the parked Go to is dropped", b._await_inv is None and b.resume is None and b.errands.active is None)
check("…and one on the planner's thread won't start", b._stopped_since(seq0))

# 3. comeback while on the key errand: afterwards on to 13/13, not just to the key room
b.errands.active = dict(errand)
b.walking, b.loop, b._goto_target, b.after_goto = True, None, (8, 1040), None
b.path = P(); b.path.title, b.path.steps = "Go to 8/1040 Negative Power Plane", []
cb.fetch = None
cb._ask_where("Revolution", ask=False)
check(f"comeback mid-errand: back = the errand's Go to ({cb.fetch['back']})",
      cb.fetch["back"] == ("goto", (13, 13), None))
b.errands.active = None
cb.fetch = None
cb._ask_where("Revolution", ask=False)
check(f"…no errand: back = the Go to it was on ({cb.fetch['back']})", cb.fetch["back"] == ("goto", (8, 1040), None))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
