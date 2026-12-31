"""Dan, 12-29 (players asked for get-all / deposit-all buttons): your own toolbar buttons, none shown by default;
Customize toolbar… adds them (Get all / Deposit all quick-adds) and hides switches. Click = you; double-click = you
and every party member ('/<name> @do <cmd>')."""
import os, sys, tempfile, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", tempfile.mkdtemp(prefix="mudpilot_cmdbtn_"))
import tkinter as tk
from mudpilot import app, config, cmdbuttons
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

# ---- the helpers
check("as_macro adds ^M", cmdbuttons.as_macro("get all") == "get all^M")
check("…not twice", cmdbuttons.as_macro("get all^M") == "get all^M")
check("party tells skip me", cmdbuttons.party_cmds("deposit all", {"Miserable": {}, "Tank Abbot": {}, "Tommy": {}},
                                                   "Miserable") == ["/Tank @do deposit all", "/Tommy @do deposit all"])
check("clean drops empty ones", cmdbuttons.clean([{"label": "x", "cmd": ""}, {"label": "Get all", "cmd": "get all"}, 5])
      == [{"label": "Get all", "cmd": "get all"}])

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
check("no buttons of your own by default", st.command_buttons == [] and st.toolbar_hidden == [])
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
sent, macros, logs = [], [], []
s.send = lambda c, from_bot=False: sent.append(c)

root = tk.Tk(); root.withdraw()
class D: pass
d = D(); d.s = s; d.root = root; d.add_log = logs.append
d.run_macro = macros.append
d._toolbar_menu = lambda e, key=None: None
holder = tk.Frame(root)
bar = cmdbuttons.Bar(d, holder, "#111", "#eee", "#888")
check("nothing on the toolbar by default", not bar.frame.winfo_children())

st.command_buttons = [{"label": "Get all", "cmd": "get all"}, {"label": "Deposit all", "cmd": "deposit all"}]
bar.build()
ws = bar.frame.winfo_children()
check(f"two buttons after adding ({[w.cget('text') for w in ws]})", [w.cget("text") for w in ws] == ["Get all", "Deposit all"])

def pump(secs):
    end = time.time() + secs
    while time.time() < end:
        root.update(); time.sleep(0.01)

bar._click(0, st.command_buttons[0]); pump(0.5)
check(f"click: get all for you ({macros})", macros == ["get all^M"])
s.state.party = {"Miserable": {}, "Tank": {}, "Tommy": {}}
macros.clear(); sent.clear()
b = st.command_buttons[1]
bar._click(1, b); bar._double(1, b); bar._click(1, b); pump(0.6)
check(f"double-click: deposit all once for you ({macros})", macros == ["deposit all^M"])
check(f"…and each member asked ({sent})", sent == ["/Tank @do deposit all", "/Tommy @do deposit all"])

# ---- Customize window: quick-add + hide a switch
calls = []
d.toolbar_changed = lambda: calls.append(1)
st.command_buttons = []
w = cmdbuttons.Customize(d, app.QUICK_BUTTONS)
w._preset("Deposit all", "deposit all")
first = app.QUICK_BUTTONS[0][0]
w.show[first].set(False)
w._save()
check(f"saved: Deposit all button ({st.command_buttons})", st.command_buttons == [{"label": "Deposit all", "cmd": "deposit all"}])
check(f"…{first} hidden ({st.toolbar_hidden})", st.toolbar_hidden == [first])
check("…toolbar rebuilt", calls == [1])

# ---- a hidden switch isn't packed
class B:
    def __init__(self): self.packed = False
    def pack_forget(self): self.packed = False
    def pack(self, **k): self.packed = True
d.quick = {k: B() for k, _l, _t in app.QUICK_BUTTONS}
app.App._toolbar_pack(d) if hasattr(d, "_toolbar_keys") else None
d._toolbar_keys = lambda: [k for k, _l, _t in app.QUICK_BUTTONS]
app.App._toolbar_pack(d)
check("hidden switch not on the toolbar", not d.quick[first].packed and d.quick[app.QUICK_BUTTONS[1][0]].packed)
root.destroy()
print("ALL PASS" if ok else "SOME FAILED")
sys.stdout.flush()
os._exit(0 if ok else 1)
