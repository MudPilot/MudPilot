"""UI bug hunt 2026-12-20:
- a map centred on a room the board doesn't have (the room you were looking at before switching board) was an
  AttributeError on every redraw, and set_board stopped half way (no 'Board …' line);
- with no MME data loaded, Spellbook / Combat calculator / Exp calculator were an AttributeError (world.classes),
  and a pop-out whose pane fails to build left an empty window behind (another one on each click);
- Font…, About and Remote @ commands opened a second copy on every click.
Windows are kept off screen (withdrawn)."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_DATA_DIR"] = tempfile.mkdtemp(prefix="mp_ui1220_")
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DEFAULT_BOARD", "Main")
from mudpilot import config
ok = True


def check(n, c):
    global ok; ok &= bool(c); print((("PASS " if c else "FAIL ") + n).encode("ascii", "replace").decode())


import tkinter as tk
from tkinter import messagebox
try:
    root = tk.Tk(); root.withdraw()
except tk.TclError:
    print("ALL PASS (no display)"); sys.exit(0)
_ti = tk.Toplevel.__init__


def _hidden(self, *a, **k):                    # (nothing pops up on the desktop while this runs)
    _ti(self, *a, **k)
    tk.Wm.wm_withdraw(self)


tk.Toplevel.__init__ = _hidden
tk.Wm.deiconify = tk.Wm.wm_deiconify = lambda self: None
for n in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, n, lambda *a, **k: None)
errs = []
from mudpilot import app as A
A.App.ask_board_first_run = lambda self: None
A.App.check_updates = lambda self, quiet=True: None
config.Settings.save = lambda self, *a, **k: None
app = A.App(root)
root.report_callback_exception = lambda e, v, tb: errs.append(f"{e.__name__}: {v}")
root.update()


def tops():
    out = []

    def rec(w):
        for c in w.winfo_children():
            if isinstance(c, tk.Toplevel) and c.winfo_exists():
                out.append(c)
            rec(c)
    rec(root)
    return out


# --- a map looking at a room the next board doesn't have
logs = []
add_log = app.add_log
app.add_log = lambda m, *a, **k: (logs.append(m), add_log(m, *a, **k))
try:
    app.set_board("Stock")
    stock = set(app.s.world.rooms)
    app.set_board("Paradigm")
    only = next((k for k in app.s.world.rooms if k not in stock), None)
    check(f"a Paradigm room the stock map doesn't have ({only})", only is not None)
    app.map.scout = (only, None)                  # (right-click on the map / How? double-click)
    app.map.redraw()
    logs.clear()
    try:
        app.set_board("Stock")
        check("switching board with the map on that room: no error", True)
    except Exception as ex:
        check(f"switching board with the map on that room: no error ({type(ex).__name__}: {ex})", False)
    check(f"...and the switch finished (logs {logs[-2:]})", any("Board 'Stock'" in m for m in logs))
    try:
        app.map.redraw()
        check(f"the map draws again (scout {app.map.scout})", app.map.scout is None)
    except Exception as ex:
        check(f"the map draws again ({type(ex).__name__}: {ex})", False)
except Exception as ex:
    check(f"board switch test ran ({type(ex).__name__}: {ex})", False)

# --- no MME data: the calculators open, and a pane that fails leaves no empty window
from mudpilot.worlddb import WorldDB
from mudpilot.windows import popout
empty = WorldDB(os.path.join(os.environ["MUDPILOT_DATA_DIR"], "nothing.db"))
check("an unloaded map has the class / race / gear / shop tables (empty)",
      all(getattr(empty, n, None) == {} for n in ("classes", "races", "gear", "shops")))
real_world = app.s.world
app.s.world = empty
for name in ("open_spellbook", "open_combatcalc", "open_expcalc"):
    before = len(tops())
    try:
        getattr(app, name)()
        root.update()
        check(f"{name} with no MME data: no error", True)
    except Exception as ex:
        check(f"{name} with no MME data: no error ({type(ex).__name__}: {ex})", False)
    for t in tops()[before:]:
        t.destroy()
app.s.world = real_world
before = len(tops())


def boom(w):
    raise RuntimeError("pane failed")


try:
    popout(app, "Broken pane", boom)
except RuntimeError:
    pass
check(f"a pane that fails to build leaves no empty window ({len(tops())} vs {before})", len(tops()) == before)
check("...and isn't remembered as open", "Broken pane" not in app.windows)

# --- one Font / About / Remote @ commands window at a time
for name in ("font_dialog", "about", "remote_help"):
    before = len(tops())
    try:
        getattr(app, name)()
        root.update()
        getattr(app, name)()
        root.update()
        new = tops()[before:]
        check(f"{name} twice -> one window ({len(new)})", len(new) == 1)
        for t in new:
            t.destroy()
        root.update()
        getattr(app, name)()
        root.update()
        check(f"{name} after closing it opens again", len(tops()) == before + 1)
        for t in tops()[before:]:
            t.destroy()
    except Exception as ex:
        check(f"{name} ({type(ex).__name__}: {ex})", False)
root.update()
check(f"no Tk callback errors ({errs[:3]})", not errs)
try:
    root.destroy()
except tk.TclError:
    pass
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
