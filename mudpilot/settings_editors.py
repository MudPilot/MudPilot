"""The Settings window's special editors (docs/settings-reorg): tables, lists and the merged controls, each drawn
into its section by settings_advanced (Advanced) or settings_basic (Basic). Most were parts of the old tab builders
in app.py, moved here as they were; they keep the same App handles (app.rs_tree, app.logon_vars, app.sb_vars…) so
the code that refreshes them is unchanged.

Merged controls (proposal section 4) read the old keys and write them only when the player changes the control, so
nobody's saved file is rewritten just by opening Settings."""
import tkinter as tk
from tkinter import ttk, messagebox

from . import config

PANEL = "#151a21"
TEXT = "#e0e6ef"


def _Tip(w, text):
    from .app import Tip
    return Tip(w, text)


def _soon_save(app, fn=None):
    if app._save_after:
        try:
            app.root.after_cancel(app._save_after)
        except tk.TclError:
            pass
    app._save_after = app.root.after(600, fn or app._save_and_log)


def _write(app, key, value):
    """A merged control changed: write the old key through its Tk variable (logged and saved like any change)."""
    v = app._vars.get(key)
    if v is not None:
        try:
            v.set(", ".join(value) if isinstance(value, list) else value)
            return
        except tk.TclError:
            pass
    app._ui_pending(key)
    setattr(app.s.settings, key, value)
    _soon_save(app)


# ============================================================================================ merged controls
def attack_first(app, parent):
    """#1: 'Attack in reverse order' + 'biggest threat first' → one choice. Biggest wins over reverse (the code sorts
    after reversing), so an old file with both on shows "the biggest threat"."""
    fr = ttk.Frame(parent)
    ttk.Label(fr, text="Attack first").pack(side="left", padx=(0, 8))
    big, rev = app._var("target_biggest"), app._var("attack_reverse")
    opts = (("biggest", "the biggest threat (most exp)"), ("first", "the first listed"), ("last", "the last listed"))
    sv = tk.StringVar()

    def now():
        return "biggest" if big.get() else "last" if rev.get() else "first"

    def show(*_a):
        try:
            sv.set(dict(opts)[now()])
        except tk.TclError:
            pass
    cb = ttk.Combobox(fr, textvariable=sv, values=[t for _k, t in opts], width=28, state="readonly")
    cb.pack(side="left")

    def picked(_e=None):
        k = {t: k for k, t in opts}.get(sv.get())
        if k is None or k == now():
            return
        _write(app, "target_biggest", k == "biggest")
        _write(app, "attack_reverse", k == "last")
    cb.bind("<<ComboboxSelected>>", picked)
    for v in (big, rev):
        v.trace_add("write", show)
    show()
    ttk.Label(fr, text="which monster in the room gets hit first", style="Muted.TLabel").pack(side="left", padx=8)
    fr._mp_choice = cb
    return fr


def remote_on(app, parent):
    """#3: 'Allow remote @commands' + 'Disallow all remote control' → one tick, on only when the first is on and the
    second off (what they did together)."""
    on, off = app._var("remote_enabled"), app._var("disallow_remote")
    bv = tk.BooleanVar()

    def show(*_a):
        try:
            bv.set(bool(on.get()) and not bool(off.get()))
        except tk.TclError:
            pass

    def click():
        want = bool(bv.get())
        _write(app, "remote_enabled", want)
        _write(app, "disallow_remote", not want)
    cb = ttk.Checkbutton(parent, text="Let other players control me with @commands", variable=bv, command=click)
    for v in (on, off):
        v.trace_add("write", show)
    show()
    cb._mp_var = bv
    return cb


def bash_help(app, parent):
    """#2: 'Help leader bash doors' and 'bash with the member I see bashing' were one job: one tick (it writes both)."""
    fb = app._var("follower_bash_help")
    bv = tk.BooleanVar()

    def show(*_a):
        try:
            bv.set(bool(fb.get()))
        except tk.TclError:
            pass

    def click():
        _write(app, "follower_bash_help", bool(bv.get()))
        _write(app, "help_bash", bool(bv.get()))
    cb = ttk.Checkbutton(parent, text="Help bash a door the leader or a party member is bashing", variable=bv,
                         command=click)
    fb.trace_add("write", show)
    show()
    return cb


def mana_floor(app, parent):
    """#4: two mana floors for attack spells (points and %) → the % box. An old file with points and no % shows the
    points as a % of max mana once that's known; nothing is written until you change the box."""
    fr = ttk.Frame(parent)
    pct, pts = app._var("spell_mana_reserve_pct"), app._var("spell_mana_reserve")
    sv = tk.StringVar()
    note = ttk.Label(fr, text="", style="Muted.TLabel")

    def show(*_a):
        try:
            p, n = int(pct.get() or 0), int(pts.get() or 0)
        except (tk.TclError, ValueError):
            return
        mx = int(getattr(app.s.state, "max_ma", 0) or 0)
        if not p and n > 0:
            sv.set(str(min(100, round(n * 100 / mx))) if mx else "0")
            note.configure(text=f"(saved as {n} mana points" + (")" if mx else " — 'st' in the game shows the %)"))
        else:
            sv.set(str(p))
            note.configure(text="")

    def typed(*_a):
        try:
            v = max(0, min(100, int(float(sv.get() or 0))))
        except ValueError:
            return
        try:
            if v == int(pct.get() or 0) and not int(pts.get() or 0):
                return
        except (tk.TclError, ValueError):
            pass
        _write(app, "spell_mana_reserve_pct", v)
        _write(app, "spell_mana_reserve", 0)
    ttk.Label(fr, text="Keep").pack(side="left")
    sp = ttk.Spinbox(fr, from_=0, to=100, width=4, textvariable=sv, command=typed)
    sp.pack(side="left", padx=4)
    sp.bind("<KeyRelease>", lambda e: app.root.after(400, typed))
    sp.bind("<FocusOut>", typed)
    ttk.Label(fr, text="% mana back — no attack spells under it").pack(side="left")
    ttk.Label(fr, text="0 = spend it all", style="Muted.TLabel").pack(side="left", padx=8)
    note.pack(side="left")
    for v in (pct, pts):
        v.trace_add("write", show)
    show()
    _Tip(fr, "Below this much mana, attack spells stop and MudPilot melees (a caster that won't melee backs off a room "
             "to rest). Heals, cures and blesses still cast.")
    fr._mp_spin = sp
    return fr


def area_row(app, parent):
    """#5: the Nuke button, 'Use area spells when there are at least' and the number → one row: the tick is the Nuke
    button, the number multi_min_mobs. (The old 'at least' tick stays on and isn't shown; ticking writes it on.)"""
    fr = ttk.Frame(parent)
    nuke, use = app._var("auto_nuke"), app._var("use_area_min")
    bv = tk.BooleanVar()

    def show(*_a):
        try:
            bv.set(bool(nuke.get()) and bool(use.get()))
        except tk.TclError:
            pass

    def click():
        _write(app, "auto_nuke", bool(bv.get()))
        if bv.get():
            _write(app, "use_area_min", True)
    cb = ttk.Checkbutton(fr, text="Use area spells at", variable=bv, command=click)
    cb.pack(side="left")
    ttk.Spinbox(fr, from_=2, to=20, width=4, textvariable=app._var("multi_min_mobs")).pack(side="left", padx=4)
    ttk.Label(fr, text="or more monsters").pack(side="left")
    ttk.Label(fr, text="the Nuke button", style="Muted.TLabel").pack(side="left", padx=8)
    for v in (nuke, use):
        v.trace_add("write", show)
    show()
    return fr


