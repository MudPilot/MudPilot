"""(12-10) 'who' once a connect when entering the realm (fills Game Data → Players), not mid-fight, not twice."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st)
sent = []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = T()
s._connected_at = time.time() - 1
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
def run(secs):
    end = time.time() + secs
    while time.time() < end:
        s.poll(); time.sleep(0.05)
check("on by default", st.who_on_entry is True)
s._line([("[HP=100/MA=50]:", Style())])
run(0.3)
check(f"not straight away ({sent})", "who" not in sent)
run(2.2)
check(f"who sent once in the realm ({sent})", sent.count("who") == 1)
s._entered = False
s._line([("[HP=100/MA=50]:", Style())])
run(2.5)
check("not again on the same connect", sent.count("who") == 1)
s._connected_at = time.time(); s._entered = False; sent.clear()
s.state.in_combat = True
s._line([("[HP=100/MA=50]:", Style())])
run(2.5)
check(f"held while fighting ({sent})", "who" not in sent)
s.state.in_combat = False
run(5.5)
check(f"sent once the fight's over ({sent})", sent.count("who") == 1)
st.who_on_entry = False
s._connected_at = time.time(); s._entered = False; sent.clear()
s._line([("[HP=100/MA=50]:", Style())])
run(2.5)
check("off = never", "who" not in sent)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
