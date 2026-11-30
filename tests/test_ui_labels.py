"""UI bug hunt 2026-11-30: labels that named the wrong folder or said the wrong thing.
- Report a problem / Save last Go-to route: name the real reports / paths folder (data can live in Documents\\MudPilot
  or data-<Name>\\ since 0.8.227.16 — 'MudPilot\\data\\reports' was wrong for those).
- File → Data location…: no 'You can change this later: File → Data location…' inside that very window.
- Window → Quests: 'Read them from the game' says why nothing happens when you're not connected."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
_tmp = tempfile.mkdtemp(prefix="mp_labels_")
os.environ["MUDPILOT_DATA_DIR"] = os.path.join(_tmp, "data-Test")
os.environ["MUDPILOT_HOME_POINTER"] = os.path.join(_tmp, "pointer.json")
import tkinter as tk
from tkinter import ttk
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

try:
    root = tk.Tk()
    root.withdraw()
except tk.TclError:
    print("PASS no display — skipped")
    print("ALL PASS")
    sys.exit(0)
from mudpilot import app as A, datahome, report, windows as W


def widgets(w, cls):
    out = []
    for c in w.winfo_children():
        if isinstance(c, cls):
            out.append(c)
        out += widgets(c, cls)
    return out


class S:
    pass


fa = S()
fa.root, fa.s = root, S()
fa.s.settings = S(); fa.s.settings.my_name = "Tester"
fa.s.paths_dir = os.path.join(_tmp, "data-Test", "boards", "Main", "paths")
fa.term = tk.Text(root)
fa._open = lambda p: None

# Report a problem
A.App.report_problem(fa)
d = [t for t in root.winfo_children() if isinstance(t, tk.Toplevel)][-1]
texts = " ".join(str(l.cget("text")) for l in widgets(d, ttk.Label))
check("report: names the real reports folder", report.REPORTS_DIR in texts)
check("report: not 'MudPilot\\data\\reports'", "MudPilot\\data\\reports" not in texts)
d.destroy()

# Save last Go-to route
asked = []
A.simpledialog.askstring = lambda title, prompt, **k: asked.append(prompt)
step = S(); step.hash = "abcd1234"
fa._last_route = S(); fa._last_route.steps = [step, step]
A.App.save_route(fa)
check("save route: names the real paths folder", asked and fa.s.paths_dir in asked[0])

# File → Data location… vs the first-run question
for first in (False, True):
    real_wait, real_grab = tk.Misc.wait_window, tk.Misc.grab_set
    seen = {}
    def grab(self):
        seen["labels"] = " ".join(str(l.cget("text")) for l in widgets(self, ttk.Label))
        self.destroy()
    tk.Misc.grab_set, tk.Misc.wait_window = grab, lambda self, w=None: None
    try:
        datahome.ask_folder(_tmp, current=_tmp, parent=root, first_run=first, copy_from=None if first else _tmp)
    finally:
        tk.Misc.wait_window, tk.Misc.grab_set = real_wait, real_grab
    has = "change this later" in seen.get("labels", "")
    check(("first run: says where to change it later" if first else
           "Data location…: no 'change this later: File → Data location…' in it"), has == first)

# Window → Quests offline
fa.s.telnet = S(); fa.s.telnet.connected = False
fa.s.quests = S(); fa.s.quests.pages = {}
sent = []
fa.s.send = lambda *a, **k: sent.append(a)
top = tk.Toplevel(root)
qp = W.QuestsPane(top, fa)
qp.fetch()
body = qp.txt.get("1.0", "end")
check("quests offline: says it isn't connected", "Not connected" in body)
check("quests offline: nothing sent", not sent)
qp.fetch()
check("quests offline: pressing again doesn't stack the note", body.count("Not connected") == qp.txt.get("1.0", "end").count("Not connected"))
root.destroy()
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