def after_hangup(app, parent):
    """#6: 'Relog instead of hanging', 'Stay offline (minutes)' and 'don't relog after a low-HP hang-up' → one
    choice. A low-HP hang-up always waits (that setting wins over relog, as before); choosing here keeps it on."""
    fr = ttk.Frame(parent)
    relog, mins, sod = app._var("relog_instead_of_hang"), app._var("hangup_stay_offline"), app._var("stop_on_danger")
    ch = tk.StringVar()
    mv = tk.StringVar()

    def now():
        try:
            return "relog" if relog.get() else "wait" if int(mins.get() or 0) > 0 else "off"
        except (tk.TclError, ValueError):
            return "off"

    def show(*_a):
        ch.set(now())
        try:
            m = int(mins.get() or 0)
        except (tk.TclError, ValueError):
            m = 0
        if m > 0 or not mv.get():
            mv.set(str(m or 10))

    def pick():
        c = ch.get()
        _write(app, "stop_on_danger", True)
        if c == "relog":
            _write(app, "relog_instead_of_hang", True)
            return
        _write(app, "relog_instead_of_hang", False)
        try:
            m = max(1, int(float(mv.get() or 10)))
        except ValueError:
            m = 10
        _write(app, "hangup_stay_offline", m if c == "wait" else 0)

    def minutes(*_a):
        if ch.get() == "wait":
            pick()
    r1 = ttk.Frame(fr)
    r1.pack(anchor="w")
    ttk.Label(r1, text="After a hang-up:").pack(side="left", padx=(0, 6))
    ttk.Radiobutton(r1, text="stay off, then log back in after", value="wait", variable=ch,
                    command=pick).pack(side="left")
    sp = ttk.Spinbox(r1, from_=1, to=1440, width=5, textvariable=mv, command=minutes)
    sp.pack(side="left", padx=4)
    sp.bind("<FocusOut>", minutes)
    sp.bind("<Return>", minutes)
    ttk.Label(r1, text="min").pack(side="left", padx=(0, 10))
    ttk.Radiobutton(r1, text="log straight back in", value="relog", variable=ch, command=pick).pack(side="left")
    ttk.Radiobutton(r1, text="stay off until I reconnect", value="off", variable=ch,
                    command=pick).pack(side="left", padx=(10, 0))
    ttk.Label(fr, text="A low-HP hang-up always waits for you — it never logs straight back in.",
              style="Muted.TLabel").pack(anchor="w", padx=(4, 0))
    for v in (relog, mins, sod):
        v.trace_add("write", show)
    show()
    return fr


def party_heal_mana(app, parent):
    """#11: the party-heal mana floor, shown once: 'Party heals use my mana limits' — untick for their own two boxes."""
    fr = ttk.Frame(parent)
    same = app._var("party_heal_ma_same")
    ttk.Checkbutton(fr, text="Party heals use my mana limits (Heal spells, above)", variable=same).pack(anchor="w")
    row = ttk.Frame(fr)
    row.pack(anchor="w", padx=(22, 0))
    spins = []
    for lbl, k in (("…or their own: in a fight, above", "party_heal_min_ma_fight"),
                   ("% mana   out of a fight, above", "party_heal_min_ma_rest")):
        ttk.Label(row, text=lbl).pack(side="left")
        sp = ttk.Spinbox(row, from_=0, to=100, width=4, textvariable=app._var(k))
        sp.pack(side="left", padx=4)
        spins.append(sp)
    ttk.Label(row, text="% mana").pack(side="left")

    def upd(*_a):
        try:
            on = bool(same.get())
        except tk.TclError:
            return
        for sp in spins:
            try:
                sp.state(["disabled"] if on else ["!disabled"])
            except tk.TclError:
                pass
    same.trace_add("write", upd)
    upd()
    return fr


def mode_defaults(app, parent):
    """#10: the toolbar switches' Manual / Auto columns, each 'on / off / don't switch' — 'Ignore manual/auto mode
    defaults' (a tick on another tab) is gone: an old file with it ticked shows every row as "don't switch", and the
    first change writes it off and leaves the others not switching."""
    from .app import QUICK_BUTTONS, MODE_DEFAULT_SKIP
    st = app.s.settings
    fr = ttk.Frame(parent)
    ttk.Label(fr, text="switch", style="Muted.TLabel").grid(row=0, column=0, sticky="w")
    ttk.Label(fr, text="while I'm driving", style="Muted.TLabel").grid(row=0, column=1, sticky="w", padx=8)
    ttk.Label(fr, text="while a loop runs", style="Muted.TLabel").grid(row=0, column=2, sticky="w", padx=8)
    words = ("on", "off", "don't switch")
    app.mode_vars = {}
    r = 1
    for key, label, _tip in QUICK_BUTTONS:
        if key in MODE_DEFAULT_SKIP:
            continue
        ttk.Label(fr, text=label).grid(row=r, column=0, sticky="w", pady=1)
        for c, mode in enumerate(("manual", "auto"), start=1):
            d = st.mode_defaults.setdefault(mode, {})
            d.setdefault(key, key not in ("auto_light", "auto_sneak", "auto_hide", "auto_search",
                                          "hangup_on_player", "look_on_sound"))
            mv = _ModeVar(app, mode, key)
            cb = ttk.Combobox(fr, textvariable=mv.sv, values=words, width=12, state="readonly")
            cb.grid(row=r, column=c, sticky="w", padx=8, pady=1)
            cb.bind("<<ComboboxSelected>>", lambda e, m=mv: m.picked())
            app.mode_vars[(mode, key)] = mv
        r += 1
    ttk.Label(fr, text="When a loop starts or stops, each switch goes to its column's setting; flip a button any time "
                       "to override. Right-click a toolbar button → Keep … off does both columns.",
              style="Muted.TLabel", wraplength=600, justify="left").grid(row=r, column=0, columnspan=3, sticky="w",
                                                                        pady=(4, 0))
    return fr


class _ModeVar:
    """One Manual/Auto cell. Looks like the old BooleanVar to the code that sets it (Keep … off, a config slot)."""

    def __init__(self, app, mode, key):
        self.app, self.mode, self.key = app, mode, key
        self.sv = tk.StringVar(value=self._now())

    def _now(self):
        st = self.app.s.settings
        if st.ignore_mode_defaults:
            return "don't switch"
        v = ((st.mode_defaults or {}).get(self.mode) or {}).get(self.key)
        return "don't switch" if v is None else "on" if v else "off"

    def get(self):
        v = ((self.app.s.settings.mode_defaults or {}).get(self.mode) or {}).get(self.key)
        return bool(v)

    def set(self, value):
        self.sv.set("on" if value else "off")

    def refresh(self):
        self.sv.set(self._now())

    def picked(self):
        st = self.app.s.settings
        self.app._ui_pending("mode_defaults")
        if st.ignore_mode_defaults:
            # every row showed "don't switch": keep that true for the others once the tick goes
            self.app._ui_pending("ignore_mode_defaults")
            st.ignore_mode_defaults = False
            for m in ("manual", "auto"):
                st.mode_defaults[m] = {}
        w = self.sv.get()
        d = st.mode_defaults.setdefault(self.mode, {})
        if w == "don't switch":
            d.pop(self.key, None)
        else:
            d[self.key] = (w == "on")
        for mv in (getattr(self.app, "mode_vars", None) or {}).values():
            if isinstance(mv, _ModeVar):
                mv.refresh()
        _soon_save(self.app)


