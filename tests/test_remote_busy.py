"""Remote commands while MudPilot is busy (remote hunt 2026-11-29): a Go to still being worked out / waiting on 'i',
Hands off, our own @wait standing, a route question open when @stop comes."""
import os, sys, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
st.remote_players = {"Dan": ["query", "location", "move", "party"]}
s = Session(st); s._no_log_file = True
sent = []
class FakeTel:
    connected = True
    def send_line(self, x): sent.append(x)
    events = __import__("queue").Queue()
    def close(self): pass
s.telnet = FakeTel()
s.tk_after = None
b, rc = s.bot, s.remote
def tell(msg):
    rc._recent.clear(); sent.clear()
    s._line([(f"Dan telepaths: {msg}", Style())])
    return [x for x in sent if x.startswith("/Dan")]

# a Go to being worked out on the planner's thread
b.last_loop_mp = lambda: type("MP", (), {"title": "Rotting Glade"})()
b._planning = True
out = tell("@status")
check(f"@status while planning says so ({out})", any("working out a route" in x for x in out))
for cmd in ("@loop rotting glade", "@rego", "@reloop", "@summon 1 3"):
    out = tell(cmd)
    check(f"{cmd} while planning: busy ({out})", any("busy working out" in x for x in out))
b._planning = False

# a Go to parked on 'i': @rego doesn't start a second trip
b._pending_goto = ((1, 3), None, None, 0, 0)
out = tell("@rego")
check(f"@rego while a Go to waits on 'i': already moving ({out})", any("already moving" in x for x in out))
out = tell("@status")
check(f"@status while parked: about to set off ({out})", any("about to set off" in x for x in out))
b.drop_parked()

# @waiting: our own @wait (confused) still stands -> no @ok
b.x._hold_reasons = {"ailment"}
s.state.resting = False; s.state.in_combat = False
tell("@waiting")
check(f"@waiting while confused: no @ok ({sent})", not any(x.endswith("@ok") for x in sent))
b.x._hold_reasons = set()
tell("@waiting")
check(f"@waiting when ready: @ok ({sent})", any(x == "/Dan @ok" for x in sent))

# Hands off + @rego: it goes, and says so
st.hands_off = True
b.resume = {"target": (1, 3)}
b.rego = lambda: True
out = tell("@rego")
check("@rego switches Hands off off", not st.hands_off)
check(f"@rego answered ({out})", any("carrying on to 1/3" in x for x in out))
b.resume = None

# @stop answers an open route question No, so the planner isn't held 90 s
ev = threading.Event()
rc._route_q = {"sender": "dan", "ev": ev, "v": True, "t": 0}
tell("@stop")
check("@stop releases the route question", ev.is_set() and rc._route_q["v"] is False)
rc._route_q = None

# a @goto stopped while it was worked out: not "can't go: no route"
def fake_goto(key, ask=None):
    b.drop_parked()
    b.no_route_msg = ""
    return False
b.goto = fake_goto
rc._channel = "telepath"
sent.clear()
rc._goto_bg("Dan", (1, 3), "somewhere (1/3)")
check(f"stopped @goto says so ({sent})", any("stopped before it set off" in x for x in sent)
      and not any("no route" in x for x in sent))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
