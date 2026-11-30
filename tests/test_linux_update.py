"""Bug hunt 2026-11-30: a Linux player on 0.8.227.16 clicked Update for 0.8.227.17 — it downloaded, restarted, and
was still on .16. Compiled, updater.py is app/<version>/mudpilot/updater.py, so the zip was saved in app/, where the
launcher never looks. Fake Linux compiled install + fake GitHub release; the whole Update → restart → install path.
(Run under WSL/Linux it also checks the 'can run' bits survive the unzip.)"""
import io, json, os, re, shutil, stat, sys, tempfile, zipfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import updater as U
from mudpilot import launcher as L
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

OLD, NEW = "0.8.227.16", "0.8.227.17"
tmp = tempfile.mkdtemp()
dl = os.path.join(tmp, "Downloads")
root = os.path.join(dl, "MudPilot")                       # the install: Downloads/MudPilot/app/<ver>/MudPilot
appdir = os.path.join(root, "app", OLD)
os.makedirs(appdir)                                     # (no mudpilot/ beside it: Windows would see one name)
open(os.path.join(appdir, "MudPilot"), "w").close()
os.chmod(os.path.join(appdir, "MudPilot"), 0o755)

# a compiled Linux build, as the launcher (FROZEN, LINUX) sees it; updater.py's own folder is app/<ver>/ as compiled
L.FROZEN, L.LINUX, L.EXE_NAME = True, True, "MudPilot"
L.ZIP_RE = re.compile(r"^MudPilot-(\d+(?:\.\d+)+)-linux\.zip$", re.I)
L.ROOT, L.APPS = root, os.path.join(root, "app")
L.CONTROL = os.path.join(tmp, "data", "control")
L.running_version = lambda: OLD
logs = []
L.log = logs.append
U.ROOT = appdir
U.LINUX, U.MAC, U.__version__ = True, False, OLD
U.frozen = lambda: True

check(f"Update saves beside the install, where the launcher looks ({U.download_dir()})",
      os.path.normcase(U.download_dir()) == os.path.normcase(dl))
check("…not in app/ (what 0.8.227.16 did)", os.path.normcase(U.download_dir()) != os.path.normcase(os.path.join(root, "app")))

# the release zip: 0755 programs, 0644 libraries (as build.py makes them)
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
    for name, body, mode in ((f"MudPilot/app/{NEW}/version.txt", NEW + "\n", 0o644),
                             (f"MudPilot/app/{NEW}/MudPilot", "#!/bin/sh\necho new\n", 0o755),
                             (f"MudPilot/app/{NEW}/libtk8.6.so", "lib", 0o644),
                             ("MudPilot/MudPilot", "#!/bin/sh\necho starter\n", 0o755)):
        zi = zipfile.ZipInfo(name)
        zi.create_system, zi.external_attr = 3, (stat.S_IFREG | mode) << 16
        z.writestr(zi, body)
data = buf.getvalue()
base = f"https://github.com/MudPilot/MudPilot/releases/download/v{NEW}/"
assets = [{"name": n, "browser_download_url": base + n, "size": len(data)} for n in
          (f"MudPilot-{NEW}.zip", f"MudPilot-{NEW}-linux.zip", f"MudPilot-{NEW}-mac-arm64.zip")]
rel = json.dumps({"tag_name": "v" + NEW, "html_url": "", "body": "notes", "assets": assets}).encode()

class R(io.BytesIO):
    headers = {"Content-Length": str(len(data))}
    def __enter__(self): return self
    def __exit__(self, *a): return False
real = U.urllib.request.urlopen
U.urllib.request.urlopen = lambda req, timeout=0: R(rel if req.full_url == U.API else data)
try:
    info = U.check()
    check(f"the Linux zip is picked, not the Windows/Mac one ({info and info['asset']})",
          info and info["asset"] == base + f"MudPilot-{NEW}-linux.zip")
    path = U.download(info)
finally:
    U.urllib.request.urlopen = real
check(f"downloaded to {os.path.relpath(path, tmp)}", os.path.dirname(path) == dl and os.path.exists(path))

# restart: the launcher finds it, installs it, reopens on it
new = L.find_newer()
check(f"launcher finds the download ({new})", new and new[0] == NEW)
check("…and installs it", new and L.install(*new))
check(f"newest app folder is {NEW} ({L.newest_app()})", L.newest_app() == NEW)
ran = []
real_popen = L.subprocess.Popen
L.subprocess.Popen = lambda cmd, **k: ran.append(cmd)
try:
    L._relaunch("--installed", NEW, OLD)
finally:
    L.subprocess.Popen = real_popen
check(f"relaunch opens the new one ({ran and os.path.relpath(ran[0][0], root)})",
      ran and os.path.normcase(ran[0][0]) == os.path.normcase(os.path.join(root, "app", NEW, "MudPilot")))
if os.name != "nt":
    x = lambda p: os.stat(p).st_mode & 0o777
    check(f"Linux: the program keeps its 'can run' bit ({oct(x(os.path.join(root, 'app', NEW, 'MudPilot')))})",
          x(os.path.join(root, "app", NEW, "MudPilot")) == 0o755)
    check("Linux: the starter on top too", x(os.path.join(root, "MudPilot")) == 0o755)
    check("Linux: a library stays 0644", x(os.path.join(root, "app", NEW, "libtk8.6.so")) == 0o644)
else:
    print("(skipped the 'can run' bit checks: Windows — run this under WSL for those)")
shutil.rmtree(tmp, ignore_errors=True)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
