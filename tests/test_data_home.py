"""0.8.227.16 (qzyphus's request): a fresh install keeps its characters in a standard home folder (Documents\\MudPilot,
~/MudPilot on Linux), asked at first run and remembered in a pointer file; an install that already has data\\ beside it
keeps using it, untouched; MUDPILOT_DATA_DIR still wins. Everything here runs in temp folders."""
import json, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from mudpilot import datahome
ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)

tmp = tempfile.mkdtemp(prefix="mp_datahome_")
pointer = os.path.join(tmp, "cfg", "datahome.json")
home = os.path.join(tmp, "home")
os.makedirs(home)
for k in ("MUDPILOT_DATA_DIR", "MUDPILOT_DATA_ROOT", "MUDPILOT_LAUNCHER"):
    os.environ.pop(k, None)
os.environ["MUDPILOT_HOME_POINTER"] = pointer
os.environ.pop("MUDPILOT_DEFAULT_HOME", None)
real = datahome.default_home()                            # (only looked at, never made)
want = os.path.join(os.path.expanduser("~"), "MudPilot") if sys.platform.startswith("linux") else None
check(f"the standard folder on this system: {real}", os.path.basename(real) == "MudPilot" and
      (real == want if want else os.path.basename(os.path.dirname(real)) in ("Documents", os.path.basename(
          os.path.expanduser("~"))) or "documents" in real.lower()))
default = os.path.join(home, "Documents", "MudPilot")
os.environ["MUDPILOT_DEFAULT_HOME"] = default             # the rest stays in the temp folder

def resolved(app_dir, **env):
    """config.DATA_DIR / launcher.DATA as a fresh MudPilot would work them out (they're set at import)."""
    import shutil
    pkg = os.path.join(app_dir, "mudpilot")              # the code sits in the install, as it does for real
    os.makedirs(pkg, exist_ok=True)
    for n in ("__init__.py", "config.py", "datahome.py", "launcher.py"):
        shutil.copy(os.path.join(ROOT, "mudpilot", n), pkg)
    e = {**os.environ, **env}
    code = ("import os,sys;sys.path.insert(0,%r);from mudpilot import config, launcher;"
            "print(config.DATA_DIR);print(launcher.DATA)" % app_dir)
    r = subprocess.run([sys.executable, "-c", code], env=e, capture_output=True, text=True, cwd=app_dir)
    out = r.stdout.split("\n")
    return out[0].strip(), (out[1].strip() if len(out) > 1 else r.stderr[-400:])

# ---------------------------------------------------------------- a fresh install: asked, then the home default
fresh = os.path.join(tmp, "fresh", "MudPilot")
os.makedirs(fresh)
check("fresh install, nothing chosen: needs the first-run question", datahome.needs_choice(fresh))

import tkinter as tk
from tkinter import ttk
_orig_mainloop = tk.Tk.mainloop
seen = {}
def click_ok(self, n=0):
    """stand in for the person: read the question, press OK on the folder it offers"""
    def walk(w):
        for c in w.winfo_children():
            yield c
            yield from walk(c)
    for w in walk(self):
        if isinstance(w, ttk.Label):
            seen.setdefault("labels", []).append(str(w.cget("text")))
        if isinstance(w, ttk.Entry):
            seen["entry"] = w.get()
    seen["title"] = self.title()
    for w in walk(self):
        if isinstance(w, ttk.Button) and str(w.cget("text")) == "OK":
            w.invoke()
            return
    self.destroy()
tk.Tk.mainloop = click_ok
try:
    got = datahome.ask_folder(fresh)
finally:
    tk.Tk.mainloop = _orig_mainloop
check(f"the question offers the standard folder ({seen.get('entry')})", seen.get("entry") == default)
check("the question says what it's for", any("Where should it keep your characters" in t for t in seen.get("labels", [])))
check(f"OK → the standard folder is chosen and made ({got})", got == default and os.path.isdir(default))
check("…and remembered in the pointer file", os.path.isfile(pointer) and
      json.load(open(pointer, encoding="utf-8"))["installs"][os.path.normcase(os.path.abspath(fresh))] == default)
