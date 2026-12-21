"""Hunt 12-20 (update): two launcher install bugs seen in R:'s launcher logs.

1. A compiled update whose app\\<ver>.part folder can't be renamed for a moment ('[WinError 5] Access is denied',
   12-09 19:24 and 12-19 13:31 — a virus scanner still reading the new exe) was dropped at once: MudPilot reopened on
   the old version and needed another restart. The rename is now tried a few times.
2. A launcher of the other kind (an old MudPilot.bat source copy on a compiled install, R: 12-07) called the good
   compiled zips 'not ours' and put them in the install-wide skip list the compiled characters read too. A zip of the
   other build is now refused without being skipped; a zip that really isn't ours is still skipped."""
import os, sys, shutil, tempfile, zipfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot import launcher as L
ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n)


tmp = tempfile.mkdtemp()
root = os.path.join(tmp, "MudPilot")
os.makedirs(os.path.join(root, "app", "0.8.160"))
open(os.path.join(root, "app", "0.8.160", "MudPilot.exe"), "w").close()
L.ROOT, L.APPS = root, os.path.join(root, "app")
L.CONTROL = os.path.join(root, "data", "control")
logs = []
L.log = lambda m: logs.append(m)
L.time.sleep = lambda s: None          # (the retry's waits)


def frozen_zip(v):
    p = os.path.join(tmp, f"MudPilot-{v}.zip")
    with zipfile.ZipFile(p, "w") as z:
        z.writestr(f"MudPilot/app/{v}/version.txt", v + "\n")
        z.writestr(f"MudPilot/app/{v}/MudPilot.exe", "exe " + v)
        z.writestr("MudPilot/MudPilot.exe", "starter " + v)
    return p


def source_zip(v):
    p = os.path.join(tmp, f"src-{v}.zip")
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("MudPilot/mudpilot/__init__.py", f'__version__ = "{v}"\n')
    return p


def junk_zip(v):
    p = os.path.join(tmp, f"junk-{v}.zip")
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("MudPilot/readme.txt", "hello")
    return p


# ---- 1. the .part rename is retried
L.FROZEN = True
L.running_version = lambda: "0.8.160"
real_replace = os.replace
fails = {"n": 2}


def flaky_replace(a, b):
    if str(a).endswith(".part") and fails["n"] > 0:
        fails["n"] -= 1
        raise PermissionError(5, "Access is denied", a)
    return real_replace(a, b)


L.os.replace = flaky_replace
try:
    got = L.install("0.8.161", frozen_zip("0.8.161"))
finally:
    L.os.replace = real_replace
check(f"Access denied twice on the .part rename, then fine: installed ({got})", got)
check(f"…app\\0.8.161 is there ({L.app_versions()})", "0.8.161" in L.app_versions())
check("…no .part left", not os.path.exists(os.path.join(root, "app", "0.8.161.part")))
check("…not skipped", "0.8.161" not in L._skipped())

fails["n"] = 99
L.os.replace = flaky_replace
try:
    got = L.install("0.8.162", frozen_zip("0.8.162"))
finally:
    L.os.replace = real_replace
check(f"always denied: not installed ({got}), next start tries again (not skipped)",
      not got and "0.8.162" not in L._skipped())
check("…and the half-unpacked .part is cleaned up", not os.path.exists(os.path.join(root, "app", "0.8.162.part")))

# ---- 2. a zip of the other build: refused, never skipped
check("compiled launcher, source zip: refused", not L.install("0.8.163", source_zip("0.8.163")))
check(f"…not in the skip list ({sorted(L._skipped())})", "0.8.163" not in L._skipped())
check("compiled launcher, a zip that isn't ours: refused", not L.install("0.8.164", junk_zip("0.8.164")))
check("…and skipped, as before", "0.8.164" in L._skipped())

L.FROZEN = False
src = os.path.join(tmp, "src")
os.makedirs(os.path.join(src, "mudpilot"))
open(os.path.join(src, "mudpilot", "__init__.py"), "w").write('__version__ = "0.8.159"\n')
check("source launcher, compiled zip: refused", not L.install("0.8.170", frozen_zip("0.8.170"), root=src))
check(f"…not in the install's skip list ({sorted(L._skipped(src))})", "0.8.170" not in L._skipped(src))
check(f"…the log says why ({logs[-1][:90]!r})", "compiled" in logs[-1])
check("source launcher, a zip that isn't ours: refused", not L.install("0.8.171", junk_zip("0.8.171"), root=src))
check("…and skipped, as before", "0.8.171" in L._skipped(src))
check("source zips still install on a source install", L.install("0.8.172", source_zip("0.8.172"), root=src))

shutil.rmtree(tmp, ignore_errors=True)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
