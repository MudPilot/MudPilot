"""Dan, 12-23: the bottom bar's message sits right of 'rooms to go' and isn't cut at 26 letters; an alert keeps the
character's name in the window title (taskbar hover); the ding only for a boss you're hunting."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_DATA_DIR"] = tempfile.mkdtemp(prefix="mp_uibar_")
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DEFAULT_BOARD", "Main")
from mudpilot import config
ok = True
def check(n, c):
    global ok; ok &= bool(c); print((("PASS " if c else "FAIL ") + n).encode("ascii", "replace").decode())
import tkinter as tk
try:
    root = tk.Tk(); root.withdraw()
except tk.TclError:
    print("ALL PASS (no display)"); sys.exit(0)
from mudpilot import app as A
A.App.ask_board_first_run = lambda self: None
A.App.check_updates = lambda self, quiet=True: None
config.Settings.save = lambda self, *a, **k: None
app = A.App(root)
root.update()
cells = [c for c in app.sb_mode.master.master.pack_slaves()]
i_mode, i_state = cells.index(app.sb_mode.master), cells.index(app.sb_state.master)
check(f"the message is right of the mode cell ({i_mode} < {i_state})", i_mode < i_state)
app.s.bot.status = "Moving on — waiting for the next room to show"
app.s.bot.x.waiting_on = []
class _T:
    connected = True
    def send_line(self, x): pass
    def close(self): pass
app.s.telnet = _T()
app._refresh_statusbar()
root.update()
check(f"not cut at 26 letters ({app.sb_state.cget('text')!r})", "next room" in app.sb_state.cget("text"))
app.s.settings.my_name = "Grimor"
bells = []
root.bell = lambda *a: bells.append(1)
app._alert("Path needs a key")
check(f"alert title keeps the name ({root.title()!r})", root.title().startswith("Grimor") and "Path needs" in root.title())
check("no ding for an ordinary alert", not bells)
app._alert("Kraken should be back up", True)
check("a hunted boss dings", bells)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
