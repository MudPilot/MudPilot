"""Settings → Basic page and the Settings search box (bug_hunt/SETTINGS_BASIC_PLAN.md steps 1-3, Dan 2026-12-06).

Players said Settings (15 tabs, ~489 settings) is tricky. The Basic page holds the everyday controls, MegaMUD style,
bound to the SAME settings keys (and the same Tk variables, via App._var) as the Advanced tabs, so a change in
either place shows in both. No settings are added, renamed or migrated. Each section has a "more…" link to its
Advanced tab, at the matching spot. The search box finds rows by their label or tooltip on every tab and jumps there.
"""
import tkinter as tk
from tkinter import ttk

BASIC = "Basic"
LINK = "#6fb3ff"
FLASH_BG = "#7a6a2a"
MELEE_CMDS = ("a {target}", "bash {target}", "smash {target}", "jumpkick {target}", "kick {target}", "punch {target}")

# Each section: (title, Advanced tab, the setting the "more…" link jumps to, rows). Rows:
#   ("check", key, label) · ("spin", key, label, from, to, hint) · ("entry", key, label, width, hint)
#   ("combo", key, label, values, hint) · ("pair", label, cmd_key, pct_key, unit) · ("radio", key, label, choices)
#   ("casts", label, spells_key, casts_key, mana_pct_key)
#   ("combat_mode",) · ("bless_list",) · ("profile",) · ("button", label, App method name) · ("note", text)
SECTIONS = (
    ("Character", "BBS", "host", (
        ("profile",),
        ("entry", "host", "BBS host", 24, "name or IP"),
        ("spin", "port", "Port", 1, 65535, "usually 23"),
        ("entry", "username", "User-ID", 16, ""),
        ("note", "Your password is kept in Windows Credential Manager (asked for when you connect)."),
        ("spin", "char_level", "Character level", 0, 255, "0 = spell cap"),
        ("button", "Import from MegaMUD .ini…", "import_megamud_char"),
    )),
    ("Combat", "Combat", "attack_cmd", (
        ("combat_mode",),
        ("combo", "attack_cmd", "Melee attack command", MELEE_CMDS, "{target} = monster"),
        ("check", "bs_attacks", "Open each fight with a backstab, then melee"),
        ("entry", "backstab_weapon", "Backstab weapon", 14, "blank = keep what I have"),
        ("check", "auto_spells", "Choose attack spells automatically from the spells I know"),
        ("casts", "Attack spell(s)", "attack_spells", "max_off_casts", "spell_mana_reserve_pct"),
        ("entry", "multi_spell", "Area spell", 10, "blank = best I know"),
        ("check", "auto_nuke", "Use area spells (the Nuke button)"),
        ("spin", "multi_min_mobs", "…at this many monsters", 2, 20, "or more"),
        ("entry", "pre_attack_spell", "Pre-attack spell", 10, "cast once as a fight starts"),
        ("entry", "danger_opener_spell", "Dangerous fight: curse first", 10, "blank = off"),
    )),
    ("Heal", "Heal & rest", "heal_cmd", (
        ("check", "auto_heal", "Heal (the Heal button)"),
        ("pair", "Heal spell", "heal_cmd", "heal_pct", "below HP %"),
        ("pair", "Big heal", "major_heal_cmd", "major_heal_pct", "below HP %"),
        ("entry", "cure_poison_cmd", "Cure poison", 10, "blank = off"),
        ("entry", "cure_disease_cmd", "Cure disease", 10, "blank = off"),
        ("entry", "cure_blind_cmd", "Cure blindness", 10, "blank = off"),
        ("check", "party_heal", "Heal party members"),
        ("spin", "party_heal_pct", "…when they're below HP %", 1, 100, ""),
    )),
    ("Bless", "Bless", "auto_bless", (
        ("check", "auto_bless", "Keep blesses up (the Bless button)"),
        ("spin", "bless_margin_secs", "Recast this many seconds early", 0, 300, "before they wear off"),
        ("check", "bless_while_resting", "Also while resting / meditating"),
        ("bless_list",),
    )),
    ("Rest", "Heal & rest", "rest_below_hp", (
        ("check", "auto_rest", "Rest (the Rest button)"),
        ("spin", "rest_below_hp", "Rest below HP %", 0, 100, ""),
        ("spin", "rest_until_hp", "Rest until HP %", 0, 100, ""),
        ("spin", "rest_below_ma", "Rest below mana %", 0, 100, "0 = not for mana"),
        ("spin", "rest_until_ma", "Rest until mana %", 0, 100, ""),
        ("check", "use_meditate", "Meditate when only mana is low"),
        ("spin", "run_pct", "Run below HP %", 0, 100, "0 = never run"),
    )),
    ("Party", "Party", "party_leader", (
        ("entry", "party_leader", "Leader", 16, "blank = first in 'par'"),
        ("radio", "party_rank", "Rank", (("", "Leave it"), ("front", "Front"), ("mid", "Mid"), ("back", "Back"))),
        ("spin", "party_wait_pct", "Wait for members below HP %", 0, 100, "when leading"),
        ("check", "party_sync", "Party sync with other MudPilots (rest together)"),
        ("check", "reinvite_after_reconnect", "Back in after a drop: invite whoever was in my party"),
    )),
    ("Loot", "Loot", "loot_items", (
        ("check", "loot_cash", "Pick up cash"),
        ("check", "auto_loot", "Pick up items (the Get button)"),
        ("entry", "loot_items", "Items to grab", 26, "comma list"),
        ("check", "drop_default_junk", "Drop the usual junk (stones, crimson scales…)"),
    )),
    ("Safety", "PvP", "hangup_on_pvp", (
        ("check", "hangup_on_pvp", "Hang up when a player attacks me or my party"),
        ("check", "hangup_on_player", "Hang up when any player shows up"),
        ("check", "hangup_low_hp", "Hang up when HP is low"),
        ("spin", "hangup_hp_pct", "…below HP %", 1, 99, ""),
        ("check", "hands_off", "Hands off (nothing automatic; hang-ups still work)"),
        ("check", "no_wait", "NoWait (ignore @wait — timed lairs only)"),
    )),
    # (Dan, 2026-12-09: "add it to basic … I think everybody should generally have it ticked", still off by default)
    ("Updates", "General", "auto_update", (
        ("check", "auto_update", "Update by itself (every hour, at a safe moment)"),
        ("check", "update_check", "Tell me when a new MudPilot is out"),
        ("check", "update_others", "When one of my MudPilots updates, update this one too"),
    )),
)
LEFT = ("Character", "Combat", "Heal", "Bless")


