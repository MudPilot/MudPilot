"""Dan, 2026-12-08: "Can the update function remove the previous zip automatically or we gonna have to keep deleting
them" — the launcher deletes update zips at or below the running version (launcher.prune_zips); newer ones, other
platforms' zips and anything that isn't ours stay."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import launcher as L
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

tmp = tempfile.mkdtemp()
dl = os.path.join(tmp, "Downloads")
root = os.path.join(dl, "MudPilot", "MudPilot")
os.makedirs(root)
L.ROOT = root
logs = []
L.log = lambda m: logs.append(m)
L.running_version = lambda: "0.8.227.57"
up = os.path.dirname(root)                       # Downloads\MudPilot (the other folder find_newer looks in)
names = {dl: ["MudPilot-0.8.227.55.zip", "MudPilot-0.8.227.57.zip", "MudPilot-0.8.227.58.zip",
              "MudPilot-0.8.227.50-linux.zip" if os.name == "nt" else "MudPilot-0.8.227.50-other.zip",
              "MudPilot-notes.zip", "holiday.zip"],
         up: ["MudPilot-0.8.227.40.zip"]}
for d, ns in names.items():
    for n in ns:
        open(os.path.join(d, n), "wb").write(b"x")
gone = L.prune_zips(root)
left = set(os.listdir(dl))
check(f"older and installed zips deleted ({sorted(gone)})",
      set(gone) == {"MudPilot-0.8.227.55.zip", "MudPilot-0.8.227.57.zip", "MudPilot-0.8.227.40.zip"})
check("a newer zip stays (not installed yet)", "MudPilot-0.8.227.58.zip" in left)
check("another platform's zip stays", any(n.startswith("MudPilot-0.8.227.50-") for n in left))
check("zips that aren't ours stay", {"MudPilot-notes.zip", "holiday.zip"} <= left)
check(f"said in the launcher log ({logs[-1:]})", logs and "Deleted 3 installed update zips" in logs[-1])
logs.clear()
check("nothing left to delete: nothing said", L.prune_zips(root) == [] and not logs)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
