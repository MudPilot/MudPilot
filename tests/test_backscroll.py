"""(12-10) The game screen survives a restart: lines saved (password lines left out), trimmed to the back-scroll,
loaded back on the next start under a divider."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_DATA_DIR"] = tempfile.mkdtemp(prefix="mp_bs_"); os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.ansi import Style
from mudpilot.backscroll import BackScroll
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b = BackScroll(lambda: ["hunter2"])
for i in range(700):
    b.add([(f"line {i} ", Style(2, True)), ("more", Style())], 500)
b.add([("You typed hunter2 by mistake", Style())], 500)
b.save()
t, lines = BackScroll.load()
check(f"saved and loaded ({len(lines)} lines)", 495 <= len(lines) <= 600 and t > 0)
check("colour tags kept", lines[0][0][1] == "c2b")
check("password line left out", not any("hunter2" in "".join(x[0] for x in ln) for ln in lines))
check("newest line kept", "line 699" in lines[-1][0][0])

# the app puts it back on screen
import tkinter as tk
from mudpilot import app as A
A.App.ask_board_first_run = lambda self: None
A.App.check_updates = lambda self, quiet=True: None
config.Settings.save = lambda self, *a, **k: None
root = tk.Tk(); root.withdraw()
app = A.App(root); root.update()
txt = app.term.get("1.0", "end")
check("old screen shown at start-up", "line 699 more" in txt and "saved screen from" in txt)
app.add_line([("a new line", Style())])
check("new lines carry on below and are kept", app.backscroll.lines[-1][0][0] == "a new line")
root.destroy()
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
