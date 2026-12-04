"""Qzyphus / Dan, 2026-12-04: the mouse wheel changed settings while scrolling the Settings window. The wheel over a
dropdown or number box must leave its value alone and scroll the page instead."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
import tkinter as tk
from tkinter import ttk
from mudpilot import wheelguard, app
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

root = tk.Tk()
root.geometry("400x200")
gone = wheelguard.install(root)
check(f"wheel bindings taken off dropdowns / number boxes ({gone})",
      any(c == "TCombobox" for c, _ in gone) and any(c == "TSpinbox" for c, _ in gone))

class Dummy:
    _wrap_long = lambda self, w: None
nb = ttk.Notebook(root)
nb.pack(fill="both", expand=True)
box = {}
def build(cv):
    f = ttk.Frame(cv)
    for i in range(40):
        ttk.Label(f, text=f"row {i}").pack(anchor="w")
        if i == 3:
            box["cb"] = ttk.Combobox(f, values=["one", "two", "three"], state="readonly")
            box["cb"].set("one")
            box["cb"].pack(anchor="w")
            box["sp"] = ttk.Spinbox(f, from_=0, to=100)
            box["sp"].set(50)
            box["sp"].pack(anchor="w")
    return f
page = app.App._scrolled(Dummy(), nb, build)
nb.add(page, text="Settings")
root.update()
cv = next(w for w in page.winfo_children() if isinstance(w, tk.Canvas))
top0 = cv.yview()[0]
for w in (box["cb"], box["sp"]):
    for _ in range(3):
        w.event_generate("<MouseWheel>", delta=-120, when="now")
root.update()
check(f"dropdown unchanged ({box['cb'].get()})", box["cb"].get() == "one")
check(f"number box unchanged ({box['sp'].get()})", box["sp"].get() == "50")
check(f"page scrolled instead ({top0:.2f} → {cv.yview()[0]:.2f})", cv.yview()[0] > top0)
root.destroy()
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