# ============================================================================================ Basic
def profile(app, parent):
    fr = ttk.Frame(parent)
    ttk.Label(fr, text="Character").pack(side="left", padx=(0, 8))
    ttk.Label(fr, text=getattr(app.s.settings, "profile", "") or "(this character)",
              font=("Segoe UI", 10, "bold")).pack(side="left")
    return fr


def combat_mode(app, parent):
    """The toolbar's Combat button (Fight / Sneak by / Run): two settings, auto_combat + sneak_by."""
    from . import settings_basic as SB
    fr = ttk.Frame(parent)
    ttk.Label(fr, text="When monsters are about").pack(side="left", padx=(0, 8))
    mv = tk.StringVar(value=SB._mode(app))
    app._basic_mode_var = mv
    for val, lbl in (("fight", "Fight"), ("sneak", "Sneak by"), ("run", "Run (combat off)")):
        w = ttk.Radiobutton(fr, text=lbl, variable=mv, value=val, command=lambda: SB._set_mode(app, mv.get()))
        w.pack(side="left", padx=(0, 6))
    for k in ("auto_combat", "sneak_by"):
        app._var(k).trace_add("write", lambda *a: mv.set(SB._mode(app)))
    return fr


def bless_summary(app, parent):
    """Basic: my blesses and the party's, with Edit… to their Advanced sections."""
    from . import settings_basic as SB
    fr = ttk.Frame(parent)
    labs = {}
    for r, (who, sec) in enumerate((("Mine:", "My blesses"), ("Party:", "Party blesses"))):
        ttk.Label(fr, text=who, style="Muted.TLabel").grid(row=r, column=0, sticky="w", padx=(0, 8))
        labs[who] = ttk.Label(fr, text="", wraplength=300, justify="left")
        labs[who].grid(row=r, column=1, sticky="w")
        ttk.Button(fr, text="Edit…", command=lambda s=sec: SB.open_place(app, "Blesses", s)).grid(
            row=r, column=2, sticky="e", padx=(8, 0), pady=1)
    fr.columnconfigure(1, weight=1)

    def refresh():
        cfg = app.s.settings
        mine = [str(b.get("cast", "")).strip() for b in (cfg.buffs or []) if isinstance(b, dict)]
        party = [str(b.get("cast", "")).strip() for b in (cfg.party_blesses or []) if isinstance(b, dict)]
        try:
            labs["Mine:"].configure(text=", ".join(x for x in mine if x) or "none")
            labs["Party:"].configure(text=", ".join(x for x in party if x) or "none")
        except tk.TclError:
            pass
    refresh()
    app.__dict__.setdefault("_basic_refresh", []).append(refresh)
    return fr


# ============================================================================================ Combat
def spell_table(app, parent):
    """What the game says I know, and how each spell does against the monsters in this room."""
    fr = ttk.Frame(parent)
    kf = ttk.Frame(fr)
    kf.pack(fill="x", pady=(0, 4))
    app.sp_known = ttk.Label(kf, text="", style="Muted.TLabel", wraplength=560, justify="left")
    app.sp_known.pack(side="left", fill="x", expand=True)
    ttk.Button(kf, text="Re-read spells", command=app.reread_spells).pack(side="right")
    ttk.Label(fr, text="Against the monsters in this room", style="Head.TLabel").pack(anchor="w", pady=(4, 2))
    cols = ("spell", "elem", "rated", "vs", "pct", "src")
    app.sp_tree = ttk.Treeview(fr, columns=cols, show="headings", height=7)
    for c, w, t in zip(cols, (150, 70, 55, 60, 50, 110), ("Spell", "Element", "Rated", "Vs room", "%", "How")):
        app.sp_tree.heading(c, text=t)
        app.sp_tree.column(c, width=w)
    app.sp_tree.tag_configure("bad", foreground="#ff6b6b")
    app.sp_tree.tag_configure("good", foreground="#a9b4c4")
    app.sp_tree.tag_configure("pick", foreground="#5cff7a")
    app.sp_tree.pack(fill="x")
    app.sp_info = ttk.Label(fr, text="", style="Muted.TLabel", wraplength=560)
    app.sp_info.pack(anchor="w", pady=4)
    app._sp_key = None
    return fr


# ============================================================================================ Healing & resting
def _heal_grid(app, parent, rows, head):
    fr = ttk.Frame(parent)
    for c, t in enumerate(head, start=1):
        ttk.Label(fr, text=t, style="Muted.TLabel").grid(row=0, column=c, sticky="w", padx=(0, 8))
    for i, (lbl, k, pk) in enumerate(rows, start=1):
        ttk.Label(fr, text=lbl).grid(row=i, column=0, sticky="w", pady=1, padx=(0, 10))
        ttk.Entry(fr, textvariable=app._var(k), width=12).grid(row=i, column=1, sticky="w", padx=(0, 8))
        ttk.Spinbox(fr, from_=0, to=100, width=5, textvariable=app._var(pk)).grid(row=i, column=2, sticky="w")
    return fr


def heal_table(app, parent):
    fr = _heal_grid(app, parent, (("Minor", "heal_cmd", "heal_pct"), ("Big", "major_heal_cmd", "major_heal_pct"),
                                  ("Biggest", "greater_heal_cmd", "greater_heal_pct")), ("spell", "below HP %"))
    ttk.Label(fr, text="the biggest one under its line goes out · blank = not used", style="Muted.TLabel").grid(
        row=4, column=0, columnspan=4, sticky="w")
    return fr


def party_heal_table(app, parent):
    fr = _heal_grid(app, parent, (("Minor", "party_heal_cmd", "party_heal_pct"),
                                  ("Big", "party_major_cmd", "party_major_pct"),
                                  ("Biggest", "party_greater_cmd", "party_greater_pct")),
                    ("party spell", "below HP %"))
    ttk.Label(fr, text="{name} = who · blank Minor = my heal spell + their name · blank Big / Biggest = not used",
              style="Muted.TLabel").grid(row=4, column=0, columnspan=4, sticky="w")
    return fr


def rest_info(app, parent):
    """How many casts the mana lines leave, the learned regen tick, and Auto-tune resting."""
    fr = ttk.Frame(parent)
    app._pct_labels = getattr(app, "_pct_labels", None) or []
    app._mana_casts = ttk.Label(fr, text="", style="Muted.TLabel", justify="left", wraplength=560)
    app._mana_casts.pack(anchor="w")
    app._regen_lbl = ttk.Label(fr, text="", style="Muted.TLabel")
    app._regen_lbl.pack(anchor="w", pady=(2, 0))
    bt = ttk.Frame(fr)
    bt.pack(anchor="w", pady=(4, 0))
    ttk.Button(bt, text="Auto-tune resting…", command=app.autotune_dialog).pack(side="left")
    ttk.Label(bt, text="  Stats → Rest log shows why each rest started and ended.", style="Muted.TLabel").pack(
        side="left")
    for k in ("rest_below_ma", "rest_until_ma", "spell_mana_reserve_pct", "spell_mana_reserve"):
        app._var(k).trace_add("write", lambda *a: app._pct_refresh())
    app._pct_refresh()
    return fr


