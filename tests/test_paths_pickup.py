"""12-24 (Dan): loop files copied into the paths folder while MudPilot runs weren't in the Loop list until a restart
or an import. Session.pick_up_new_paths finds them and adds them (matched to MME rooms like an import)."""
import os, sys, time, shutil, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
d = tempfile.mkdtemp()
type(s).paths_dir = property(lambda self: d)
s.paths = []
loop = """[Tiny loop][Test]
[TINY:Somewhere:Somewhere]
04100504:04100504:2:-1:0:::
04100504:0000:nw
DD501040:0000:se
"""
open(os.path.join(d, "TINYLOOP.mp"), "w", encoding="latin-1").write(loop)
def drain(secs=20):
    t = time.time()
    while time.time() - t < secs:
        while not s._bg.empty():
            s._bg.get_nowait()()
        if not getattr(s, "_paths_scanning", False) and not s.paths_busy and s.paths:
            return
        time.sleep(0.05)
t0 = time.time()
while s.paths_busy and time.time() - t0 < 60:      # (start-up's own matching: the pickup waits its turn)
    while not s._bg.empty():
        s._bg.get_nowait()()
    time.sleep(0.05)
s.paths = []
s._paths_loaded = False
s.pick_up_new_paths()
check("paths never loaded: nothing picked up", not s.paths and not getattr(s, "_paths_scanning", False))
s._paths_loaded = True
s.pick_up_new_paths(); drain()
check(f"a dropped-in loop shows up ({[p.title for p in s.paths]})", any(p.title == "Tiny loop" for p in s.paths))
n = len(s.paths)
s.pick_up_new_paths(); time.sleep(0.5)
while not s._bg.empty():
    s._bg.get_nowait()()
check("nothing new: nothing added twice", len(s.paths) == n and not s.paths_busy)
s._paths_scan_at = time.time() - 61
s.poll()
check("Session.poll looks again after a minute", time.time() - s._paths_scan_at < 5)
shutil.rmtree(d, ignore_errors=True)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
