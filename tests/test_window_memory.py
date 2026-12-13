"""12-13 (a player's asks): the main window's tab comes back after a restart ("I have to click Stats 4 times a day");
pop-ups belong to their own main window and open in front (Settings got buried behind 3 MudPilots); the main window
isn't always maximised again on start."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_DATA_DIR"] = tempfile.mkdtemp(prefix="mp_wm_"); os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


import tkinter as tk
from mudpilot import app as A
A.App.ask_board_first_run = lambda self: None
A.App.check_updates = lambda self, quiet=True: None
config.Settings.save = lambda self, *a, **k: None
root = tk.Tk(); root.withdraw()
app = A.App(root); root.update()
nb = app.tools_nb
stats = [t for t in nb.tabs() if nb.tab(t, "text") == "Stats"][0]
nb.select(stats); root.update()
check("picking a tab is remembered", (app.s.settings.window_geom or {}).get("main_tab") == "Stats")
g = dict(app.s.settings.window_geom)
root.destroy()

# next start: the same tab
root = tk.Tk(); root.withdraw()
orig = config.Settings.load if hasattr(config.Settings, "load") else None
app = A.App(root)
app.s.settings.window_geom = g
root.destroy()
root = tk.Tk(); root.withdraw()
real_early = A.App._early_settings
A.App._early_settings = lambda self: (lambda s: (setattr(s, "window_geom", g), s)[1])(real_early(self))
_init_settings = config.Settings.__init__


def _with_geom(self, *a, **k):
    _init_settings(self, *a, **k)
    self.window_geom = dict(g)
config.Settings.__init__ = _with_geom
app = A.App(root); root.update()
nb = app.tools_nb
check(f"the tab comes back on the next start ({nb.tab(nb.select(), 'text')})", nb.tab(nb.select(), "text") == "Stats")
config.Settings.__init__ = _init_settings

# a pop-up belongs to its main window
root.deiconify(); root.update()
app.open_settings(); root.update(); root.update()
check("Settings belongs to its main window (stays above it)", str(app.settings_win.transient()) == str(root))
d = tk.Toplevel(root); root.update(); root.update()
check("any other pop-up too", str(d.transient()) == str(root))
from mudpilot.windows import popout as open_window
mw = open_window(app, "Test tool", lambda w: tk.Frame(w), "300x200"); root.update(); root.update()
check("tool windows (Map, Party…) keep their maximise button: not owned", not mw.transient())
root.destroy()

# start-up size: full-screen only before there's a size to come back to
src = open(os.path.join(os.path.dirname(A.__file__), "app.py"), encoding="utf-8").read()
check("start-up: maximised only when closed maximised or first run",
      '_wg.get("main_zoomed") or ("main" not in _wg and' in src)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