def _style():
    st = ttk.Style()
    st.configure("Link.TLabel", foreground=LINK)
    for cls in ("TLabel", "TCheckbutton", "TRadiobutton"):
        st.configure(f"Flash.{cls}", background=FLASH_BG, foreground="#ffffff")
    for cls in ("TEntry", "TSpinbox", "TCombobox"):
        st.configure(f"Flash.{cls}", fieldbackground=FLASH_BG, foreground="#ffffff")


def build(app, parent):
    """The Basic page. Records every control in app._basic_controls as ((setting keys…), widget)."""
    _style()
    f = ttk.Frame(parent, padding=10)
    app._basic_controls = []
    app._basic_refresh = []
    ttk.Label(f, text="The everyday settings. Everything else has a standard default and lives on the Advanced tabs "
                      "(\"more…\" in each box, or search above).", style="Muted.TLabel").grid(
        row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
    cols = [ttk.Frame(f), ttk.Frame(f)]
    for i, c in enumerate(cols):
        c.grid(row=1, column=i, sticky="nsew", padx=(0, 10) if i == 0 else 0)
        f.columnconfigure(i, weight=1)
    for title, tab, anchor, rows in SECTIONS:
        box = ttk.LabelFrame(cols[0 if title in LEFT else 1], text=title, padding=8)
        box.pack(fill="x", pady=(0, 8))
        box.columnconfigure(1, weight=1)
        r = 0
        for row in rows:
            r = _add_row(app, box, r, row)
        more = ttk.Label(box, text=f"more… ({tab} tab)", style="Link.TLabel", cursor="hand2")
        more.grid(row=r, column=0, columnspan=3, sticky="e", pady=(4, 0))
        more.bind("<Button-1>", lambda e, t=tab, k=anchor: jump_to_key(app, t, k))
        more._mp_more = (tab, anchor)
    return f


def _add_row(app, box, r, row):
    kind = row[0]
    reg = app._basic_controls.append
    if kind == "check":
        _, key, label = row
        w = app._check(box, key, label)
        w.grid(row=r, column=0, columnspan=3, sticky="w", pady=1)
        reg(((key,), w))
    elif kind == "spin":
        _, key, label, lo, hi, hint = row
        reg(((key,), app._row(box, r, label, key, kind="spin", frm=lo, to=hi, width=7, hint=hint)))
    elif kind == "entry":
        _, key, label, width, hint = row
        reg(((key,), app._row(box, r, label, key, kind="entry", width=width, hint=hint)))
    elif kind == "combo":
        _, key, label, values, hint = row
        ttk.Label(box, text=label).grid(row=r, column=0, sticky="w", pady=3, padx=(0, 8))
        w = ttk.Combobox(box, textvariable=app._var(key), values=values, width=18)
        w.grid(row=r, column=1, sticky="we", pady=3)
        if hint:
            from .app import HINT_SHOWN_MAX, Tip
            long_ = len(hint) > HINT_SHOWN_MAX
            hl = ttk.Label(box, text="ⓘ" if long_ else hint, style="Muted.TLabel")
            hl.grid(row=r, column=2, sticky="w", padx=8)
            if long_:
                for x in (hl, w):
                    Tip(x, hint)
        reg(((key,), w))
    elif kind == "pair":
        _, label, ck, pk, unit = row
        ttk.Label(box, text=label).grid(row=r, column=0, sticky="w", pady=3, padx=(0, 8))
        fr = ttk.Frame(box)
        fr.grid(row=r, column=1, columnspan=2, sticky="w")
        e = ttk.Entry(fr, textvariable=app._var(ck), width=10)
        e.pack(side="left")
        ttk.Label(fr, text=unit, style="Muted.TLabel").pack(side="left", padx=6)
        s = ttk.Spinbox(fr, from_=0, to=100, width=5, textvariable=app._var(pk))
        s.pack(side="left")
        reg(((ck,), e))
        reg(((pk,), s))
    elif kind == "casts":
        # (Dan, 12-10: casts a fight and the mana floor sit right next to the attack spell)
        _, label, ck, nk, pk = row
        ttk.Label(box, text=label).grid(row=r, column=0, sticky="w", pady=3, padx=(0, 8))
        fr = ttk.Frame(box)
        fr.grid(row=r, column=1, columnspan=2, sticky="w")
        e = ttk.Entry(fr, textvariable=app._var(ck), width=12)
        e.pack(side="left")
        n = ttk.Spinbox(fr, from_=0, to=99, width=3, textvariable=app._var(nk))
        n.pack(side="left", padx=(6, 0))
        ttk.Label(fr, text="casts a fight (0 = no limit) · only above", style="Muted.TLabel").pack(side="left", padx=4)
        s = ttk.Spinbox(fr, from_=0, to=100, width=4, textvariable=app._var(pk))
        s.pack(side="left")
        ttk.Label(fr, text="% mana", style="Muted.TLabel").pack(side="left", padx=4)
        reg(((ck,), e))
        reg(((nk,), n))
        reg(((pk,), s))
    elif kind == "radio":
        _, key, label, choices = row
        ttk.Label(box, text=label).grid(row=r, column=0, sticky="w", pady=3, padx=(0, 8))
        fr = ttk.Frame(box)
        fr.grid(row=r, column=1, columnspan=2, sticky="w")
        for val, lbl in choices:
            w = ttk.Radiobutton(fr, text=lbl, variable=app._var(key), value=val)
            w.pack(side="left", padx=(0, 6))
            reg(((key,), w))
    elif kind == "combat_mode":
        # the toolbar's Combat button (Fight / Sneak by / Run): two settings, auto_combat + sneak_by
        ttk.Label(box, text="When monsters are about").grid(row=r, column=0, sticky="w", pady=3, padx=(0, 8))
        fr = ttk.Frame(box)
        fr.grid(row=r, column=1, columnspan=2, sticky="w")
        mv = tk.StringVar(value=_mode(app))
        app._basic_mode_var = mv
        for val, lbl in (("fight", "Fight"), ("sneak", "Sneak by"), ("run", "Run (combat off)")):
            w = ttk.Radiobutton(fr, text=lbl, variable=mv, value=val,
                                command=lambda: _set_mode(app, mv.get()))
            w.pack(side="left", padx=(0, 6))
            reg((("auto_combat", "sneak_by"), w))
        for k in ("auto_combat", "sneak_by"):
            app._var(k).trace_add("write", lambda *a: mv.set(_mode(app)))
    elif kind == "bless_list":
        lab = ttk.Label(box, text="", style="Muted.TLabel", justify="left")
        lab.grid(row=r, column=0, columnspan=3, sticky="w", pady=(4, 0))

        def refresh():
            cfg = app.s.settings
            mine = [str(b.get("cast", "")).strip() for b in (cfg.buffs or []) if isinstance(b, dict)]
            party = [str(b.get("cast", "")).strip() for b in (cfg.party_blesses or []) if isinstance(b, dict)]
            mine, party = [x for x in mine if x], [x for x in party if x]
            try:
                lab.configure(text="My blesses: " + (", ".join(mine) or "none") +
                              "\nParty blesses: " + (", ".join(party) or "none") +
                              "\n(add or change them on the Bless tab)")
            except tk.TclError:
                pass
        refresh()
        app._basic_refresh.append(refresh)
    elif kind == "profile":
        ttk.Label(box, text="Character").grid(row=r, column=0, sticky="w", pady=3, padx=(0, 8))
        ttk.Label(box, text=getattr(app.s.settings, "profile", "") or "(this character)").grid(
            row=r, column=1, columnspan=2, sticky="w")
    elif kind == "button":
        _, label, meth = row
        ttk.Button(box, text=label, command=lambda m=meth: getattr(app, m)()).grid(
            row=r, column=0, columnspan=3, sticky="w", pady=(4, 0))
    elif kind == "note":
        ttk.Label(box, text=row[1], style="Muted.TLabel").grid(row=r, column=0, columnspan=3, sticky="w")
    return r + 1


def _mode(app):
    cfg = app.s.settings
    return "run" if not cfg.auto_combat else "sneak" if cfg.sneak_by else "fight"


def _set_mode(app, mode):
    if hasattr(app, "set_combat_mode") and hasattr(app, "_paint_combat") and getattr(app, "quick", None):
        app.set_combat_mode(mode, why="Settings → Basic")
    else:
        app._var("auto_combat").set(mode != "run")
        app._var("sneak_by").set(mode == "sneak")


# ------------------------------------------------------------------ search / jump

def _walk(w):
    out, stack = [], [w]
    while stack:
        x = stack.pop()
        out.append(x)
        try:
            stack.extend(reversed(x.winfo_children()))
        except tk.TclError:
            pass
    return out


def _text(w):
    try:
        if w.winfo_class() in ("TLabel", "TCheckbutton", "TRadiobutton", "TLabelframe", "TButton", "Label"):
            return str(w.cget("text") or "").strip()
    except tk.TclError:
        pass
    return ""


def build_index(app):
    """[(tab, widget, label text, tooltip text)] for every labelled row on every Settings tab."""
    idx, seen = [], set()
    for tab, outer in app.settings_tabs.items():
        root = getattr(outer, "_inner", outer)
        for w in _walk(root):
            if getattr(w, "_mp_more", None) or getattr(w, "_mp_folded", False):
                continue
            t, tip = _text(w), str(getattr(w, "_mp_tip", "") or "")
            if (len(t) < 3 or t in ("more…",)) and not tip:
                continue
            k = (tab, t, tip)
            if k in seen:
                continue
            seen.add(k)
            idx.append((tab, w, t, tip))
    app._settings_index = idx
    return idx


def search(app, query, limit=60):
    """Rows whose label (first) or tooltip (after) holds every word typed."""
    words = [x for x in str(query or "").lower().split() if x]
    if not words:
        return []
    idx = getattr(app, "_settings_index", None)
    if not idx or any(not _alive(w) for _t, w, _x, _y in idx[:1] + idx[-1:]):
        idx = build_index(app)
    lab, tip = [], []
    for tab, w, t, tp in idx:
        tl = t.lower()
        if all(x in tl for x in words):
            lab.append((tab, w, t or tp))
        elif all(x in (tl + " " + tp.lower()) for x in words):
            tip.append((tab, w, t or tp))
    return (lab + tip)[:limit]


def _alive(w):
    try:
        return bool(w.winfo_exists())
    except tk.TclError:
        return False


def jump_to(app, tab, widget):
    """Select the tab, scroll the widget into view and flash it."""
    outer = app.settings_tabs.get(tab)
    if outer is None:
        return False
    try:
        app.settings_nb.select(outer)
        outer.update_idletasks()
        cv, inner = getattr(outer, "_cv", None), getattr(outer, "_inner", None)
        if cv is not None and inner is not None and widget is not None:
            y, x = 0, widget
            while x is not None and x is not inner:
                y += x.winfo_y()
                x = x.master
            h = max(1, inner.winfo_reqheight())
            cv.yview_moveto(max(0.0, (y - 60) / h))
        if widget is not None:
            flash(app, widget)
    except tk.TclError:
        return False
    return True


def jump_to_key(app, tab, key):
    """Open an Advanced tab at the control bound to this setting (the "more…" links)."""
    outer = app.settings_tabs.get(tab)
    target = None
    v = app._vars.get(key)
    if outer is not None and v is not None:
        name = str(v)
        for w in _walk(getattr(outer, "_inner", outer)):
            for opt in ("variable", "textvariable"):
                try:
                    if str(w.cget(opt)) == name:
                        target = w
                        break
                except tk.TclError:
                    continue
            if target is not None:
                break
    return jump_to(app, tab, target)


def flash(app, w, times=6):
    try:
        cls = w.winfo_class()
        if cls not in ("TLabel", "TCheckbutton", "TRadiobutton", "TEntry", "TSpinbox", "TCombobox"):
            return
        orig = str(w.cget("style") or "")
    except tk.TclError:
        return
    _style()

    def step(n):
        try:
            w.configure(style=(f"Flash.{cls}" if n % 2 == 0 else orig))
            if n + 1 < times:
                app.root.after(250, step, n + 1)
            else:
                w.configure(style=orig)
        except tk.TclError:
            pass
    step(0)


def search_bar(app, parent):
    """The "Search settings" box at the top of the window, with a results list that shows while typing."""
    bar = ttk.Frame(parent)
    ttk.Label(bar, text="Search settings").pack(side="left")
    q = tk.StringVar()
    ent = ttk.Entry(bar, textvariable=q, width=36)
    ent.pack(side="left", padx=6)
    hint = ttk.Label(bar, text="e.g. rest, bless, hang up — click a result to go there", style="Muted.TLabel")
    hint.pack(side="left")
    box = tk.Listbox(parent, height=8, background="#0f1318", foreground="#e0e6ef", borderwidth=0,
                     selectbackground="#1f4f7a", activestyle="none")
    hits = []

    def update(*_a):
        hits[:] = search(app, q.get())
        box.delete(0, "end")
        for tab, _w, t in hits:
            box.insert("end", f"{tab}  ›  {' '.join(t.split())[:110]}")
        if q.get().strip():
            if not hits:
                box.insert("end", "(nothing matches)")
            box.configure(height=min(8, max(1, len(hits))))
            if not box.winfo_manager():
                box.pack(fill="x", padx=6, after=bar)
        elif box.winfo_manager():
            box.pack_forget()

    def go(_e=None):
        sel = box.curselection() or ((0,) if hits else ())
        if sel and sel[0] < len(hits):
            tab, w, _t = hits[sel[0]]
            jump_to(app, tab, w)

    q.trace_add("write", update)
    box.bind("<<ListboxSelect>>", go)
    ent.bind("<Return>", go)
    ent.bind("<Escape>", lambda e: q.set(""))
    app.settings_search_var, app.settings_search_box, app._settings_hits = q, box, hits
    return bar
