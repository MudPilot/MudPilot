"""Dan, 12-23: seven MudPilots on the mini PC, most sitting behind other windows (not minimized) — they redrew 5x a
second like the one in front. Behind other windows: labels once a second, maps / spell table every 3 s, the slow panes
every 5 s; clicked into, everything catches up at once. The game is still read every pass either way."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_DATA_DIR"] = tempfile.mkdtemp(prefix="mp_bgw_"); os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DEFAULT_BOARD", "Main")
from mudpilot import config, winfocus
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

# the check itself: this process in front → True; another program in front → False
winfocus.reset()
if os.name == "nt":
    real = winfocus._win_foreground_pid
    winfocus._win_foreground_pid = lambda: os.getpid()
    check("our own window in front → foreground", winfocus.foreground(root))
    winfocus.reset(); winfocus._win_foreground_pid = lambda: os.getpid() + 1
    check("another program in front → background", not winfocus.foreground(root))
    winfocus.reset(); winfocus._win_foreground_pid = lambda: None
    check("can't tell (nothing in front) → treated as in front", winfocus.foreground(root))
    winfocus.reset(); winfocus._win_foreground_pid = lambda: 1 / 0
    check("an error → treated as in front (never slower by mistake)", winfocus.foreground(root))
    winfocus._win_foreground_pid = real

front = [False]
winfocus.foreground = lambda root_, now=None: front[0]
polls, shows = [0], [0]
app.s.poll = lambda: polls.__setitem__(0, polls[0] + 1)
real_rs = app._refresh_status
app._refresh_status = lambda: shows.__setitem__(0, shows[0] + 1)
app.root.after = lambda *a, **k: None


def run(secs):
    polls[0] = shows[0] = 0
    t0 = time.monotonic()
    while time.monotonic() - t0 < secs:
        app._loop(); time.sleep(0.05)


run(2.0)
check(f"behind other windows: the game is still read every pass ({polls[0]})", polls[0] >= 30)
check(f"…the display ~once a second ({shows[0]} in 2 s)", 1 <= shows[0] <= 3)
front[0] = True
polls[0] = shows[0] = 0
app._loop()
check(f"clicked into: catches up at once ({shows[0]})", shows[0] == 1)
run(1.0)
check(f"in front: ~5x a second again ({shows[0]})", 3 <= shows[0] <= 7)

# maps / slow panes while behind
app._refresh_status = real_rs
drawn, slow = [], []
app._refresh_views = lambda st: drawn.append(1)
app._refresh_stats = lambda: slow.append(1)
app._fg = False
app._views_at = time.monotonic(); app._slow_t = time.time()
app.s.state.view_seq += 1
app._refresh_status()
check(f"behind: a new room doesn't redraw the map at once ({len(drawn)})", not drawn)
app._views_at -= A.App.BG_VIEWS_SECS
app._refresh_status()
check(f"…it does after {A.App.BG_VIEWS_SECS:.0f} s ({len(drawn)})", len(drawn) == 1)
app._slow_t = time.time() - 2
app._refresh_status()
check(f"behind: Stats / buffs not every second ({len(slow)})", not slow)
app._fg = True
app._refresh_status()
check(f"in front: every second as before ({len(slow)})", len(slow) == 1)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
