"""UI bug hunt 2026-11-29: float settings kept their decimals (an IntVar made 2.5 into 2); a folder row picked in the
Loops list says so instead of doing nothing; settings that
can't be saved are logged, not a Tk traceback; the Paths tab's Go to / Loops / Paths buttons are logged ("You: ...")."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
import tkinter as tk
from tkinter import ttk
from mudpilot import config, uilog
from mudpilot import app as A
ok = True
def check(n, c):
    global ok; ok &= bool(c); print((("PASS " if c else "FAIL ") + n).encode("ascii", "replace").decode())

# --- which Tk variable each setting gets
check("party_check_secs (float, default 5) -> float", A.setting_var_kind("party_check_secs", 5) == "float")
check("comeback_wait_mins -> float", A.setting_var_kind("comeback_wait_mins", 5) == "float")
check("spell_round_secs 4.5 -> float", A.setting_var_kind("spell_round_secs", 4.5) == "float")
check("an int setting stays int", A.setting_var_kind("rest_below_hp", 60) == "int")
check("bool", A.setting_var_kind("auto_rest", True) == "bool")
check("list", A.setting_var_kind("avoid_rooms", []) == "list")
check("str", A.setting_var_kind("my_name", "x") == "str")
check("unknown key, int value -> int", A.setting_var_kind("no_such_setting", 3) == "int")

root = tk.Tk(); root.withdraw()

class S:  # just enough Session
    pass
a = A.App.__new__(A.App)
a.root = root
a.s = S()
st = config.Settings(); st.save = lambda: None
a.s.settings = st
a._vars, a._save_after = {}, None
logs = []
a.add_log = logs.append
v = a._var("party_check_secs")
v.set(2.5)
check(f"typed 2.5 kept as 2.5 ({st.party_check_secs!r})", st.party_check_secs == 2.5)
v2 = a._var("rest_below_hp")
v2.set(55)
check("int setting still saves", st.rest_below_hp == 55)

# a save that fails is logged (save_quietly), not raised out of Tk's after callback
def boom():
    raise OSError("disk full")
st.save = boom
try:
    a._save_and_log()
    check("failed save didn't raise", True)
except OSError:
    check("failed save didn't raise", False)
check(f"...and said so in the log ({logs})", any("Couldn't save your settings" in x for x in logs))
st.save = lambda: None

# --- folder row selected in the Loops list
shown = []
A.messagebox.showinfo = lambda *x, **k: shown.append(x)
a.tree = ttk.Treeview(root)
a.tree.insert("", "end", iid="folder:Golden Spire", text="Golden Spire")
a.tree.selection_set("folder:Golden Spire")
a.s.paths = []
check("folder row -> no path", a._selected_path() is None)
check(f"...and says to open the folder ({shown})", shown and "folder" in shown[-1][1])

# --- uilog: a button-look radio (Paths tab mode) is logged; a settings radio isn't
got = []
class Sess:
    def log(self, m): got.append(m)
uilog._session = Sess()
uilog._last.update(msg=None, t=0)
mode = tk.StringVar(value="loop")
rb = tk.Radiobutton(root, text="Go to room", variable=mode, value="goto", indicatoron=False)
uilog._clicked(type("E", (), {"widget": rb})())
check(f"Paths mode button logged ({got})", got == ["You: clicked 'Go to room'"])
got.clear()
rb2 = ttk.Radiobutton(root, text="Begin looping at", variable=mode, value="loop")
uilog._clicked(type("E", (), {"widget": rb2})())
cb = ttk.Checkbutton(root, text="Auto rest")
uilog._clicked(type("E", (), {"widget": cb})())
check("settings radio / checkbox not logged as clicks", got == [])
uilog._session = None
root.destroy()

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
