"""CPU, 12-14 (six MudPilots on the mini PC at ~30% of a core each): the window's status display relabelled every widget
20x a second even when nothing changed. A refresh with nothing new must not reconfigure anything, and the status
display runs 5x a second while the game is still read and acted on every pass of the loop."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_DATA_DIR"] = tempfile.mkdtemp(prefix="mp_cpu_"); os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DEFAULT_BOARD", "Main")
from mudpilot import config
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)
import tkinter as tk
from mudpilot import app as A
A.App.ask_board_first_run = lambda self: None
A.App.check_updates = lambda self, quiet=True: None
config.Settings.save = lambda self, *a, **k: None
root = tk.Tk(); root.withdraw()
app = A.App(root); root.update()
app._refresh_status(); app._refresh_status()
n = [0]
real = tk.Misc.configure
def counting(self, cnf=None, **kw):
    n[0] += 1
    return real(self, cnf, **kw)
for cls in (tk.Misc,):
    cls.configure = cls.config = counting
app._slow_t = time.time() + 60                     # (the once-a-second panes are their own business)
app._refresh_status()
check(f"nothing new: no widget reconfigured ({n[0]})", n[0] <= 1)
tk.Misc.configure = tk.Misc.config = real
app.s.state.lag = 3.3
app._refresh_status()
check(f"minimized / hidden: the labels wait ({app.sb_lag.cget('text')!r})", app.sb_lag.cget("text") != "3.3")
# (12-18: a window nobody can see isn't relabelled; shown again, it catches up on the next refresh)
app.s.state.view_seq += 1
drawn = []
app.map.redraw = lambda: drawn.append(1)
app._refresh_status()
check(f"hidden: the map isn't redrawn ({len(drawn)})", not drawn)
root.deiconify(); root.update()
app._refresh_status()
check("shown: something new shows", app.sb_lag.cget("text") == "3.3")
nb = getattr(app, "nb", None)
try:
    app.map.winfo_toplevel().update()
    viewable = app.map.winfo_viewable()
except Exception:
    viewable = False
check(f"shown: the map catches up if its tab is open (viewable={viewable}, drawn={len(drawn)})",
      bool(drawn) == bool(viewable))
from mudpilot import winfocus
winfocus.foreground = lambda *a, **k: True        # (12-23: the window you're using — test_bg_window has the rest)
polls, shows = [0], [0]
app.s.poll = lambda: polls.__setitem__(0, polls[0] + 1)
rs = app._refresh_status
app._refresh_status = lambda: shows.__setitem__(0, shows[0] + 1)
app.root.after = lambda *a, **k: None
t0 = time.monotonic()
while time.monotonic() - t0 < 1.0:
    app._loop(); time.sleep(0.05)
check(f"the game is read every pass ({polls[0]}), the display ~5x a second ({shows[0]})",
      polls[0] >= 15 and 3 <= shows[0] <= 7)
print("ALL PASS" if ok else "SOME FAILED", flush=True)
sys.stdout.flush()
os._exit(0 if ok else 1)
