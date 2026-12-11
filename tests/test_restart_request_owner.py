"""A report, 2026-12-09: two MudPilots were open on one character's folder (the second opened 'anyway'). The first
clicked Update — 'restarting at a safe moment' — but the second took its restart.request, restarted itself, and the
first sat on the old version. In-app requests now carry the asking MudPilot's pid; another running MudPilot leaves
them alone. Requests with no pid (the desktop's minipc.py / rollout) work for whoever runs here, as before."""
import os, sys, subprocess, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, control
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Grimor"
s = Session(st)
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): self.connected = False
s.telnet = T()
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

os.environ["MUDPILOT_LAUNCHER"] = "1"
tmp = tempfile.mkdtemp()
box = control.ControlBox(s, folder=os.path.join(tmp, "control"))
s.control = box
fired = []
box.on_restart = lambda: fired.append(1)
req = os.path.join(box.dir, "restart.request")
def tick():
    box._next_check = 0; box.tick()

other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
try:
    time.sleep(0.3)
    with open(req, "w") as f:
        f.write(f"Update button{chr(10)}pid={other.pid}{chr(10)}")
    tick(); tick()
    check("another running MudPilot's request: not taken", not fired and os.path.exists(req))
finally:
    other.kill(); other.wait()
tick()
check("…its MudPilot gone: taken as before", fired == [1] and not os.path.exists(req))

fired.clear(); box._asked_at = 0
check("restart_for_update writes our own pid", box.restart_for_update("9.9.9")
      and f"pid={os.getpid()}" in open(req).read())
tick()
check("our own request: restart", fired == [1] and not os.path.exists(req))

fired.clear(); box._asked_at = 0
open(req, "w").close()
tick()
check("a desktop request (no pid): restart", fired == [1] and not os.path.exists(req))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
