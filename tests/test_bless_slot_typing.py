"""Report 12-15 (stock board, warlock): typing 'smit' into a Bless spells slot cast 's' (a move south), 'sm' and 'smi'
— every keystroke went straight into settings.buffs and the bot cast it. A slot now takes effect once the typing has
settled (1.5 s), never while the box still holds a half-typed name, and at once when you leave the box."""
import os, sys, time, types
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tkinter as tk
from mudpilot.app import App

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

root = tk.Tk()
root.withdraw()
cfg = types.SimpleNamespace(buffs=[], party_blesses=[], save_quietly=lambda log=None: None)
app = object.__new__(App)
app.root = root
app.s = types.SimpleNamespace(settings=cfg)
app._save_after = None
app.add_log = lambda *a: None
app.BLESS_SLOT_SETTLE_MS = 200
pv, cv, sv = tk.BooleanVar(value=False), tk.StringVar(value=""), tk.StringVar(value="0")
app.sb_vars = [(pv, cv, sv)]
pcv, psv = tk.StringVar(value=""), tk.StringVar(value="0")
app.pb_vars = [(tk.BooleanVar(), pcv, psv)]

def pump(secs):
    end = time.time() + secs
    while time.time() < end:
        root.update()
        time.sleep(0.01)

typing = {"on": False}
app._bless_typing = lambda: typing["on"]
for txt in ("s", "sm", "smi", "smit"):
    cv.set(txt)
    app._sb_save()
    check(f"'{txt}' typed: nothing live yet ({cfg.buffs})", cfg.buffs == [])
    pump(0.05)
pump(0.4)
check(f"settled: only 'smit' ({[b['cast'] for b in cfg.buffs]})", [b["cast"] for b in cfg.buffs] == ["smit"])

typing["on"] = True                     # still in the box with a half-typed name
cv.set("bl")
app._sb_save()
pump(0.6)
check(f"half-typed while still in the box: kept 'smit' ({[b['cast'] for b in cfg.buffs]})",
      [b["cast"] for b in cfg.buffs] == ["smit"])
cv.set("blur")
typing["on"] = False
pump(0.4)
check(f"finished typing: 'blur' ({[b['cast'] for b in cfg.buffs]})", [b["cast"] for b in cfg.buffs] == ["blur"])

app.BLESS_SLOT_SETTLE_MS = 60000
cv.set("smit")
app._sb_save()
check("before leaving the box: unchanged", [b["cast"] for b in cfg.buffs] == ["blur"])
App._bless_flush(app)
check(f"left the box: applied at once ({[b['cast'] for b in cfg.buffs]})", [b["cast"] for b in cfg.buffs] == ["smit"])

pcv.set("g")
app._pb_save()
check("party bless slot: not live while typing", cfg.party_blesses == [])
pcv.set("gpro")
app._pb_save()
App._bless_flush(app)
check(f"party bless applied on leaving ({cfg.party_blesses})", [b["cast"] for b in cfg.party_blesses] == ["gpro"])

# _bless_typing itself: half-typed name in a slot box = typing; a known spell, another widget or the drop-down
class Box:
    def __init__(self, v): self.v = v
    def get(self): return self.v
box, other = Box("sm"), Box("x")
fake = types.SimpleNamespace(focus="box", tk=None)
fake.tk = types.SimpleNamespace(call=lambda *a: fake.focus)
fake.nametowidget = lambda p: {"box": box, "other": other}[p]
t = object.__new__(App)
t.root = fake
t._bless_combos = {box: ["smit", "blur"]}
check("half-typed in a slot: typing", App._bless_typing(t) is True)
box.v = "smit"
check("a known spell in the slot: not typing", App._bless_typing(t) is False)
box.v = "sm"
fake.focus = "other"
check("focus elsewhere: not typing", App._bless_typing(t) is False)
fake.focus = ".!combobox.popdown.f.l"
check("drop-down list open: still choosing", App._bless_typing(t) is True)
fake.focus = ""
check("nothing focused: not typing", App._bless_typing(t) is False)

root.destroy()
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
