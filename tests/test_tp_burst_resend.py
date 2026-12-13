"""12-13: a burst of four @have answers — the game said '--- Telepath Not Sent ---' to three, and only the last was
sent again ('{yes: potion of levitation}' never reached the leader, who then wouldn't walk). Every refused telepath is
sent again, once, spaced out. Also 'Miserable just gave you log raft.' marks the pack changed (the member answered
'{no log raft}' two seconds after getting it)."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def __init__(self): self.sent = []
    def send_line(self, x): self.sent.append(x)
    def close(self): pass
st = config.Settings(); st.save = lambda: None; st.my_name = "Dimebag"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet = Tel(); s._entered = True
b = s.bot
msgs = ["/Miserable {no log raft}", "/Miserable {yes: potion of levitation}", "/Miserable {no wooden skiff}",
        "/Miserable {no silverbark canoe}"]
for m in msgs:
    s.send(m, from_bot=True)
for res in ("--- Telepath Sent to Miserable ---", "--- Telepath Not Sent ---", "--- Telepath Not Sent ---",
            "--- Telepath Not Sent ---"):
    b.note_line(res)
q = [getattr(b, "_tp_resend", None)] + list(getattr(b, "_tp_resend_q", []))
cmds = [x[0] for x in q if x]
check(f"all three refused ones queued, in order ({cmds})", cmds == msgs[1:])
times = [x[1] for x in q if x]
check("spaced out (not all at once)", all(b2 - a2 >= 0.9 for a2, b2 in zip(times, times[1:])))
# play them out
s.telnet.sent.clear()
for _ in range(3):
    if b._tp_resend:
        b._tp_resend = (b._tp_resend[0], time.time() - 0.1)
    elif getattr(b, "_tp_resend_q", None):
        b._tp_resend_q[0] = (b._tp_resend_q[0][0], time.time() - 0.1)
    try:
        b.tick()
    except Exception:
        pass
check(f"…and sent again ({s.telnet.sent})", all(m in s.telnet.sent for m in msgs[1:]))
check("the delivered one isn't resent", msgs[0] not in s.telnet.sent)
rm = s.remote
rm._inv_dirty = False
rm.feed_line("Miserable just gave you log raft.")
check("'just gave you' marks the pack changed (re-read before answering @have)", getattr(rm, "_inv_dirty", False))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
