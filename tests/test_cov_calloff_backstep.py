"""Coverage (bug hunt 2026-11-29): Automation.call_off_goto / called_off (a Go to nobody needs any more never starts),
backstep (one step back the way you came), _boxed_in, and comeback._room_from_megamud (a MegaMUD @where answer →
the room: only one fits / our own trail / nearest)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from types import SimpleNamespace as NS
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
sent = []
b.send = lambda c, *a, **k: sent.append(c)

# ---- call_off_goto
T = (1, 3)
b._pending_goto = (T, None)
b._pending_abil = (frozenset({T}), None)               # an area Go to: left alone
b._goto_retry = {"args": [list(T)]}
b._goto_after_who = (T, 1)
b._await_inv = (NS(title="Go to Estwall Street"), 1)
b._goto_target = T
stopped = []
real_stop = b.stop
b.stop = lambda why="": stopped.append(why)
b.walking, b.path = True, NS(title="Go to Estwall Street")
b.call_off_goto([1, 3], "they're back")
check("pending Go to dropped", b._pending_goto is None and b._goto_retry is None and b._goto_after_who is None
      and b._await_inv is None)
check("an area Go to isn't touched", b._pending_abil is not None)
check("walking Go to stopped", stopped and "they're back" in stopped[0])
check("called_off: yes for that room", b.called_off((1, 3)) and b.status == "Idle")
check("called_off: no for another / an area", not b.called_off((1, 4)) and not b.called_off({(1, 3)}))
b._called_off = (T, time.time() - b.CALL_OFF_SECS - 1, "old")
check("called_off wears off", not b.called_off(T) and b._called_off is None)
stopped.clear()
b.path = NS(title="Loop: Glades")
b.call_off_goto(T, "x")
check("a loop isn't stopped", not stopped)
b.stop, b.walking, b.path = real_stop, False, None

# ---- backstep
g.candidates = [(1, 1)]
g.history.clear()
check("backstep: no history", not b.backstep())
g.history.extend([(1, 4), (1, 3), (1, 1)])
check("backstep: back north to 1/3", b.backstep() and sent[-1] == "n")
g.history.clear(); g.history.extend([(5, 5), (1, 1)])
check("backstep: no exit leads back", not b.backstep())
g.history.clear(); g.history.extend([(1, 3), (1, 1), (1, 1)])
check("backstep: skips standing still", b.backstep() and sent[-1] == "n")

# ---- _boxed_in
check("Town Gates aren't boxed in", not b._boxed_in((1, 1)))
check("a room not on the map is", b._boxed_in((999, 1)))

# ---- comeback._room_from_megamud
cb = s.comeback
check("one room fits", cb._room_from_megamud("{Town Gates (Exits: N, S, E, W)}") == (1, 1))
check("not a where answer", cb._room_from_megamud("hello there") is None)
g.candidates = []
check("look-alikes and we don't know where we are: none", cb._room_from_megamud("Estwall Street (Exits: N, S)") is None)
g.candidates = [(1, 1)]
g.history.clear(); g.history.extend([(1, 97), (1, 100), (1, 1)])
check("our own trail wins", cb._room_from_megamud("Estwall Street (Exits: N, S)") == (1, 100))
g.history.clear()
r = cb._room_from_megamud("Estwall Street (Exits: N, S)")
check(f"no trail: the nearest ({r})", r in ((1, 3), (1, 100)))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
