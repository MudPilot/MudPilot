"""Settings → Basic page + search (bug_hunt/SETTINGS_BASIC_PLAN.md steps 1-3, Dan 2026-12-06). Builds the real main
window in a throw-away data folder: Basic is the first tab, every Basic control is bound to a real setting (the same
Tk variable the Advanced tabs use, so the two stay in sync), every "more…" link opens its Advanced tab at a control
bound to that setting, the 15 Advanced tabs are all still there, and the search box finds 'rest' and jumps to it.
Nothing is saved (Settings.save stubbed)."""
import os, sys, tempfile, dataclasses
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
TMP = tempfile.mkdtemp(prefix="mp_settings_basic_")
os.environ["MUDPILOT_DATA_DIR"] = TMP
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
import tkinter as tk
from mudpilot import config, app as A, settings_basic as SB
ok = True
def check(n, c):
    global ok; ok &= bool(c); print((("PASS " if c else "FAIL ") + n).encode("ascii", "replace").decode())

check("throw-away data folder", os.path.normcase(os.path.abspath(config.DATA_DIR)) == os.path.normcase(os.path.abspath(TMP)))
A.App.ask_board_first_run = lambda self: None
A.App.check_updates = lambda self, quiet=True: None
config.Settings.save = lambda self, *a, **k: None
root = tk.Tk()
app = A.App(root)
app.s.settings.save = lambda *a, **k: None
root.update()
cfg = app.s.settings
fields = {f.name for f in dataclasses.fields(config.Settings)}
nb = app.settings_nb

# --- tabs: Basic first, the Advanced ones all still there
names = [nb.tab(t, "text") for t in nb.tabs()]
check(f"Basic is the first tab ({names[:3]})", names[0] == "Basic")
check("Basic is selected when Settings opens", nb.select() == str(app.settings_tabs["Basic"]))
check("all 14 Advanced tabs there", all(n in names for n in A.SETTINGS_TABS) and len(A.SETTINGS_TABS) == 14)
check("separator tab can't be picked", nb.tab(nb.tabs()[1], "state") == "disabled")

# --- every Basic control maps to a real setting, on the shared Tk variable
ctl = app._basic_controls
check(f"Basic has the everyday controls ({len(ctl)})", 30 <= len(ctl) <= 60)
bad = [k for keys, _w in ctl for k in keys if k not in fields]
check(f"every Basic key is a real setting ({bad})", not bad)
wrong = []
for keys, w in ctl:
    if len(keys) != 1:
        continue
    opt = "variable" if w.winfo_class() in ("TCheckbutton", "TRadiobutton") else "textvariable"
    if str(w.cget(opt)) != str(app._vars[keys[0]]):
        wrong.append(keys[0])
check(f"each control uses the same Tk variable as the Advanced tabs ({wrong})", not wrong)
known = {str(app._vars[k]) for keys, _w in ctl for k in keys if k in app._vars} | {str(app._basic_mode_var)}
stray = []
for w in SB._walk(app.settings_tabs["Basic"]._inner):
    for opt in ("variable", "textvariable"):
        try:
            v = str(w.cget(opt))
        except tk.TclError:
            continue
        if v and v not in known:
            stray.append((w.winfo_class(), v))
check(f"no Basic control writes anywhere but a setting ({stray})", not stray)
want = {"attack_cmd", "auto_spells", "multi_spell", "max_off_casts", "pre_attack_spell", "danger_opener_spell",
        "heal_cmd", "heal_pct", "major_heal_cmd", "auto_bless", "rest_below_hp", "rest_below_ma", "run_pct",
        "party_leader", "loot_cash", "drop_default_junk", "hangup_on_pvp", "hands_off", "no_wait", "username"}
have = {k for keys, _w in ctl for k in keys}
check(f"plan's everyday settings are on Basic (missing {sorted(want - have)})", want <= have)
check("melee command offers jumpkick", any("jumpkick" in c for c in SB.MELEE_CMDS))

