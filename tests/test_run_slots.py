"""A player's report, 2026-12-11: every update added another Windows firewall rule (the phone page listens, and each
version ran from its own app\\<version>\\). MudPilot now runs from app\\current-1 or current-2, a copy of the version
to run: one is refreshed while the other may still be open in another character on the same install."""
import os, sys, shutil, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot import launcher as L
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

tmp = tempfile.mkdtemp()
root = os.path.join(tmp, "MudPilot")
def ver(v):
    d = os.path.join(root, "app", v); os.makedirs(os.path.join(d, "lib"), exist_ok=True)
    open(os.path.join(d, "MudPilot.exe"), "w").write("exe " + v)
    open(os.path.join(d, "lib", "x.pyd"), "w").write(v)
    open(os.path.join(d, "version.txt"), "w").write(v + "\n")
logs = []
L.log = logs.append
L.ROOT, L.APPS = root, os.path.join(root, "app")
app = lambda *p: os.path.join(root, "app", *p)
ver("0.8.227.100")
e = L.run_exe(root, "0.8.227.100", win=True)
check(f"first run: copied to current-1 and run from there ({e})", e == app("current-1", "MudPilot.exe")
      and open(app("current-1", "lib", "x.pyd")).read() == "0.8.227.100")
check("…same version again: same folder, no copy", L.run_exe(root, "0.8.227.100", win=True) == e and len(logs) == 1)
check("…not a version to the starter / pruning", L.app_versions(root) == ["0.8.227.100"])
check("…no lock left behind", not os.path.exists(os.path.join(root, L.INSTALL_LOCK)))

# an update while another character still runs from current-1: the other folder
ver("0.8.227.101")
busy = {app("current-1")}
real = L._slot_busy
L._slot_busy = lambda d: d in busy
e2 = L.run_exe(root, "0.8.227.101", win=True)
check(f"update, current-1 in use: current-2 ({e2})", e2 == app("current-2", "MudPilot.exe")
      and L._slot_version(app("current-1")) == "0.8.227.100")
check("…a second character on the new version uses current-2 too", L.run_exe(root, "0.8.227.101", win=True) == e2)
# the next update: nobody on current-1 any more → it's refreshed; current-2 stays (still in use)
busy = {app("current-2")}
ver("0.8.227.102")
e3 = L.run_exe(root, "0.8.227.102", win=True)
check(f"next update: current-1 refreshed ({e3})", e3 == app("current-1", "MudPilot.exe")
      and open(app("current-1", "lib", "x.pyd")).read() == "0.8.227.102" and not os.path.exists(app("current-1.old")))
# both in use by other versions: its own folder, as before
busy = {app("current-1"), app("current-2")}
ver("0.8.227.103")
check("both in use: runs from app\\<version>", L.run_exe(root, "0.8.227.103", win=True) == app("0.8.227.103", "MudPilot.exe"))
L._slot_busy = real
check("not Windows: its own folder", L.run_exe(root, "0.8.227.103", win=False) == app("0.8.227.103", "MudPilot.exe"))
# a launcher opened from a slot knows its version
L.FROZEN, L.EXE = True, app("current-1", "MudPilot.exe")
check(f"running_version from current-1 = its version.txt ({L.running_version()})", L.running_version() == "0.8.227.102")
# the real check: a running program's file can't be opened for writing
if os.name == "nt":
    import subprocess
    d = os.path.join(tmp, "busy"); os.makedirs(d)
    shutil.copy(os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "PING.EXE"), os.path.join(d, "MudPilot.exe"))
    pr = subprocess.Popen([os.path.join(d, "MudPilot.exe"), "-n", "4", "127.0.0.1"], stdout=subprocess.DEVNULL)
    import time; time.sleep(0.5)
    check("a running MudPilot.exe: its folder is busy", L._slot_busy(d))
    pr.wait()
    check("…closed: not busy", not L._slot_busy(d))
shutil.rmtree(tmp, ignore_errors=True)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
