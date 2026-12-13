"""Where MudPilot keeps its data (0.8.227.16; qzyphus's request on the MudPilot Discord: profiles in a usual place
such as ~/Documents/MudPilot, chosen at first run).

The "data root" is the folder that holds data\\ (and data-PVE\\ … for more characters). Which one, in order:
  1. MUDPILOT_DATA_ROOT (the launcher hands its choice to the MudPilot it opens)
  2. the folder chosen for this install (the pointer file, below)
  3. the install folder itself when it already has data\\ or data-*\\ — every install from before this, untouched
  4. the folder chosen for another install on this account (a fresh copy finds your characters)
  5. nothing chosen yet: the first-run question; the standard home folder if there's no one to ask
MUDPILOT_DATA_DIR (one data folder, set by --data and by the tests) still wins over all of this, in config.py.

The pointer file is a few lines of JSON in a fixed per-user place (pointer_path()). Nothing here moves, rewrites
or deletes data: changing the folder later only copies, and only when you tick it.
"""
from __future__ import annotations

import json
import os
import shutil
import sys

POINTER_NAME = "datahome.json"


def pointer_path() -> str:
    p = os.environ.get("MUDPILOT_HOME_POINTER")          # (the tests)
    if p:
        return p
    home = os.path.expanduser("~")
    if os.name == "nt":
        base = os.environ.get("APPDATA") or os.path.join(home, "AppData", "Roaming")
        return os.path.join(base, "MudPilot", POINTER_NAME)
    if sys.platform == "darwin":
        return os.path.join(home, "Library", "Application Support", "MudPilot", POINTER_NAME)
    return os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config"), "mudpilot", POINTER_NAME)


def _documents() -> str:
    home = os.path.expanduser("~")
    if os.name == "nt":
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(260)
            if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0 and buf.value:   # CSIDL_PERSONAL
                return buf.value
        except Exception:
            pass
    return os.path.join(home, "Documents")


def default_home() -> str:
    """Windows and Mac: Documents\\MudPilot. Linux: ~/MudPilot. A Documents folder that OneDrive syncs isn't used
    (the map database and logs are written all the time; a sync holding them open breaks things): ~\\MudPilot then."""
    if os.environ.get("MUDPILOT_DEFAULT_HOME"):         # (the tests)
        return os.environ["MUDPILOT_DEFAULT_HOME"]
    home = os.path.expanduser("~")
    if sys.platform.startswith("linux"):
        return os.path.join(home, "MudPilot")
    docs = _documents()
    if os.name == "nt" and "onedrive" in docs.lower():
        return os.path.join(home, "MudPilot")
    return os.path.join(docs, "MudPilot")


def _key(app_dir) -> str:
    return os.path.normcase(os.path.abspath(app_dir))