def regen_button(app, parent):
    fr = ttk.Frame(parent)
    b = ttk.Button(fr, text="Keep mana regen up…", command=lambda: app.edit_buff(new=True, preset=app._regen_preset()))
    b.pack(side="left")
    ttk.Label(fr, text="  flux / ntap / nity: recast whenever its regen rate drops below the minimum you set",
              style="Muted.TLabel").pack(side="left")
    return fr


# ============================================================================================ Blesses
def _bless_grid(app, parent, title, rows, prio, save):
    """The bless slots, like MegaMUD's Bless Spells box (10 slots; on Paradigm More adds 5 at a time)."""
    names = app._bless_choices()
    box = ttk.Frame(parent)
    hdr = (("Priority", 0), ("Bless spells", 2), ("Secs", 3), ("Min MA %", 5)) if prio else \
        (("Bless spells", 2), ("Secs", 3), ("Min MA %", 5))
    for t, c in hdr:
        ttk.Label(box, text=t, style="Muted.TLabel").grid(row=0, column=c, sticky="w", padx=(4, 0))
    out, mout, wout = [], [], []

    def add_row(d, traced):
        i = len(out)
        ws = []
        pv = tk.BooleanVar(value=bool(d.get("in_combat") or d.get("priority")))
        cv = tk.StringVar(value=d.get("cast", ""))
        sv = tk.StringVar(value=str(d.get("every", d.get("secs", 0)) or 0))
        if prio:
            ws.append(ttk.Checkbutton(box, variable=pv))
            ws[-1].grid(row=i + 1, column=0)
        ws.append(ttk.Label(box, text=f"{i + 1}"))
        ws[-1].grid(row=i + 1, column=1, padx=(2, 4))
        cb = ttk.Combobox(box, textvariable=cv, values=names, width=10)
        ws.append(cb)
        cb.grid(row=i + 1, column=2, pady=1)
        cb.bind("<FocusOut>", app._bless_flush, add="+")
        app.__dict__.setdefault("_bless_combos", {})[cb] = names
        ws.append(ttk.Entry(box, textvariable=sv, width=5))
        ws[-1].grid(row=i + 1, column=3, padx=(4, 0))
        if prio:
            ws.append(ttk.Button(box, text="⚙", width=2, command=lambda cv=cv: app._bless_more(cv.get())))
            ws[-1].grid(row=i + 1, column=4, padx=(4, 0))
        mp = d.get("min_mana_pct")
        mv = tk.StringVar(value="" if mp is None else str(mp))
        ws.append(ttk.Entry(box, textvariable=mv, width=4))
        ws[-1].grid(row=i + 1, column=5, padx=(4, 0))
        out.append((pv, cv, sv))
        mout.append(mv)
        wout.append(ws)
        if traced:
            for v in ((pv, cv, sv, mv) if prio else (cv, sv, mv)):
                v.trace_add("write", lambda *a: save())

    for d in list(rows) + [{}] * max(0, 10 - len(rows)):
        add_row(d, True)
    box._mvars = mout

    def more():
        for _ in range(5):
            add_row({}, True)
        app.s.log(f"You: More bless slots ({title}) → {len(out)}")

    def fewer():
        keep = [k for k in range(len(out)) if out[k][1].get().strip()]
        n = max(10, len(keep))
        if len(out) <= n:
            return
        vals = [(out[k][0].get(), out[k][1].get(), out[k][2].get(), mout[k].get()) for k in keep]
        vals += [(False, "", "0", "")] * (n - len(vals))
        while len(out) > n:
            for w_ in wout.pop():
                w_.destroy()
            out.pop()
            mout.pop()
        for (pv, cv, sv), mv, (p_, c_, s_, m_) in zip(out, mout, vals):
            pv.set(p_), cv.set(c_), sv.set(s_), mv.set(m_)
        save()
        app.s.log(f"You: Fewer bless slots ({title}) → {len(out)}")
    box._more, box._fewer = more, fewer
    return box, out


def my_blesses(app, parent):
    cfg = app.s.settings
    app._bless_combos = {}
    fr = ttk.Frame(parent)
    simple = [bf for bf in (cfg.buffs or []) if not app._buff_advanced(bf)]
    sbox, app.sb_vars = _bless_grid(app, fr, "Bless spells", simple, True, app._sb_save)
    app.sb_mvars = sbox._mvars
    sbox.pack(anchor="w")
    bb = ttk.Frame(fr)
    bb.pack(anchor="w", pady=(6, 0))
    ttk.Button(bb, text="Reset", command=lambda: [cv.set("") or sv.set("0") or pv.set(False) or mv.set("")
                                                  for (pv, cv, sv), mv in zip(app.sb_vars, app.sb_mvars)]
               ).pack(side="left")
    if getattr(app.s.world, "paradigm", False):
        ttk.Button(bb, text="More", command=sbox._more).pack(side="left", padx=(6, 0))
        ttk.Button(bb, text="Fewer", command=sbox._fewer).pack(side="left", padx=(4, 0))
        ttk.Label(bb, text="Paradigm: no 10-bless limit", style="Muted.TLabel").pack(side="left", padx=(6, 0))
    ttk.Label(fr, text="Priority = cast even with monsters around / in a fight. Secs 0 = recast when it wears off. "
                       "A slot's Min MA % wins over 'Don't bless below' (Timing & mana).", style="Muted.TLabel",
              wraplength=600, justify="left").pack(anchor="w", pady=(4, 0))
    app.sb_status = []
    app.bless_status_lbl = ttk.Label(fr, text="", style="Muted.TLabel", justify="left", wraplength=600)
    app.bless_status_lbl.pack(anchor="w", pady=(6, 0))
    bb2 = ttk.Frame(fr)
    bb2.pack(anchor="w", pady=(6, 0))
    ttk.Button(bb2, text="Ability-check rules…", command=app.open_bless_rules).pack(side="left")
    ttk.Button(bb2, text="Add a bless from one of my items…", command=app.add_item_bless).pack(side="left", padx=6)
    app.refresh_buffs()
    return fr


def party_blesses(app, parent):
    cfg = app.s.settings
    fr = ttk.Frame(parent)
    pbox, app.pb_vars = _bless_grid(app, fr, "Party bless spells (in a party)", list(cfg.party_blesses or []), False,
                                    app._pb_save)
    app.pb_mvars = pbox._mvars
    pbox.pack(anchor="w")
    pb2 = ttk.Frame(fr)
    pb2.pack(anchor="w", pady=(6, 0))
    if getattr(app.s.world, "paradigm", False):
        ttk.Button(pb2, text="More", command=pbox._more).pack(side="left")
        ttk.Button(pb2, text="Fewer", command=pbox._fewer).pack(side="left", padx=(4, 0))
    ttk.Label(fr, text="'gpro' casts once; 'prot {name}' blesses each member.", style="Muted.TLabel").pack(anchor="w")
    return fr


