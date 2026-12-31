"""(12-20) Settings → BBS 'Use the saved BBS' box and Talk → @ list 'Just this character' / share button, in the real
window (kept off screen). Synthetic data only (a temp data folder)."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_DATA_DIR"] = tempfile.mkdtemp(prefix="mp_uibbs_")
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


def _hidden(self, *a, **k):
    _ti(self, *a, **k)
    tk.Wm.wm_withdraw(self)


tk.Toplevel.__init__ = _hidden
tk.Wm.deiconify = tk.Wm.wm_deiconify = lambda self: None
for n in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, n, lambda *a, **k: None)
messagebox.askyesno = lambda *a, **k: True
errs = []
from mudpilot import app as A, bbslist, remoteperms
with open(bbslist.path(), "w", encoding="utf-8") as f:
    json.dump({"bbs": [{"name": "Omniverse", "host": "omniversebbs.com", "port": 3237,
                        "logon_steps": [{"match": "Please make your selection:", "send": "m", "every": True}]}]}, f)
A.App.ask_board_first_run = lambda self: None
A.App.check_updates = lambda self, quiet=True: None
config.Settings.save = lambda self, *a, **k: None
app = A.App(root)
root.report_callback_exception = lambda e, v, tb: errs.append(f"{e.__name__}: {v}")
root.update()
st = app.s.settings
st.host, st.port = "paramud.mudinfo.net", 2323
st.logon_steps = [{"match": "Please enter your selection:", "send": "p", "every": True}]

from tkinter import ttk
app.open_settings("BBS")                        # → Connection & login › BBS (docs/settings-reorg)
root.update()
check("Connection & login › BBS has the 'Use the saved BBS' box", hasattr(app, "bbs_follow") and not app.bbs_follow.get())
app.bbs_pick.set("Omniverse")
app.bbs_follow.set(True)
app._bbs_follow_toggle()
root.update()
check(f"ticking it: Omniverse's address/port/menus, following ({st.host}:{st.port} {st.bbs_name})",
      st.host == "omniversebbs.com" and st.port == 3237 and st.bbs_name == "Omniverse"
      and [s["send"] for s in st.logon_steps] == ["m"])
check("the boxes on the tab show it", app._vars["host"].get() == "omniversebbs.com" and str(app._vars["port"].get()) == "3237")
app._vars["port"].set(4000)                     # an edit on a following character → the saved BBS, for everyone
app._bbs_push()
check("an edit goes to the saved BBS", bbslist.find("Omniverse")["port"] == 4000)
app.bbs_follow.set(False)
app._bbs_follow_toggle()
check("untick: own copy from now on", st.bbs_name == "")

app.open_settings("Talk")                       # → Talk & remote › Remote control
root.update()
app.rp_name.set("seath")
app._rp_add("all")
check("Add as trusted: for all my characters on this BBS",
      remoteperms.source(st, "Seath") == "mine" and "Seath" in app.rp_tree.get_children())
app.rp_this_only.set(True)
app.rp_name.set("hog")
app._rp_add("query")
check("Just this character ticked: this one only", remoteperms.source(st, "Hog") == "char"
      and "(this char)" in app.rp_tree.item("Hog", "text"))
check("share button on with a list of its own", str(app._rp_share_btn.cget("state")) == "normal")
app._rp_share()
check("share: moved to all my characters", remoteperms.source(st, "Hog") == "mine")
app.rp_tree.selection_set("Seath")
app.rp_this_only.set(False)
app._rp_remove()
check("remove for all", remoteperms.perms(st, "Seath") == [] and "Seath" not in app.rp_tree.get_children())
check(f"no Tk errors ({errs})", not errs)
print("ALL PASS" if ok else "SOME FAILED")
try:
    root.destroy()
except tk.TclError:
    pass
sys.exit(0 if ok else 1)
