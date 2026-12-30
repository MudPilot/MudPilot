"""12-29, a player's install in C:\\Program Files (x86)\\MudPilot: the update download went beside the install —
'Permission denied: C:\\Program Files (x86)\\MudPilot-0.8.327.zip.part'. A folder above the install we can't write
in: the zip goes in the install folder itself, and the launcher finds (and later prunes) it there."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import updater, launcher
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

top = tempfile.mkdtemp(prefix="mp_pf_")
root = os.path.join(top, "MudPilot")
os.makedirs(root)
updater.install_dir = lambda: root
check("parent writable: zip beside the install, as before", updater.download_dir() == top)
real = updater._writable
updater._writable = lambda d: os.path.normcase(d) != os.path.normcase(top)
check("parent protected: zip in the install folder", updater.download_dir() == root)
updater._writable = real
check("a real folder probe works", updater._writable(root))
launcher.installed_version = lambda r=None: "0.8.326"
launcher._skipped = lambda r=None: set()
open(os.path.join(root, "MudPilot-0.8.327.zip"), "wb").close()
best = launcher.find_newer(root)
check(f"launcher finds the zip in the install folder ({best})", best and best[0] == "0.8.327")
print("ALL PASS" if ok else "SOME FAILED")
sys.stdout.flush()
os._exit(0 if ok else 1)