# ============================================================================================ Party
def tank_area(app, parent):
    fr = ttk.Frame(parent)
    app._tank_area_row(fr, 0)
    return fr


# ============================================================================================ Loot & money
def cash_table(app, parent):
    fr = ttk.Frame(parent)
    ttk.Label(fr, text="Pick up", style="Muted.TLabel").grid(row=0, column=0, sticky="w")
    ttk.Label(fr, text="…until level (0 = always)", style="Muted.TLabel").grid(row=0, column=1, sticky="w", padx=8)
    ttk.Label(fr, text="Stash", style="Muted.TLabel").grid(row=0, column=2, sticky="w")
    rules = app.s.settings.cash_rules
    app.cash_vars = {}
    for i, (k, lbl) in enumerate((("copper farthing", "Copper"), ("silver noble", "Silver"), ("gold crown", "Gold"),
                                  ("platinum piece", "Platinum"), ("runic coin", "Runic")), start=1):
        r = rules.get(k) or {"get": True, "skip_at": 0}
        gv, sv = tk.BooleanVar(value=r.get("get", True)), tk.StringVar(value=str(r.get("skip_at", 0)))
        stv = tk.BooleanVar(value=k in (app.s.settings.stash_coins or []))
        ttk.Checkbutton(fr, text=lbl, variable=gv).grid(row=i, column=0, sticky="w", pady=1)
        ttk.Spinbox(fr, from_=0, to=255, width=5, textvariable=sv).grid(row=i, column=1, sticky="w", padx=8)
        ttk.Checkbutton(fr, variable=stv).grid(row=i, column=2)
        for v in (gv, sv, stv):
            v.trace_add("write", lambda *a: app._cash_save())
        app.cash_vars[k] = (gv, sv, stv)
    ttk.Label(fr, text="Defaults: copper stops at level 5, silver at 10; gold, platinum and runic are always picked up "
                       "and stashed.", style="Muted.TLabel").grid(row=7, column=0, columnspan=4, sticky="w",
                                                                  pady=(4, 0))
    return fr


def item_rules(app, parent):
    fr = ttk.Frame(parent)
    ttk.Button(fr, text="Item rules…", command=app.item_rules_dialog).pack(side="left")
    ttk.Label(fr, text="per item: keep at most / keep / drop / never; checks weight first",
              style="Muted.TLabel").pack(side="left", padx=8)
    return fr


def junk_list(app):
    from . import junk
    messagebox.showinfo("The usual junk", "Never picked up, dropped if you have one (unless one of your Item rules "
                        "names it, e.g. 'diamond: get'):\n\n" + ", ".join(sorted(junk.DEFAULT_DROPS)),
                        parent=getattr(app, "settings_win", None) or app.root)


def dig_row(app, parent):
    fr = ttk.Frame(parent)
    ttk.Checkbutton(fr, text="Treasure digging, out of spades: open the chests, then start this loop",
                    variable=app._var("dig_open_chests")).pack(side="left")
    loops = [""] + sorted({p.title for p in app.s.paths if p.is_loop}, key=str.lower)
    app.dig_loop_box = ttk.Combobox(fr, textvariable=app._var("dig_then_loop"), values=loops, width=26)
    app.dig_loop_box.pack(side="left", padx=4)
    ttk.Label(fr, text="blank = stop there", style="Muted.TLabel").pack(side="left")
    return fr


def stash_room_row(app, parent):
    fr = ttk.Frame(parent)
    ttk.Label(fr, text="Stash room (for loops without their own)").pack(side="left")
    ttk.Entry(fr, textvariable=app._var("stash_room"), width=10).pack(side="left", padx=4)
    ttk.Button(fr, text="Use the room I'm in", command=app._stash_here).pack(side="left", padx=4)
    app.stash_name = ttk.Label(fr, text="", style="Muted.TLabel")
    app.stash_name.pack(side="left", padx=6)
    app._var("stash_room").trace_add("write", lambda *a: app._stash_label())
    app._stash_label()
    _Tip(fr, "Each loop can have its own stash: Paths tab → More → Stash room for this loop.")
    return fr


def cleanup_here(app):
    r = app.s.state.room
    if r:
        app._var("cleanup_stash_room").set(f"{r[0]}/{r[1]}")


def w_bank_dropdown(app, parent):
    return app._bank_dropdown(parent)


def gear_modes(app, parent):
    from .gearmodes import MODES, LABEL
    fr = ttk.Frame(parent)
    app._gm_labels = {}
    for i, mode in enumerate(MODES):
        ttk.Label(fr, text=LABEL[mode], width=16).grid(row=i, column=0, sticky="w")
        lab = ttk.Label(fr, text="", style="Muted.TLabel", wraplength=420, justify="left")
        lab.grid(row=i, column=1, sticky="w", padx=6)
        app._gm_labels[mode] = lab
        ttk.Button(fr, text="Capture what I'm wearing", command=lambda m=mode: app._gm_capture(m)).grid(
            row=i, column=2, padx=2, pady=1)
        ttk.Button(fr, text="Clear", command=lambda m=mode: app._gm_clear(m)).grid(row=i, column=3, padx=2)
    ttk.Label(fr, text="Put the gear on in the game (and type i), then Capture. Slots a mode doesn't list keep their "
                       "Base item. Combat gear goes on as a fight starts (it costs a round).",
              style="Muted.TLabel", wraplength=600, justify="left").grid(row=len(MODES), column=0, columnspan=4,
                                                                        sticky="w", pady=(4, 0))
    app._gm_show()
    return fr


# ============================================================================================ Moving & routes
def roam_box(app, parent):
    return app._roam_box(parent)


# ============================================================================================ Safety & PvP
def last_hangup(app, parent):
    app._pvp_last = ttk.Label(parent, text="Last hang-up: none yet", style="Muted.TLabel")
    return app._pvp_last


def pvp_spells(app, parent):
    fr = ttk.Frame(parent)
    ttk.Label(fr, text="PvP curses, ranked (at the player you're fighting — one a round)").grid(
        row=0, column=0, columnspan=4, sticky="w")
    ttk.Label(fr, text="spell", style="Muted.TLabel").grid(row=1, column=1, sticky="w")
    ttk.Label(fr, text="tries", style="Muted.TLabel").grid(row=1, column=2, sticky="w")
    ttk.Label(fr, text="recast after N rounds (blank = when it wears off)", style="Muted.TLabel").grid(
        row=1, column=3, sticky="w")
    app.pvp_vars = []
    cur = list(app.s.settings.pvp_spells or [])
    for i in range(5):
        d = cur[i] if i < len(cur) else {}
        cv = tk.StringVar(value=d.get("cast", ""))
        tv = tk.StringVar(value=str(d.get("tries", "") or ""))
        rv = tk.StringVar(value=str(d.get("rounds", "") or ""))
        ttk.Label(fr, text=f"{i + 1}.").grid(row=i + 2, column=0, sticky="w")
        ttk.Entry(fr, textvariable=cv, width=12).grid(row=i + 2, column=1, sticky="w", padx=4, pady=1)
        ttk.Entry(fr, textvariable=tv, width=5).grid(row=i + 2, column=2, sticky="w", padx=(0, 6))
        ttk.Entry(fr, textvariable=rv, width=6).grid(row=i + 2, column=3, sticky="w")
        for v in (cv, tv, rv):
            v.trace_add("write", lambda *a: app._pvp_save())
        app.pvp_vars.append((cv, tv, rv))
    _Tip(fr, "#1 goes out until it lands (a fizzle or a resist = again next round, up to 'tries', 3 if blank), then "
             "#2, and so on; each is cast again when it wears off. Then the attack spells, else melee. Cast as "
             "'{cast} {name}'. With PvP on (⚔ PvP on the toolbar) these and every other setting are the PvP ones.")
    fp2 = ttk.Frame(fr)
    fp2.grid(row=8, column=0, columnspan=4, sticky="w", pady=(6, 0))
    ttk.Label(fp2, text="Fight player").pack(side="left")
    app.pvp_name = tk.StringVar()
    ttk.Entry(fp2, textvariable=app.pvp_name, width=14).pack(side="left", padx=4)
    ttk.Button(fp2, text="Start", style="Accent.TButton",
               command=lambda: app.pvp_name.get().strip() and app.s.bot.x.start_pvp(
                   app.pvp_name.get().strip().capitalize(), "you said so")).pack(side="left")
    ttk.Button(fp2, text="Stop", command=app.s.bot.x.stop_pvp).pack(side="left", padx=4)
    return fr