def read_pointer() -> dict:
    try:
        with open(pointer_path(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def remember(app_dir, root) -> bool:
    """Write the choice for this install (and as the one a new install starts with)."""
    d = read_pointer()
    root = os.path.abspath(os.path.expanduser(root))
    installs = d.get("installs") if isinstance(d.get("installs"), dict) else {}
    installs[_key(app_dir)] = root
    d.update(installs=installs, last=root)
    p = pointer_path()
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".new", "w", encoding="utf-8") as f:
            json.dump(d, f, indent=1)
        os.replace(p + ".new", p)
        return True
    except OSError:
        return False


def has_local_data(folder) -> bool:
    """data\\ or data-<Name>\\ in it (an install from before this, or a portable one)."""
    try:
        return any((n == "data" or n.startswith("data-")) and os.path.isdir(os.path.join(folder, n))
                   for n in os.listdir(folder))
    except OSError:
        return False


def chosen_root(app_dir):
    """The data root for this install, or None when nothing's been chosen yet (first run)."""
    env = os.environ.get("MUDPILOT_DATA_ROOT")
    if env:
        return env
    d = read_pointer()
    mine = (d.get("installs") or {}).get(_key(app_dir)) if isinstance(d.get("installs"), dict) else None
    if mine:
        return mine
    if has_local_data(app_dir):
        return os.path.abspath(app_dir)
    last = d.get("last")
    if isinstance(last, str) and last and os.path.isdir(last):
        return last
    return None


def data_root(app_dir) -> str:
    return chosen_root(app_dir) or default_home()


def needs_choice(app_dir) -> bool:
    if os.environ.get("MUDPILOT_DATA_DIR"):
        return False
    root = chosen_root(app_dir)
    # the remembered folder has gone (USB stick, unmapped drive, deleted): ask again instead of crashing on it
    # (bug hunt 2026-11-29, new player — the launcher just didn't open)
    return root is None or (not os.environ.get("MUDPILOT_DATA_ROOT") and not os.path.isdir(root))


def copy_characters(src_root, dest_root) -> list:
    """Copy (never move) the data\\ and data-*\\ folders of src_root into dest_root. A folder that's already there
    is left alone; each copy leaves out the control folder's in-use mark. → the names copied."""
    done = []
    if os.path.normcase(os.path.abspath(src_root)) == os.path.normcase(os.path.abspath(dest_root)):
        return done
    os.makedirs(dest_root, exist_ok=True)
    for n in sorted(os.listdir(src_root)):
        src = os.path.join(src_root, n)
        if not ((n == "data" or n.startswith("data-") or n == "shared") and os.path.isdir(src)):
            # (shared\: the paths / Rooms.md / Goto list every character on a board uses — config.share_board)
            continue
        dest = os.path.join(dest_root, n)
        if os.path.exists(dest):
            continue
        shutil.copytree(src, dest, ignore=shutil.ignore_patterns("in-use.json", "__pycache__"))
        done.append(n)
    return done


# ------------------------------------------------------------------ the question
def ask_folder(app_dir, current=None, parent=None, first_run=True, copy_from=None):
    """'Where should MudPilot keep your characters?' → the chosen data root (remembered), or None (cancelled).
    copy_from: the data root in use now — offers 'Copy my characters there' (a copy; the old folder stays)."""
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    own = parent is None
    win = tk.Tk() if own else tk.Toplevel(parent)
    win.title("MudPilot — where to keep your characters" if first_run else "MudPilot — data location")
    win.resizable(False, False)
    if not own:
        win.transient(parent)
    out = {"v": None}
    fr = ttk.Frame(win, padding=14)
    fr.pack(fill="both", expand=True)
    intro = ("Welcome to MudPilot! Where should it keep your characters\n"
             "(profiles, settings, maps, paths and logs)?" if first_run else
             f"MudPilot keeps your characters in:\n{current}\n\nUse another folder:")
    ttk.Label(fr, text=intro, justify="left").pack(anchor="w", pady=(0, 8))
    var = tk.StringVar(value=current if (current and first_run) else default_home())
    row = ttk.Frame(fr)
    row.pack(fill="x")
    ent = ttk.Entry(row, textvariable=var, width=56)
    ent.pack(side="left", fill="x", expand=True)

    def browse():
        p = filedialog.askdirectory(parent=win, initialdir=os.path.dirname(var.get()) or os.path.expanduser("~"),
                                    title="Folder for MudPilot's characters")
        if p:
            var.set(os.path.normpath(p))
    ttk.Button(row, text="Browse…", command=browse).pack(side="left", padx=(6, 0))
    links = ttk.Frame(fr)
    links.pack(fill="x", pady=(4, 0))
    ttk.Button(links, text="Standard folder", command=lambda: var.set(default_home())).pack(side="left")
    ttk.Button(links, text="Next to MudPilot (portable)",
               command=lambda: var.set(os.path.abspath(app_dir))).pack(side="left", padx=(6, 0))
    copy = tk.BooleanVar(value=False)
    if copy_from:
        ttk.Checkbutton(fr, variable=copy, text="Copy my characters there (a copy — the old folder stays as it is)"
                        ).pack(anchor="w", pady=(8, 0))
    if first_run:                                       # (not inside File → Data location itself)
        ttk.Label(fr, text="You can change this later: File → Data location…", foreground="gray").pack(anchor="w",
                                                                                                        pady=(8, 0))
    btns = ttk.Frame(fr)
    btns.pack(fill="x", pady=(10, 0))

    def ok():
        p = os.path.abspath(os.path.expanduser(var.get().strip() or default_home()))
        try:
            os.makedirs(p, exist_ok=True)
            if copy_from and copy.get():
                copy_characters(copy_from, p)
        except OSError as ex:
            messagebox.showerror("MudPilot", f"Couldn't use {p}: {ex}", parent=win)
            return
        if not remember(app_dir, p):
            os.environ["MUDPILOT_DATA_ROOT"] = p        # (couldn't write the pointer: at least this run uses it)
        out["v"] = p
        win.destroy()
    ttk.Button(btns, text="OK" if first_run else "Use this folder", command=ok).pack(side="right")
    ttk.Button(btns, text="Cancel", command=win.destroy).pack(side="right", padx=(0, 6))
    win.bind("<Return>", lambda e: ok())
    win.bind("<Escape>", lambda e: win.destroy())
    ent.focus_set()
    if own:
        win.mainloop()
    else:
        win.grab_set()
        win.wait_window()
    return out["v"]