# --- the two places stay in sync
cfg.rest_below_hp = 60
app._vars["rest_below_hp"].set(41); root.update()
check(f"Basic rest below HP → setting ({cfg.rest_below_hp})", cfg.rest_below_hp == 41)
app._vars["rest_below_hp"].set(60)
for mode, (comb, sneak) in (("sneak", (True, True)), ("run", (False, False)), ("fight", (True, False))):
    app._basic_mode_var.set(mode); SB._set_mode(app, mode); root.update()
    check(f"combat mode {mode} → auto_combat {cfg.auto_combat}, sneak_by {cfg.sneak_by}",
          (cfg.auto_combat, cfg.sneak_by) == (comb, sneak))
app.set_combat_mode("run", why="test"); root.update()
check(f"toolbar Combat → Basic radio follows ({app._basic_mode_var.get()})", app._basic_mode_var.get() == "run")
app.set_combat_mode("fight", why="test")

# --- "more…" links: each opens its Advanced tab at a control bound to the section's setting
mores = [w for w in SB._walk(app.settings_tabs["Basic"]._inner) if getattr(w, "_mp_more", None)]
check(f"a more… link in each section ({len(mores)})", len(mores) == len(SB.SECTIONS))
for tab, key in (m._mp_more for m in mores):
    check(f"more… → {tab} tab", SB.jump_to_key(app, tab, key) and nb.select() == str(app.settings_tabs[tab]))
    found = any(str(w.cget(o)) == str(app._vars[key]) for w in SB._walk(app.settings_tabs[tab]._inner)
                for o in ("variable", "textvariable") if o in w.keys())
    check(f"...and {tab} has a control for {key}", found)

# --- search
hits = SB.search(app, "rest")
tabs = {t for t, _w, _x in hits}
check(f"search 'rest' finds rows ({len(hits)}, tabs {sorted(tabs)})", len(hits) >= 5 and "Heal & rest" in tabs and "Basic" in tabs)
check("...label matches first", "rest" in hits[0][2].lower())
check("search 'rest below hp' narrows it", any("Rest below HP" in x for _t, _w, x in SB.search(app, "rest below hp")))
check("tooltips are searched too ('room curse' only in a tip)", any(t == "Combat" for t, _w, _x in SB.search(app, "room curse")))
check("nothing for gibberish", SB.search(app, "zzqqxx") == [])
tab, w, _t = next(h for h in hits if h[0] == "Heal & rest")
check("click a result → its tab", SB.jump_to(app, tab, w) and nb.select() == str(app.settings_tabs["Heal & rest"]))
app.settings_search_var.set("rest"); root.update()
box = app.settings_search_box
check(f"typing shows the results list ({box.size()})", box.winfo_manager() and box.size() >= 5)
box.selection_set(0); box.event_generate("<<ListboxSelect>>"); root.update()
check("picking a result jumps there", nb.select() == str(app.settings_tabs[hits[0][0]]))
app.settings_search_var.set(""); root.update()
check("cleared box hides the list", not box.winfo_manager())
mb = root.nametowidget(root["menu"])
om = [root.nametowidget(mb.entrycget(i, "menu")) for i in range(mb.index("end") + 1)
      if mb.type(i) == "cascade" and mb.entrycget(i, "label") == "Options"]
labels = [om[0].entrycget(i, "label") for i in range(om[0].index("end") + 1) if om[0].type(i) == "command"] if om else []
check("Options menu has Basic…", "Basic…" in labels)

# --- the window can be rebuilt (adding an item bless rebuilds it) and search still works
app.settings_win.destroy(); app._build_settings(); root.update()
check("rebuilt window: Basic first again", app.settings_nb.tab(app.settings_nb.tabs()[0], "text") == "Basic")
check("rebuilt window: search still finds 'rest'", len(SB.search(app, "rest")) >= 5)
try:
    root.destroy()
except tk.TclError:
    pass
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
