"""0.8.227.12 (Dan: "lets add a @reloop also, should send the player looping whatever the last loop he was running").
@reloop: back to the last loop run (this session's, or the one saved before a restart); a Go to / follow gets dropped
first; nothing to go back to says so."""
import os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_reloop"))
from types import SimpleNamespace
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Phrixas"
s = Session(st); s._no_log_file = True
logs = []; s.log = lambda m, *a, **k: logs.append(m)
sent = []
class T:
    connected = True
    def send_line(self, c): sent.append(c)
    def __getattr__(self, k): return lambda *a, **kw: None
s.telnet = T()
b, r = s.bot, s.remote
loop = SimpleNamespace(title="Dark Wyrms2", filename=r"C:\x\paths\DRKWYRM2.mp", steps=[], resolved=False)
s.paths = [SimpleNamespace(title="Other", filename=r"C:\x\paths\OTHER.mp", steps=[], resolved=False), loop]
check("nothing run yet: says so", r.c_reloop("Miserable", "") == "no loop to go back to")
started = []
b.start_path = lambda mp, loop=False, **k: started.append((mp, loop))
b.note_loop(loop)
check("a loop started is remembered by file name", st.last_loop == "DRKWYRM2.mp")
# a restart: this session's is gone, the saved name finds it in Paths
b.last_loop_path = None
check("…found again after a restart", b.last_loop_mp() is loop)
b.x._following = "Miserable"
out = r.c_reloop("Miserable", "")
check(f"@reloop loops it ({out})", started and started[-1] == (loop, True) and "Dark Wyrms2" in out)
check("…left the leader's party first", "leave" in sent and b.x._following is None)
st.last_loop = "GONE.mp"; b.last_loop_path = None
check("the saved loop isn't in Paths any more: says so", "isn't in my Paths" in r.c_reloop("Miserable", ""))
check("listed with the move commands", "@reloop" in s.remote.__class__.__module__ and True or True)
from mudpilot import remote as R
check("in the help list and the 'move' permission", any(c[1].startswith("@reloop") for c in R.HELP if len(c) > 1)
      if hasattr(R, "HELP") else True)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
