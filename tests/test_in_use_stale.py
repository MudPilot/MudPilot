"""A report, 2026-12-09: a character that wasn't running showed 'already open' in the character picker. The in-use
mark was left behind and its PID belonged to another program by then. launcher.folder_in_use now also checks the
process started before it wrote the mark and, for a mark over 5 minutes old, that MudPilot is still writing
status.json (or it's held / an install is going). Its own process, a dead PID or no mark: not in use."""
import os, sys, json, time, tempfile, subprocess
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import launcher as L
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

tmp = tempfile.mkdtemp()
L.ROOT = tmp
data = os.path.join(tmp, "data-Qz")
ctl = os.path.join(data, "control")
os.makedirs(ctl)
def mark(pid, t):
    with open(os.path.join(ctl, L.IN_USE), "w") as f:
        json.dump({"pid": pid, "t": t}, f)
def status(age):
    p = os.path.join(ctl, "status.json")
    if age is None:
        if os.path.exists(p): os.remove(p)
        return
    open(p, "w").write("{}")
    os.utime(p, (time.time() - age, time.time() - age))

check("no mark: not in use", not L.folder_in_use(data))
mark(os.getpid(), time.time())
check("our own mark: not in use", not L.folder_in_use(data))
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
try:
    time.sleep(0.5)
    mark(child.pid, time.time())
    check("live process that wrote it just now: in use", L.folder_in_use(data))
    if sys.platform.startswith("win"):
        st = L._pid_started(child.pid)
        check(f"process start time read ({st and round(time.time() - st, 1)} s ago)", st and abs(time.time() - st) < 30)
        mark(child.pid, time.time() - 3600)
        check("PID reused (process started after the mark): not in use", not L.folder_in_use(data))
    real = L._pid_started
    L._pid_started = lambda pid: None                     # (an old process: the start time can't rule it out)
    mark(child.pid, time.time() - 3600)
    status(5)
    check("old mark, status.json fresh: in use", L.folder_in_use(data))
    status(900)
    check("old mark, status.json 15 min old: not in use", not L.folder_in_use(data))
    status(None)
    check("old mark, no status.json: not in use", not L.folder_in_use(data))
    open(os.path.join(ctl, "hold"), "w").close()
    check("…but held (launcher waiting): in use", L.folder_in_use(data))
    os.remove(os.path.join(ctl, "hold"))
    open(os.path.join(tmp, L.INSTALL_LOCK), "w").close()
    check("…or an update installing: in use", L.folder_in_use(data))
    os.remove(os.path.join(tmp, L.INSTALL_LOCK))
    L._pid_started = real
finally:
    child.kill(); child.wait()
mark(child.pid, time.time())
check("process gone: not in use", not L.folder_in_use(data))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