check("asked once: the next start doesn't ask again", not datahome.needs_choice(fresh))
cfg, lau = resolved(fresh)
check(f"MudPilot and its launcher both use <home>\\data ({cfg})",
      cfg == os.path.join(default, "data") and lau == os.path.join(default, "data"))
check("nothing was put beside the install", not datahome.has_local_data(fresh))

# ---------------------------------------------------------------- an install from before: data\ beside it, untouched
old = os.path.join(tmp, "old", "MudPilot")
os.makedirs(os.path.join(old, "data", "profiles"))
os.makedirs(os.path.join(old, "data-PVE"))
with open(os.path.join(old, "data", "app.json"), "w", encoding="utf-8") as f:
    json.dump({"profile": "Miserable"}, f)
before = {n: sorted(os.listdir(os.path.join(old, n))) for n in os.listdir(old) if n != "mudpilot"}
check("existing install: no question", not datahome.needs_choice(old))
cfg, lau = resolved(old)
check(f"existing install keeps its own data\\ ({cfg})",
      cfg == os.path.join(old, "data") and lau == os.path.join(old, "data"))
check("…even with another install's choice in the pointer file", datahome.data_root(old) == os.path.abspath(old))
check("…and nothing in it was moved or added",
      {n: sorted(os.listdir(os.path.join(old, n))) for n in os.listdir(old) if n != "mudpilot"} == before)
from mudpilot import launcher
check("launcher lists that install's characters from beside it",
      [n for n, _f, _w in launcher.character_folders(datahome.data_root(old))] == ["", "PVE"])

# ---------------------------------------------------------------- MUDPILOT_DATA_DIR wins
forced = os.path.join(tmp, "forced", "data-X")
cfg, _ = resolved(fresh, MUDPILOT_DATA_DIR=forced)
check(f"MUDPILOT_DATA_DIR wins over the pointer ({cfg})", cfg == forced)
cfg, _ = resolved(old, MUDPILOT_DATA_DIR=forced)
check("MUDPILOT_DATA_DIR wins over data\\ beside the install", cfg == forced)
os.environ["MUDPILOT_DATA_DIR"] = forced
check("MUDPILOT_DATA_DIR set: never asked", not datahome.needs_choice(os.path.join(tmp, "nowhere")))
os.environ.pop("MUDPILOT_DATA_DIR")

# ---------------------------------------------------------------- the pointer is remembered
second = os.path.join(tmp, "second", "MudPilot")
os.makedirs(second)
check("a second fresh copy finds the folder chosen before (no question)",
      not datahome.needs_choice(second) and datahome.data_root(second) == default)
custom = os.path.join(tmp, "elsewhere", "MP")
check("choosing another folder for one install is written", datahome.remember(fresh, custom))
cfg, _ = resolved(fresh)
check(f"…and used from then on ({cfg})", cfg == os.path.join(custom, "data"))
check("…the existing install still isn't affected", resolved(old)[0] == os.path.join(old, "data"))
cfg, _ = resolved(fresh, MUDPILOT_DATA_ROOT=default)
check("the launcher's MUDPILOT_DATA_ROOT is followed by the MudPilot it opens", cfg == os.path.join(default, "data"))

# ---------------------------------------------------------------- 'Copy my characters there' copies, never moves
dest = os.path.join(tmp, "copyto")
os.makedirs(os.path.join(old, "data", "control"), exist_ok=True)
open(os.path.join(old, "data", "control", "in-use.json"), "w").write("{}")
copied = datahome.copy_characters(old, dest)
check(f"copy: data and data-PVE copied ({copied})", copied == ["data", "data-PVE"])
check("copy: the originals are still there", os.path.isfile(os.path.join(old, "data", "app.json")))
check("copy: the in-use mark isn't copied", not os.path.exists(os.path.join(dest, "data", "control", "in-use.json")))
check("copy again: a folder already there is left alone", datahome.copy_characters(old, dest) == [])

print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
