"""Launcher fixes from the 2026-11-29 bug hunt: one install at a time on a shared install (two characters closing
together broke each other's installs), a skipped (crashed) version is skipped for every character on the install,
a resume note survives a long hold and a crash roll-back, and __init__.py goes in last."""
import os, sys, json, time, tempfile, zipfile, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import launcher as L
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

tmp = tempfile.mkdtemp()
dl = os.path.join(tmp, "Downloads")
root = os.path.join(dl, "MudPilot", "MudPilot")
os.makedirs(os.path.join(root, "mudpilot"))
for d in ("data", "data-PVE"):
    os.makedirs(os.path.join(root, d, "control"))
open(os.path.join(root, "mudpilot", "__init__.py"), "w").write('__version__ = "0.8.70"\n')
open(os.path.join(root, "mudpilot", "app.py"), "w").write("old\n")
L.ROOT = root
L.CONTROL = os.path.join(root, "data", "control")
logs = []
L.log = lambda m: logs.append(m)

def mkzip(ver):
    p = os.path.join(dl, f"MudPilot-{ver}.zip")
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("MudPilot/mudpilot/__init__.py", f'__version__ = "{ver}"\n')
        z.writestr("MudPilot/mudpilot/app.py", "new\n")
        z.writestr("MudPilot/mudpilot/zz.py", "last\n")
    return p

# ---- install lock: a second launcher waits for the first, and never installs over it
zp = mkzip("0.8.71")
lock = os.path.join(root, L.INSTALL_LOCK)
check("a fresh lock is taken", L._take_lock(root) and os.path.exists(lock))
check("…and a second can't take it", not L._take_lock(root))
done = []
def other():
    done.append(L.install("0.8.71", zp, root))
th = threading.Thread(target=other)
th.start()
time.sleep(1.5)
check("the second install waits while the first holds the lock", th.is_alive()
      and L.installed_version(root) == "0.8.70")
L._drop_lock(root)
th.join(10)
check("…and gives up the install to the first one (no double install)", done == [False])
check("a lock left by a gone launcher is stale", (open(lock, "w").write("999999") or True) and L._lock_stale(lock))
check("…and is taken over", L._take_lock(root))
L._drop_lock(root)
old = time.time() - L.LOCK_STALE - 5
open(lock, "w").write(str(os.getpid())); os.utime(lock, (old, old))
check("an old lock is stale even with a live pid", L._lock_stale(lock))
os.remove(lock)

# ---- __init__.py last: stopped part way, the install still reads as the old version
seen_ver = []
real_replace = os.replace
def spy(a, b):
    if b.endswith("zz.py"):
        seen_ver.append(L.installed_version(root))
    return real_replace(a, b)
os.replace = spy
r = L.install("0.8.71", zp, root)
os.replace = real_replace
check(f"installs ({r}, {L.installed_version(root)})", r and L.installed_version(root) == "0.8.71")
check(f"the version is written last ({seen_ver})", seen_ver == ["0.8.70"])
check("the lock is gone after an install", not os.path.exists(lock))

# ---- a skipped version is skipped for every character on the install
L.use_data("")
L.CONTROL = os.path.join(root, "data", "control")
L._skip("0.8.72", root)
L.CONTROL = os.path.join(root, "data-PVE", "control")
mkzip("0.8.72")
check("another character on the install skips it too", "0.8.72" in L._skipped(root) and L.find_newer(root) is None)

# ---- a hold doesn't use up the resume note's 30 minutes
L.CONTROL = os.path.join(root, "data", "control")
rp = os.path.join(L.CONTROL, "resume.json")
json.dump({"t": time.time() - 20 * 60, "walking": True, "path_file": "loop.mp"}, open(rp, "w"))
L._resume_age(15 * 60)
t = json.load(open(rp))["t"]
check(f"held 15 min → the note is 5 min old ({(time.time() - t) / 60:.1f})", 4 * 60 < time.time() - t < 6 * 60)
L._resume_age(60 * 60)
check("…never newer than now", json.load(open(rp))["t"] <= time.time())
check("…other keys kept", json.load(open(rp))["path_file"] == "loop.mp")
hold = os.path.join(L.CONTROL, "hold")
check("no hold → 0 s held, note untouched", L.wait_hold() == 0.0)

# ---- a crash right after an install: rolled back, and the resume note is put back
open(os.path.join(root, "mudpilot", "__init__.py"), "w").write('__version__ = "0.8.70"\n')
os.remove(os.path.join(dl, "MudPilot-0.8.72.zip"))
note = {"t": time.time(), "walking": True, "connected": True, "path_file": "loop.mp"}
json.dump(note, open(rp, "w"))
calls = []
def crash():
    os.remove(rp)                                # MudPilot read it (and deleted it), then crashed
    return 1
L.run_mudpilot = crash
L._relaunch = lambda *a: calls.append(a)
L.find_newer = lambda root=root: None
os.makedirs(os.path.join(root, ".mp-prev", "mudpilot"), exist_ok=True)
L.main(["--relaunched", "--installed", "0.8.71", "0.8.70"])
check(f"rolled back and relaunched ({calls})", calls == [()])
check("the resume note is back for the rolled-back version", os.path.exists(rp)
      and json.load(open(rp)).get("path_file") == "loop.mp")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
