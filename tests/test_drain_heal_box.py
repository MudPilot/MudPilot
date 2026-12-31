"""Dan, 12-23: "the deathtouch for mage wheres the spot that goes?" — drain heal (dtch) was on for everyone with no
box. Settings → Combat now has a tick box and the spell next to it; unticked, it never drains."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_DATA_DIR"] = tempfile.mkdtemp(prefix="mp_drain_"); os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DEFAULT_BOARD", "Main")
from mudpilot import config
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)
import tkinter as tk
from tkinter import ttk
from mudpilot import app as A
A.App.ask_board_first_run = lambda self: None
A.App.check_updates = lambda self, quiet=True: None
config.Settings.save = lambda self, *a, **k: None
root = tk.Tk(); root.withdraw()
app = A.App(root); root.update()
app.open_settings("Combat")                     # Settings → Combat (docs/settings-reorg): folded sections, drawn
f = app.settings_adv.pages["Combat"]
texts = []
def walk(w):
    for c in w.winfo_children():
        try:
            texts.append(str(c.cget("text")))
        except tk.TclError:
            pass
        walk(c)
walk(f)
check("Settings → Combat has the drain box", any("drain it to heal" in t for t in texts))
cfg = app.s.settings
check("on by default, dtch", cfg.drain_heal is True and cfg.drain_spell == "dtch")
app._var("drain_heal").set(False); root.update()
check(f"unticking it turns it off ({cfg.drain_heal})", cfg.drain_heal is False)
app._var("drain_spell").set("dtch"); root.update()
# unticked: the bot never drains
st = app.s.state
st.max_hp, st.hp, st.max_ma, st.ma = 400, 100, 300, 300
check("unticked: no drain", app.s.bot._drain_heal("rat", {"name": "rat"}, "rat", False) is False)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