# ============================================================================================ Talk & remote
def remote_table(app, parent):
    from .remote import CATEGORIES
    f = ttk.Frame(parent)
    ch = ttk.Frame(f)
    ch.pack(fill="x", pady=(0, 4))
    ttk.Label(ch, text="Listen on:").pack(side="left")
    app.rc_vars = {}
    for c in ("telepath", "say", "gangpath", "broadcast"):
        v = tk.BooleanVar(value=app.s.settings.remote_channels.get(c, False))
        v.trace_add("write", lambda *a, c=c, v=v: app._rc_set(c, v))
        app.rc_vars[c] = v
        ttk.Checkbutton(ch, text=c.title(), variable=v).pack(side="left", padx=4)
    ttk.Label(f, text="Nobody can control you unless they're listed here. Party members can always use "
                      "@wait / @ok / @comeback. Commands containing 'suicide' or 'reroll' are always ignored.",
              style="Muted.TLabel", wraplength=600, justify="left").pack(anchor="w", pady=(2, 6))
    cols = tuple(CATEGORIES)
    app.rp_tree = ttk.Treeview(f, columns=cols, show="tree headings", height=7)
    app.rp_tree.heading("#0", text="Player")
    app.rp_tree.column("#0", width=110)
    short = {"query": "Status", "location": "Where", "inventory": "Inv", "invite": "Invite", "move": "Move",
             "execute": "@do", "settings": "Settings", "hangup": "Hangup", "divert": "Divert", "update": "Update"}
    for c in cols:
        app.rp_tree.heading(c, text=short.get(c, c))
        app.rp_tree.column(c, width=52, anchor="center")
    app.rp_tree.pack(fill="x")
    app.rp_tree.bind("<ButtonRelease-1>", app._rp_click)
    ttk.Label(f, text="Click a cell to allow/deny.", style="Muted.TLabel").pack(anchor="w")
    a = ttk.Frame(f)
    a.pack(fill="x", pady=6)
    app.rp_name = tk.StringVar()
    ttk.Entry(a, textvariable=app.rp_name, width=16).pack(side="left")
    ttk.Button(a, text="Add player", command=lambda: app._rp_add("query")).pack(side="left", padx=4)
    ttk.Button(a, text="Add as trusted (all)", command=lambda: app._rp_add("all")).pack(side="left")
    ttk.Button(a, text="Remove", command=app._rp_remove).pack(side="left", padx=(12, 0))
    a2 = ttk.Frame(f)
    a2.pack(fill="x")
    app.rp_this_only = tk.BooleanVar(value=False)
    ttk.Checkbutton(a2, text="Just this character (else: all my characters on this BBS)",
                    variable=app.rp_this_only).pack(side="left")
    app._rp_share_btn = ttk.Button(a2, text="Share this character's list with all my characters", command=app._rp_share)
    app._rp_share_btn.pack(side="left", padx=(12, 0))
    app._row_divert = ttk.Label(f, text="", style="Muted.TLabel")
    app._row_divert.pack(anchor="w")
    app.refresh_remote()
    return f


def responses_table(app, parent):
    f = ttk.Frame(parent)
    ttk.Label(f, text="When a message matches, MudPilot sends the response. * (or {1}) matches a word: the 1st is {1} "
                      "in the response, the 2nd {2}…; a * at the end takes a monster name with spaces. Leave out "
                      "br/bg/tele ('kill *' answers 'br kill orc'). Specials: #nuke (strongest area spell), "
                      "#attack {1}, #hold (stay put until @ok), #hangup. From: team = your party, Friends and the players "
                      "listed under Remote control.", style="Muted.TLabel", wraplength=640, justify="left").pack(anchor="w", pady=(0, 4))
    cols = ("on", "match", "channels", "from", "do")
    app.rs_tree = ttk.Treeview(f, columns=cols, show="headings", height=7)
    for c, t, w in (("on", "On", 40), ("match", "Message", 150), ("channels", "Heard on", 200),
                    ("from", "From", 90), ("do", "Response", 260)):
        app.rs_tree.heading(c, text=t)
        app.rs_tree.column(c, width=w, anchor="w")
    app.rs_tree.pack(fill="x")
    app.rs_tree.bind("<Double-1>", lambda e: app._rs_edit())
    b = ttk.Frame(f)
    b.pack(fill="x", pady=6)
    ttk.Button(b, text="Add…", style="Accent.TButton", command=lambda: app._rs_edit(new=True)).pack(side="left")
    ttk.Button(b, text="Edit…", command=app._rs_edit).pack(side="left", padx=4)
    ttk.Button(b, text="On/Off", command=app._rs_toggle).pack(side="left")
    ttk.Button(b, text="Remove", command=app._rs_remove).pack(side="left", padx=4)
    ttk.Button(b, text="Add the starter set", command=app._rs_starters).pack(side="left")
    app._rs_fill()
    return f


# ============================================================================================ Alerts & events
def ntfy_box(app, parent):
    return app._ntfy_box(parent)


def phone_control(app, parent):
    fr = ttk.Frame(parent)
    r0 = ttk.Frame(fr)
    r0.pack(anchor="w")
    ttk.Checkbutton(r0, text="Let me send status / stop / hang up from the phone",
                    variable=app._var("ntfy_control")).pack(side="left")
    pst = ttk.Label(r0, text="", style="Muted.TLabel")
    pst.pack(side="left", padx=10)

    def pc_state():
        try:
            pst.configure(text=f"({app.s.phone.state})")
            pst.after(3000, pc_state)
        except (tk.TclError, AttributeError):
            pass
    pc_state()
    _Tip(r0, "Type one of those words as a message on your topic in the ntfy app; MudPilot answers there. Nothing "
             "else works from the phone. Anyone who knows your topic could send these, so keep it secret.")
    return fr


def web_box(app, parent):
    return app._web_box(parent)


def summary_preview(app):
    messagebox.showinfo("Morning summary", app.s.watchdog.summary_text(),
                        parent=getattr(app, "settings_win", None) or app.root)


