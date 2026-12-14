"""Dan 12-14: "mudpilot doesn't do well with someone leaving the party intentionally… Maybe an @forget should be utilized
similar to megamud. That just tells the party leader to forget about the person that left so it quits inviting and
wanting them to join the party again." The leader drops whoever sends @forget; typing 'leave' sends it for you."""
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
def mk(me):
    st = config.Settings(); st.save = lambda: None; st.my_name = me
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
    s.telnet = Tel(); s._entered = True
    s.log = lambda m, *a, **k: None
    return s
# the leader
L = mk("Miserable")
L.state.party = {"Miserable": {}, "Buddy": {}, "Tommy": {}}
cb = L.comeback
cb.missing["Buddy"] = time.time()
r = L.remote.c_forget("Buddy", "")
check("@forget from Buddy: forgotten", cb.is_dismissed("Buddy") and "Buddy" not in cb.missing)
check("…not Tommy", not cb.is_dismissed("Tommy"))
check("…answering their @comeback is off", L.remote.c_comeback("Buddy", "") is None)
L.telnet.sent.clear()
L.remote._here = lambda n: True
L.remote.c_invite("Buddy", "")
check(f"Buddy asks back in (@invite): invited and remembered again ({L.telnet.sent})",
      any(x.startswith("invite Buddy") for x in L.telnet.sent) and not cb.is_dismissed("Buddy"))
L.remote.c_forget("Miserable", "tom")
check("'@forget tom' from the leader's side forgets Tommy", cb.is_dismissed("Tommy"))
check("@forget is in the help list and members may send it", "@forget" in L.remote.MEMBER_OK)
# the member: typing 'leave' tells the leader
M = mk("Buddy")
M.state.party = {"Miserable": {}, "Buddy": {}}
M.bot.x.leader = lambda: "Miserable"
M.send("leave")
check(f"typed 'leave' sends '/Miserable @forget' first ({M.telnet.sent})",
      "/Miserable @forget" in M.telnet.sent and M.telnet.sent.index("/Miserable @forget") < M.telnet.sent.index("leave"))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
