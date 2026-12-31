"""Dan, 12-26: "for paradigm only let's add a more button below blesses to add extras. Paradigm doesn't have a 10
bless limit like majormud does." Paradigm: a More button under Bless spells / Party bless spells adds 5 slots each
press, and the extra slots save like the first ten. Other boards: 10 slots, no More — but a saved 11th bless still
gets a slot (the slots are what gets saved, so a hidden one would be dropped)."""
import os, sys, types
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tkinter as tk
from tkinter import ttk
from mudpilot.app import App
from mudpilot import config
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

root = tk.Tk(); root.withdraw()


def build(paradigm, buffs, pbs=()):
    cfg = config.Settings(); cfg.save = lambda: None; cfg.save_quietly = lambda log=None: None
    cfg.buffs = list(buffs); cfg.party_blesses = list(pbs)
    app = object.__new__(App)
    logs = []
    app.root, app._save_after = root, None
    app.s = types.SimpleNamespace(settings=cfg, world=types.SimpleNamespace(paradigm=paradigm), log=logs.append)
    app._check = lambda parent, key, text: ttk.Checkbutton(parent, text=text)
    app._var = lambda key: tk.StringVar()
    app._bless_choices = lambda: ["bles", "prot"]
    app.refresh_buffs = lambda: None
    app._ui_pending = lambda *a: None
    app._save_and_log = lambda *a: None
    app.open_bless_rules = app.add_item_bless = lambda *a: None
    # Settings → Blesses (docs/settings-reorg): My blesses and Party blesses are two sections of one topic
    from mudpilot import settings_editors as E
    f = ttk.Frame(root)
    for title, ed in (("Bless spells", E.my_blesses), ("Party bless spells", E.party_blesses)):
        box = ttk.LabelFrame(f, text=title)
        box.pack()
        ed(app, box).pack()
    return app, cfg, f, logs


def in_party(b):
    while b is not None and b.winfo_class() != "TLabelframe":
        b = b.master
    return "Party" in str(b.cget("text"))


def buttons(w, text):
    out, stack = [], [w]
    while stack:
        x = stack.pop(); stack.extend(x.winfo_children())
        if x.winfo_class() == "TButton" and str(x.cget("text")) == text:
            out.append(x)
    return out


# --- Paradigm: More adds 5, extra slots save
app, cfg, f, logs = build(True, [])
check(f"Paradigm: 10 slots to start ({len(app.sb_vars)})", len(app.sb_vars) == 10 and len(app.pb_vars) == 10)
more = buttons(f, "More")
check(f"Paradigm: two More buttons (bless + party) ({len(more)})", len(more) == 2)
more.sort(key=in_party)
more[0].invoke()
check(f"More: 15 bless slots ({len(app.sb_vars)}, mana boxes {len(app.sb_mvars)})",
      len(app.sb_vars) == 15 and len(app.sb_mvars) == 15)
for i, c in enumerate(["b%d" % n for n in range(12)]):
    app.sb_vars[i][1].set(c)
app._sb_apply()
check(f"12 blesses saved ({len(cfg.buffs)})", [b["cast"] for b in cfg.buffs] == ["b%d" % n for n in range(12)])
app.sb_mvars[11].set("40"); app._sb_apply()
check("the 12th slot's Min MA % saves", next(b for b in cfg.buffs if b["cast"] == "b11").get("min_mana_pct") == 40)
pend = root.tk.call("after", "info")
check(f"typing in an extra slot queues the save ({len(pend)} pending)", len(pend) >= 1)
more[1].invoke()
for i in range(11):
    app.pb_vars[i][1].set("p%d" % i)
app._pb_apply()
check(f"11 party blesses saved ({len(cfg.party_blesses)})", len(cfg.party_blesses) == 11)
check(f"More is logged ({logs})", any("More bless slots" in l for l in logs))

# --- Fewer: blank slots past 10 go, filled ones stay (moved up into gaps)
fewer = buttons(f, "Fewer")
check(f"Paradigm: two Fewer buttons ({len(fewer)})", len(fewer) == 2)
fewer.sort(key=in_party)
more[1].invoke()                                          # party: 20 slots, 11 filled
app.pb_vars[3][1].set("")                                 # a gap: 10 filled
fewer[1].invoke()
app._pb_apply()
check(f"Fewer: party back to 10 slots ({len(app.pb_vars)}, mana {len(app.pb_mvars)})",
      len(app.pb_vars) == 10 and len(app.pb_mvars) == 10)
check(f"…filled ones kept, moved up ({[v[1].get() for v in app.pb_vars]})",
      [v[1].get() for v in app.pb_vars] == ["p0", "p1", "p2", "p4", "p5", "p6", "p7", "p8", "p9", "p10"])
check(f"…and saved ({[b['cast'] for b in cfg.party_blesses]})",
      [b["cast"] for b in cfg.party_blesses] == ["p0", "p1", "p2", "p4", "p5", "p6", "p7", "p8", "p9", "p10"])
fewer[0].invoke()                                         # bless: 15 slots, 12 filled → 12
app._sb_apply()
check(f"Fewer: blesses keep all 12 filled ({len(app.sb_vars)}, saved {len(cfg.buffs)})",
      len(app.sb_vars) == 12 and len(cfg.buffs) == 12)
check("the 12th slot's Min MA % survives Fewer",
      next(b for b in cfg.buffs if b["cast"] == "b11").get("min_mana_pct") == 40)
check(f"Fewer is logged", any("Fewer bless slots" in l for l in logs))

# --- other boards: no More; a saved 12th still has a slot and survives a save
saved = [{"cast": "c%d" % n, "every": 0, "name": "c%d" % n} for n in range(12)]
app, cfg, f, logs = build(False, saved)
check("stock board: no More button", not buttons(f, "More"))
check(f"stock board with 12 saved: 12 slots ({len(app.sb_vars)})", len(app.sb_vars) == 12)
app._sb_apply()
check(f"…and a save keeps all 12 ({len(cfg.buffs)})", len(cfg.buffs) == 12)
app, cfg, f, logs = build(False, [])
check(f"stock board, none saved: 10 slots ({len(app.sb_vars)})", len(app.sb_vars) == 10)

root.destroy()
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