def sounds(app, parent):
    from .extrafeatures import SOUND_EVENTS
    fr = ttk.Frame(parent)
    ttk.Checkbutton(fr, text="Play a sound for:", variable=app._var("sounds_on")).grid(row=0, column=0, columnspan=6,
                                                                                         sticky="w")
    app._snd_vars = {}
    for i, (ev, label) in enumerate(SOUND_EVENTS.items()):
        on = tk.BooleanVar(value=ev in (app.s.settings.sound_events or {}))
        path = tk.StringVar(value=(app.s.settings.sound_events or {}).get(ev, ""))
        app._snd_vars[ev] = (on, path)
        row, col = 1 + i // 2, (i % 2) * 3
        ttk.Checkbutton(fr, text=label, variable=on, command=app._snd_save).grid(row=row, column=col, sticky="w")
        ttk.Entry(fr, textvariable=path, width=22).grid(row=row, column=col + 1, sticky="w", padx=4)
        path.trace_add("write", lambda *a: app._snd_save())
        ttk.Button(fr, text="…", width=3, command=lambda p=path: app._snd_pick(p)).grid(row=row, column=col + 2,
                                                                                        padx=(0, 12))
    ttk.Label(fr, text="Blank = the Windows ding; or pick a .wav file.", style="Muted.TLabel").grid(
        row=20, column=0, columnspan=6, sticky="w")
    return fr


def events_list(app, parent):
    return app._events_tab(parent)


# ============================================================================================ Connection & login
def bbs_pick(app, parent):
    """The saved BBS list, shared by every character on this PC (bbslist.py); following one = one copy of its
    address, port and menus for every character on it."""
    from . import bbslist
    fr = ttk.Frame(parent)
    r0 = ttk.Frame(fr)
    r0.pack(anchor="w")
    ttk.Label(r0, text="BBS").pack(side="left", padx=(0, 8))
    app.bbs_pick = tk.StringVar(value=getattr(app.s.settings, "bbs_name", "") or
                                bbslist.name_for_host(app.s.settings.host))
    app.bbs_combo = ttk.Combobox(r0, textvariable=app.bbs_pick, width=18, state="readonly",
                                 values=[e["name"] for e in bbslist.load()],
                                 postcommand=lambda: app.bbs_combo.configure(values=[e["name"] for e in bbslist.load()]))
    app.bbs_combo.pack(side="left")
    ttk.Button(r0, text="Use this BBS", command=app._bbs_use).pack(side="left", padx=6)
    ttk.Button(r0, text="Save this one to the list…", command=app._bbs_save).pack(side="left")
    _Tip(app.bbs_combo, "Every MudPilot on this PC shares this list. Picking one fills in the address, port, that "
                        "board's menu answers and its map / Game Data; your user-ID and password stay this "
                        "character's own.")
    app.bbs_follow = tk.BooleanVar(value=bool(getattr(app.s.settings, "bbs_name", "")))
    ttk.Checkbutton(fr, text="Use the saved BBS — one copy for all my characters on it (realm / character picks stay "
                             "this character's)", variable=app.bbs_follow,
                    command=app._bbs_follow_toggle).pack(anchor="w", pady=(2, 0))
    return fr


def password(app, parent):
    st = app.s.settings
    fr = ttk.Frame(parent)
    ttk.Label(fr, text="Password").pack(side="left", padx=(0, 8))
    app.bbs_pw = tk.StringVar(value=config.get_password(st.username, st.host) or "")
    app.bbs_pw_entry = ttk.Entry(fr, textvariable=app.bbs_pw, width=24, show="•" if st.hide_password else "")
    app.bbs_pw_entry.pack(side="left")
    app.bbs_lock = ttk.Button(fr, width=8, command=app._toggle_pw_lock)
    app.bbs_lock.pack(side="left", padx=6)
    app.bbs_pw_note = ttk.Label(fr, text="", style="Muted.TLabel")
    app.bbs_pw_note.pack(side="left")
    app._pw_after = None
    app.bbs_pw.trace_add("write", lambda *a: app._pw_changed())
    for k in ("username", "host"):
        app._var(k).trace_add("write", lambda *a: app.root.after(700, app._pw_reload))
    app._toggle_pw_lock(init=True)
    _Tip(fr, "Typed into the login prompt for you. Stored in Windows Credential Manager (encrypted), not in "
             "MudPilot's files. The lock just hides it on screen.")
    return fr


def logon_steps(app, parent):
    lg = ttk.Frame(parent)
    ttk.Label(lg, text="Logon steps — when this text appears, type that (Enter is added for you)").grid(
        row=0, column=0, columnspan=3, sticky="w")
    ttk.Label(lg, text="When you see", style="Muted.TLabel").grid(row=1, column=0, sticky="w")
    ttk.Label(lg, text="Type", style="Muted.TLabel").grid(row=1, column=1, sticky="w")
    ttk.Label(lg, text="Every time", style="Muted.TLabel").grid(row=1, column=2, sticky="w")
    app.logon_vars = []
    cur = list(app.s.settings.logon_steps or [])
    app._logon_extra = [dict(x) for x in cur[6:]]
    for i in range(6):
        d = cur[i] if i < len(cur) else {}
        mv, sv, ev = tk.StringVar(value=d.get("match", "")), tk.StringVar(value=d.get("send", "")), \
            tk.BooleanVar(value=bool(d.get("every")))
        ttk.Entry(lg, textvariable=mv, width=42).grid(row=i + 2, column=0, sticky="w", pady=1)
        ttk.Entry(lg, textvariable=sv, width=16).grid(row=i + 2, column=1, sticky="w", padx=6)
        ttk.Checkbutton(lg, variable=ev).grid(row=i + 2, column=2)
        for v in (mv, sv, ev):
            v.trace_add("write", lambda *a: app._logon_save())
        app.logon_vars.append((mv, sv, ev))
    app.logon_more = ttk.Label(lg, text="", style="Muted.TLabel")
    app.logon_more.grid(row=8, column=0, columnspan=3, sticky="w")
    app._logon_more_note()
    lb = ttk.Frame(lg)
    lb.grid(row=9, column=0, columnspan=3, sticky="w", pady=(6, 0))
    ttk.Button(lb, text="Paradigm: pick P at the menu", command=app._logon_paradigm).pack(side="left")
    ttk.Label(lb, text="  e.g. Please enter your selection:  →  P   ·   ^M between commands sends several lines",
              style="Muted.TLabel").pack(side="left")
    return lg


def default_task(app, parent):
    st = app.s.settings
    fr = ttk.Frame(parent)
    ttk.Label(fr, text="When MudPilot opens:").pack(side="left", padx=(0, 8))
    app.task_var = tk.StringVar(value=st.default_task)
    ttk.Radiobutton(fr, text="do nothing", variable=app.task_var, value="nothing",
                    command=app._set_task).pack(side="left")
    ttk.Radiobutton(fr, text="start the loop", variable=app.task_var, value="loop",
                    command=app._set_task).pack(side="left", padx=(8, 0))
    app.task_loop = ttk.Combobox(fr, textvariable=app._var("default_loop"), width=26,
                                 values=sorted(p.title for p in app.s.paths if p.is_loop))
    app.task_loop.pack(side="left", padx=4)
    ttk.Radiobutton(fr, text="auto-roam", variable=app.task_var, value="roam",
                    command=app._set_task).pack(side="left", padx=(8, 0))
    return fr


