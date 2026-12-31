"""Dan, 12-31: Player details on a small screen (AnyDesk) cut off OK/Cancel, so @ permissions couldn't be saved.
The button bar must always be on screen, the rest scrolls; Return saves, Escape cancels."""
import os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", tempfile.mkdtemp(prefix="mudpilot_pdlg_"))
import tkinter as tk
from tkinter import ttk
from mudpilot import config, gamedata, remoteperms
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
root = tk.Tk(); root.geometry("200x100+0+0")   # (a withdrawn parent keeps a transient dialog unmapped)
class A: pass
app = A(); app.s = s; app.refresh_remote = lambda: None

SCREEN_H = 600                                    # a small screen (a laptop / AnyDesk window)


def run(script):
    real = tk.Toplevel.__init__
    seen = {}

    def init(self, *a, **k):
        real(self, *a, **k)
        self.winfo_screenheight = lambda: SCREEN_H
        seen["d"] = self
        self.after(300, lambda: script(self, seen))
    tk.Toplevel.__init__ = init
    try:
        p = {"name": "Mayhem", "places": [], "wearing": []}
        gamedata.PlayerDialog(root, app, p)
    finally:
        tk.Toplevel.__init__ = real
    return p, seen


def find_buttons(w, out):
    for c in w.winfo_children():
        if isinstance(c, ttk.Button):
            out.append(c)
        find_buttons(c, out)
    return out


def look_and_ok(d, seen):
    d.update_idletasks()
    seen["h"] = d.winfo_height()
    seen["y"] = d.winfo_rooty()
    btns = {b.cget("text"): b for b in find_buttons(d, [])}
    okb = btns.get("OK")
    seen["ok_bottom"] = (okb.winfo_rooty() + okb.winfo_height()) if okb else None
    seen["ok_top"] = okb.winfo_rooty() if okb else None
    # tick the first @ permission box, then press OK
    for c in find_all(d):
        if isinstance(c, ttk.Checkbutton) and "Health" in str(c.cget("text")):
            c.invoke()
    okb.invoke()


def find_all(w):
    for c in w.winfo_children():
        yield c
        yield from find_all(c)


p, seen = run(look_and_ok)
check("dialog no taller than the screen", seen["h"] <= SCREEN_H)
check("OK button found", seen["ok_bottom"] is not None)
check("OK is on screen", seen["ok_top"] >= 0 and seen["ok_bottom"] <= SCREEN_H)
check("OK saved the @ permission", "query" in remoteperms.perms(st, "Mayhem"))


def keys(d, seen):
    # (a test window never gets real keyboard focus, so check the bindings are there rather than typing)
    seen["ret"], seen["esc"] = d.bind("<Return>"), d.bind("<Escape>")
    d.destroy()
p2, s2 = run(keys)
check("Return is bound (saves)", bool(s2.get("ret")))
check("Escape is bound (cancels)", bool(s2.get("esc")))
check("closing without OK saves nothing", "relationship" not in p2)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