# ============================================================================================ App & screen
def window_colour(app, parent):
    from .app import WINDOW_COLOURS
    fr = ttk.Frame(parent)
    ttk.Label(fr, text="Window colour").pack(side="left")
    cb = ttk.Combobox(fr, textvariable=app._var("window_colour"), width=12, state="readonly",
                      values=["auto"] + [n for n, _c in WINDOW_COLOURS])
    cb.pack(side="left", padx=6)
    cb.bind("<<ComboboxSelected>>", lambda e: app.root.after(50, app._window_colour))
    ttk.Label(fr, text="a dull colour per MudPilot window, to tell them apart (auto = by data folder)",
              style="Muted.TLabel").pack(side="left")
    return fr


def sync_box(app, parent):
    sy = ttk.Frame(parent)
    r0 = ttk.Frame(sy)
    r0.pack(fill="x", pady=(0, 6))
    ttk.Label(r0, text="This PC keeps its characters in").pack(side="left")
    ttk.Label(r0, text=config.DATA_ROOT, style="Muted.TLabel").pack(side="left", padx=4)
    ttk.Button(r0, text="Change…", command=app.data_location).pack(side="left", padx=4)
    r1 = ttk.Frame(sy)
    r1.pack(fill="x")
    ttk.Label(r1, text="Sync between PCs: shared folder").pack(side="left")
    fv = tk.StringVar(value=app.s.sync.folder)
    ent = ttk.Entry(r1, textvariable=fv, width=44)
    ent.pack(side="left", padx=4)
    res = ttk.Label(sy, text=app.s.sync.last or ("off — pick a folder both PCs can see (OneDrive, Dropbox, a network "
                                                 "share)" if not app.s.sync.folder else ""), style="Muted.TLabel")

    def setf(*a):
        app.s.sync.set_folder(fv.get())
        res.configure(text="saved — this PC syncs through that folder" if fv.get().strip() else "sync off")
    ent.bind("<FocusOut>", setf)
    ent.bind("<Return>", setf)

    def browse():
        from tkinter import filedialog
        p = filedialog.askdirectory(parent=sy, title="Folder both PCs can see")
        if p:
            fv.set(p)
            setf()

    def now():
        setf()
        res.configure(text=app.s.sync.sync_now())
    ttk.Button(r1, text="Browse…", command=browse).pack(side="left")
    ttk.Button(r1, text="Sync now", style="Accent.TButton", command=now).pack(side="left", padx=6)
    res.pack(anchor="w", pady=(4, 0))
    _Tip(r1, "Characters, settings, macros, paths, players, and what it's learned (lair times, loop stats, bosses, "
             "history) — learned data is merged so neither PC loses anything. Passwords stay in each PC's Credential "
             "Manager. Syncs at start, every 30 min and on close. Set the same folder on each PC.")
    return sy


def tick_cmds(app, parent):
    cfg = app.s.settings
    box = ttk.Frame(parent)
    ttk.Label(box, text="Commands timed to the tick — one per line: seconds-after-tick  mode  command  (modes: any, "
                        "combat, resting, idle, pvp — e.g.  0.3 resting look)", style="Muted.TLabel", wraplength=640,
              justify="left").pack(anchor="w", pady=(0, 2))
    tx = tk.Text(box, height=3, width=60, background="#0f1318", foreground=TEXT, insertbackground=TEXT,
                 borderwidth=0, font=("Consolas", 10))
    tx.insert("1.0", "\n".join(cfg.tick_cmds or []))
    tx.pack(anchor="w", fill="x")
    note = ttk.Label(box, text="", style="Muted.TLabel")
    note.pack(anchor="w")

    def save_tick(_e=None):
        from .tick import parse_cmds
        lines = [ln.strip() for ln in tx.get("1.0", "end").splitlines() if ln.strip()]
        bad = [ln for ln in lines if not parse_cmds([ln])]
        app._ui_pending("tick_cmds")
        cfg.tick_cmds = [ln for ln in lines if parse_cmds([ln])]
        app._save_and_log()
        note.configure(text=("Can't read: " + "; ".join(bad[:3])) if bad else f"{len(cfg.tick_cmds)} timed command(s)")
    tx.bind("<FocusOut>", save_tick)
    return box


def info_cmds(app, parent):
    """Info commands the bot sends by itself (pMUD's Gather settings) — a held one waits until it's allowed."""
    cfg = app.s.settings
    box = ttk.Frame(parent)
    ttk.Label(box, text="Info commands the bot sends by itself — a held one waits and goes out when it's allowed:",
              style="Muted.TLabel").grid(row=0, column=0, columnspan=5, sticky="w", pady=(0, 2))
    for j, h in enumerate(("Command", "At most every (s)", "Not in combat", "Not while walking", "Sent / held")):
        ttk.Label(box, text=h, style="Muted.TLabel").grid(row=1, column=j, sticky="w", padx=4)
    app._info_labels = {}
    for i, c in enumerate(("par", "i", "stat", "exp", "abil"), start=2):
        rule = dict((cfg.info_cmd_rules or {}).get(c) or {})
        gv = tk.StringVar(value=str(rule.get("gap") or 0))
        cv = tk.BooleanVar(value=bool(rule.get("no_combat")))
        wv = tk.BooleanVar(value=bool(rule.get("no_walking")))

        def put(*_a, c=c, gv=gv, cv=cv, wv=wv):
            try:
                gap = max(0.0, float(gv.get() or 0))
            except ValueError:
                return
            rules = dict(cfg.info_cmd_rules or {})
            r = {"gap": gap, "no_combat": cv.get(), "no_walking": wv.get()}
            if gap or r["no_combat"] or r["no_walking"]:
                rules[c] = r
            else:
                rules.pop(c, None)
            cfg.info_cmd_rules = rules
            cfg.save()
        for v_ in (gv, cv, wv):
            v_.trace_add("write", put)
        ttk.Label(box, text=c).grid(row=i, column=0, sticky="w", padx=4)
        ttk.Spinbox(box, from_=0, to=600, width=6, textvariable=gv).grid(row=i, column=1, sticky="w", padx=4)
        ttk.Checkbutton(box, variable=cv).grid(row=i, column=2, sticky="w", padx=4)
        ttk.Checkbutton(box, variable=wv).grid(row=i, column=3, sticky="w", padx=4)
        lb = ttk.Label(box, text="", style="Muted.TLabel")
        lb.grid(row=i, column=4, sticky="w", padx=4)
        app._info_labels[c] = lb

    def counts():
        try:
            if not box.winfo_exists():
                return
        except tk.TclError:
            return
        stats = getattr(app.s.bot, "info_stats", {}) or {}
        for c, lb in app._info_labels.items():
            r = stats.get(c) or {}
            lb.configure(text=f"{r.get('sent', 0)} / {r.get('deferred', 0)}")
        box.after(3000, counts)
    counts()
    return box


# ============================================================================================ side effects
def wire(app):
    """Things the old tabs hooked up as they were built (the window works the same without opening a tab)."""
    if not getattr(app, "_settings_wired", False):
        app._settings_wired = True
        app._var("cp437_terminal").trace_add("write", lambda *a: app.root.after(0, app.apply_fonts))
