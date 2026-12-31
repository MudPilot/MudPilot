"""Settings → Advanced (docs/settings-reorg, approved 12-30): a list of topics down the left; each topic page is split
into sections that start folded, with "N options · what's inside · ● N changed" on the header. A green ● marks a
setting changed from its default (hover it for the default); "Reset this section to defaults" asks first and only
touches that section. Drawn from settings_layout; the special editors come from settings_editors.

Every control is bound to the same Tk variable as the rest of the app (App._var), so a change here, on Basic or on
the toolbar shows everywhere at once and saves the moment it's made. Tk 8.6 only: folding = pack_forget."""
import tkinter as tk
from tkinter import ttk, messagebox

from . import config
from . import settings_layout as L

GREEN = "#2fbf71"
SIDE_BG = "#151a21"
SIDE_SEL = "#1f5a3a"
HEAD_BG = "#1b222c"
HEAD_FG = "#e0e6ef"
MUTED = "#8a94a6"
LINK = "#6fb3ff"
FLASH_BG = "#7a6a2a"
DOT = "●"

# saved values that are a whole table (blesses, logon steps, events…): counted in "N options", never dotted or reset
_TABLE_KINDS = (dict,)


# ------------------------------------------------------------------------------------------------ values
def _class(app):
    try:
        return (getattr(app.s.state, "char_class", "") or app.s.settings.char_class or "").strip()
    except Exception:
        return ""


def default_of(app, key):
    return config.new_character_default(key, _class(app))


def resettable(app, key) -> bool:
    """A plain value (tick, number, text, a comma list): it gets a dot and Reset puts it back. Tables don't."""
    if key in L.NO_RESET or not hasattr(app.s.settings, key):
        return False
    cur = getattr(app.s.settings, key)
    if isinstance(cur, _TABLE_KINDS):
        return False
    if isinstance(cur, list) and any(not isinstance(x, str) for x in cur):
        return False
    d = default_of(app, key)
    if isinstance(d, list) and any(not isinstance(x, str) for x in d):
        return False
    return not isinstance(d, _TABLE_KINDS)


def same(a, b) -> bool:
    if isinstance(b, bool) or isinstance(a, bool):
        return bool(a) == bool(b)
    if isinstance(b, (int, float)) and not isinstance(b, bool):
        try:
            return abs(float(a) - float(b)) < 1e-9
        except (TypeError, ValueError):
            return False
    if isinstance(b, list):
        return [str(x).strip() for x in (a or [])] == [str(x).strip() for x in b]
    return (a if a is not None else "") == (b if b is not None else "")


def changed(app, key) -> bool:
    if not resettable(app, key):
        return False
    return not same(getattr(app.s.settings, key), default_of(app, key))


def shown(v) -> str:
    if isinstance(v, bool):
        return "on" if v else "off"
    if isinstance(v, list):
        return ", ".join(str(x) for x in v) or "(blank)"
    if v == "" or v is None:
        return "(blank)"
    return str(v)


def _hidden_for(key):
    """Keys a merged control writes along with this one (proposal section 4): reset them together."""
    return [k for k, to in L.MERGED_AWAY.items() if to == key]


# ------------------------------------------------------------------------------------------------ styles
def _style():
    st = ttk.Style()
    st.configure("Link.TLabel", foreground=LINK)
    st.configure("Dot.TLabel", foreground=GREEN)
    st.configure("Blurb.TLabel", foreground=MUTED)
    st.configure("Topic.TLabel", font=("Segoe UI", 14, "bold"))
    for cls in ("TLabel", "TCheckbutton", "TRadiobutton"):
        st.configure(f"Flash.{cls}", background=FLASH_BG, foreground="#ffffff")
    for cls in ("TEntry", "TSpinbox", "TCombobox"):
        st.configure(f"Flash.{cls}", fieldbackground=FLASH_BG, foreground="#ffffff")


def _tip(app, w, text):
    if not text:
        return
    from .app import Tip
    try:
        Tip(w, text)
    except tk.TclError:
        pass


def row_text(row):
    """A row as one line of words: number / text boxes as '…', grey hints left out ('Opening spell … with at least
    … monsters')."""
    if row["kind"] != "line":
        return " ".join(str(row.get("label") or "").split())
    out = []
    for p in row["parts"]:
        if isinstance(p, str):
            out.append(p)
        elif p[0] == "c":
            out.append(p[2])
        elif p[0] in "sek":
            out.append("…")
        elif p[0] == "b":
            out.append(f"[{p[1]}]")
    return " ".join(" ".join(out).split())


def row_tip(row):
    from .settings_tips import TIPS
    t = row.get("tip")
    if t is None:
        t = next((TIPS[k] for k in row["keys"] if k in TIPS), "")
    lab = " ".join(str(row.get("label") or "").split())
    return "" if not t or " ".join(t.split()) == lab else t


# ------------------------------------------------------------------------------------------------ controls
def _values(app, values):
    if values == "gear_goals":
        from . import gearcalc
        return [(g, g) for g in gearcalc.GOALS]
    return [(v, v) if not isinstance(v, tuple) else v for v in values]


def combo(app, parent, key, values, width=12, free=False):
    """A drop-down for a setting; (value, shown) pairs show words but save the value."""
    pairs = _values(app, values)
    var = app._var(key)
    if all(a == b for a, b in pairs):
        cb = ttk.Combobox(parent, textvariable=var, values=[a for a, _b in pairs], width=width,
                          state="normal" if free else "readonly")
        return cb
    to_shown = dict(pairs)
    to_val = {b: a for a, b in pairs}
    sv = tk.StringVar(value=to_shown.get(var.get(), var.get()))
    cb = ttk.Combobox(parent, textvariable=sv, values=[b for _a, b in pairs], width=width, state="readonly")
    cb.bind("<<ComboboxSelected>>", lambda e: var.set(to_val.get(sv.get(), sv.get())))
    var.trace_add("write", lambda *a: sv.set(to_shown.get(var.get(), var.get())))
    cb._mp_var = var                                  # (search / jump / tests: the setting behind the words)
    return cb


def spinbox(app, parent, key, lo, hi, width=5, inc=None):
    kw = {"increment": inc} if inc else {}
    return ttk.Spinbox(parent, from_=lo, to=hi, width=width, textvariable=app._var(key), **kw)


def _part(app, fr, p, tips, widgets):
    """One piece of a line(...) row, packed left in fr."""
    from . import settings_editors as E
    if isinstance(p, str):
        w = ttk.Label(fr, text=p)
    elif p[0] == "c":
        w = ttk.Checkbutton(fr, text=p[2], variable=app._var(p[1]))
    elif p[0] == "s":
        w = spinbox(app, fr, p[1], p[2], p[3], p[4], p[5])
    elif p[0] == "e":
        w = ttk.Entry(fr, textvariable=app._var(p[1]), width=p[2])
    elif p[0] == "k":
        w = combo(app, fr, p[1], p[2], p[3], p[4])
    elif p[0] == "h":
        w = ttk.Label(fr, text=p[1], style="Muted.TLabel")
    elif p[0] == "b":
        maker = getattr(E, "w_" + p[2], None)
        if maker is not None:
            w = maker(app, fr)
        else:
            fn = getattr(E, p[2], None)
            cmd = (lambda f=fn: f(app)) if fn is not None else (lambda m=p[2]: getattr(app, m)())
            w = ttk.Button(fr, text=p[1], command=cmd)
    else:
        return None
    w.pack(side="left", padx=(0, 5))
    widgets.append(w)
    if tips and not (isinstance(p, tuple) and p[0] == "h"):
        _tip(app, w, tips)
    return w


def draw_row(app, body, r, row, dots=True):
    """One row into a grid: column 0 the changed dot, 1 the label, 2 the control and what follows it.
    Returns the row record {row, widgets, dot, keys}."""
    kind = row["kind"]
    tips = row_tip(row)
    widgets = []
    dot = None
    if dots:
        dot = ttk.Label(body, text="", style="Dot.TLabel", width=2)
        dot.grid(row=r, column=0, sticky="w")
    if kind == "check":
        w = ttk.Checkbutton(body, text=row["label"], variable=app._var(row["keys"][0]))
        w.grid(row=r, column=1, columnspan=2 if row.get("needs") else 3, sticky="w", pady=1)
        widgets.append(w)
    elif kind in ("spin", "entry", "combo", "radio"):
        lab = ttk.Label(body, text=row["label"])
        lab.grid(row=r, column=1, sticky="w", pady=2, padx=(0, 8))
        widgets.append(lab)
        fr = ttk.Frame(body)
        fr.grid(row=r, column=2, columnspan=2, sticky="w")
        key = row["keys"][0]
        if kind == "spin":
            w = spinbox(app, fr, key, row["lo"], row["hi"], row.get("width") or 6, row.get("inc"))
        elif kind == "entry":
            w = ttk.Entry(fr, textvariable=app._var(key), width=row.get("width") or 14)
        elif kind == "combo":
            w = combo(app, fr, key, row["values"], row.get("width") or 12, row.get("free"))
        else:
            for val, txt in row["choices"]:
                b = ttk.Radiobutton(fr, text=txt, value=val, variable=app._var(key))
                b.pack(side="left", padx=(0, 8))
                widgets.append(b)
            w = None
        if w is not None:
            w.pack(side="left")
            widgets.append(w)
        if row.get("after"):
            widgets.append(ttk.Label(fr, text=row["after"]))
            widgets[-1].pack(side="left", padx=(5, 0))
        if row.get("hint"):
            ttk.Label(fr, text=row["hint"], style="Muted.TLabel").pack(side="left", padx=(8, 0))
    elif kind == "line":
        parts = list(row["parts"])
        if parts and isinstance(parts[0], str) and len(parts) > 1:
            lab = ttk.Label(body, text=parts.pop(0))
            lab.grid(row=r, column=1, sticky="w", pady=2, padx=(0, 8))
            widgets.append(lab)
            fr = ttk.Frame(body)
            fr.grid(row=r, column=2, columnspan=2, sticky="w")
        else:
            fr = ttk.Frame(body)
            fr.grid(row=r, column=1, columnspan=3, sticky="w", pady=1)
        for p in parts:
            _part(app, fr, p, tips, widgets)
    elif kind == "editor":
        from . import settings_editors as E
        fn = getattr(E, row["name"])
        w = fn(app, body)
        if w is not None:
            w.grid(row=r, column=1, columnspan=3, sticky="we", pady=(2, 4))
            widgets.append(w)
    elif kind == "note":
        w = ttk.Label(body, text=row["label"], style="Muted.TLabel", wraplength=640, justify="left")
        w.grid(row=r, column=1, columnspan=3, sticky="w", pady=(2, 4))
        widgets.append(w)
    for w in widgets[:1]:
        if tips and kind != "line":
            _tip(app, w, tips)
    for w in widgets[1:]:
        if tips and kind in ("spin", "entry", "combo") and not getattr(w, "_mp_tip", None):
            _tip(app, w, tips)
    rec = {"row": row, "widgets": widgets, "dot": dot, "keys": list(row["keys"])}
    needs = row.get("needs")
    if needs:
        _needs(app, rec, *needs)
    return rec


def _needs(app, rec, key, on, why):
    """Greyed out unless `key` is on (on=True) / off (on=False), with why beside it."""
    note = ttk.Label(rec["widgets"][0].master, text="", style="Muted.TLabel")
    note.grid(row=int(rec["widgets"][0].grid_info().get("row", 0)), column=3, sticky="w", padx=(8, 0)) \
        if rec["widgets"][0].winfo_manager() == "grid" else None
    var = app._var(key)

    def upd(*_a):
        try:
            ok = bool(var.get()) == bool(on)
        except tk.TclError:
            return
        for w in rec["widgets"]:
            try:
                w.state(["!disabled"] if ok else ["disabled"])
            except (tk.TclError, AttributeError):
                pass
        try:
            note.configure(text="" if ok else why)
        except tk.TclError:
            pass
    var.trace_add("write", upd)
    upd()


# ------------------------------------------------------------------------------------------------ the page
class Advanced:
    """The Advanced tab: topic list left, the chosen topic's sections right."""

    def __init__(self, app, parent):
        _style()
        self.app = app
        self.frame = ttk.Frame(parent)
        self.topic = None
        self.rows = []                    # every row record on every topic
        self.sections = {}                # (topic, sid) -> section record
        self.pages = {}                   # topic -> page frame
        self.side = {}                    # topic -> (row frame, name label, dot label)
        self._dots_after = None
        side = tk.Frame(self.frame, background=SIDE_BG, width=230)
        side.pack(side="left", fill="y", padx=(0, 6), pady=4)
        for name in L.TOPIC_NAMES:
            rf = tk.Frame(side, background=SIDE_BG, cursor="hand2")
            rf.pack(fill="x")
            nl = tk.Label(rf, text=name, background=SIDE_BG, foreground=HEAD_FG, font=("Segoe UI", 10),
                          anchor="w", padx=12, pady=6, width=20)
            nl.pack(side="left", fill="x", expand=True)
            dl = tk.Label(rf, text="", background=SIDE_BG, foreground=GREEN, padx=8)
            dl.pack(side="right")
            for w in (rf, nl, dl):
                w.bind("<Button-1>", lambda e, n=name: self.show(n))
            self.side[name] = (rf, nl, dl)
        holder = ttk.Frame(self.frame)
        holder.pack(side="left", fill="both", expand=True)
        self.outer = app._scrolled(holder, self._build)
        self.outer.pack(fill="both", expand=True)
        self.outer._adv = self
        # built open (so the notes fold into tips and long lines wrap); now fold every section and show one topic
        for s in self.sections.values():
            self.fold(s, True)
        self.show(L.TOPIC_NAMES[0])
        self.refresh_dots()

    # ---- build
    def _build(self, cv):
        inner = ttk.Frame(cv, padding=(6, 4, 10, 10))
        for name, blurb, sections in L.TOPICS:
            page = ttk.Frame(inner)
            page.pack(fill="x")
            self.pages[name] = page
            ttk.Label(page, text=name, style="Topic.TLabel").pack(anchor="w")
            ttk.Label(page, text=blurb, style="Blurb.TLabel").pack(anchor="w", pady=(0, 8))
            for s in sections:
                self._section(page, name, s)
        return inner

    def _section(self, page, topic, s):
        app = self.app
        head = tk.Frame(page, background=HEAD_BG, cursor="hand2")
        head.pack(fill="x", pady=(4, 0))
        arrow = tk.Label(head, text="▶", background=HEAD_BG, foreground=HEAD_FG, padx=8)
        arrow.pack(side="left")
        title = tk.Label(head, text=s["title"], background=HEAD_BG, foreground=HEAD_FG,
                         font=("Segoe UI", 10, "bold"), pady=6)
        title.pack(side="left")
        keys = []
        for r in s["rows"]:
            keys += [k for k in r["keys"] if k not in keys]
        count = tk.Label(head, text=f"{len(keys)} option{'s' if len(keys) != 1 else ''} · {s['summary']}",
                         background=HEAD_BG, foreground=MUTED, padx=8)
        count.pack(side="left")
        ch = tk.Label(head, text="", background=HEAD_BG, foreground=GREEN, padx=10)
        ch.pack(side="right")
        body = ttk.Frame(page, padding=(18, 6, 6, 8))
        body.columnconfigure(3, weight=1)
        body.pack(fill="x")
        rec = {"topic": topic, "id": s["id"], "title": s["title"], "head": head, "arrow": arrow, "body": body,
               "changed": ch, "keys": keys, "rows": [], "open": True}
        for w in (head, arrow, title, count, ch):
            w.bind("<Button-1>", lambda e, r=rec: self.fold(r, r["open"]))
        r_ = 0
        for row in s["rows"]:
            rr = draw_row(app, body, r_, row)
            rr["section"] = rec
            rr["topic"] = topic
            rec["rows"].append(rr)
            self.rows.append(rr)
            r_ += 1
        reset = ttk.Frame(body)
        reset.grid(row=r_, column=1, columnspan=3, sticky="w", pady=(8, 0))
        link = ttk.Label(reset, text="Reset this section to defaults", style="Link.TLabel", cursor="hand2")
        link.pack(side="left")
        link.bind("<Button-1>", lambda e, r=rec: self.reset(r))
        ttk.Label(reset, text="(asks first; only this section)", style="Muted.TLabel").pack(side="left", padx=6)
        rec["reset"] = link
        self.sections[(topic, s["id"])] = rec
        for k in keys:
            if k in app._vars:
                app._vars[k].trace_add("write", lambda *a: self.dots_soon())

    # ---- folding / topics
    def fold(self, rec, closed):
        try:
            if closed:
                rec["body"].pack_forget()
            else:
                rec["body"].pack(fill="x", after=rec["head"])
            rec["arrow"].configure(text="▶" if closed else "▼")
            rec["open"] = not closed
        except tk.TclError:
            pass

    def show(self, topic, section=None):
        if topic not in self.pages:
            return False
        for name, page in self.pages.items():
            if name != topic:
                page.pack_forget()
        self.pages[topic].pack(fill="x")
        for name, (rf, nl, dl) in self.side.items():
            bg = SIDE_SEL if name == topic else SIDE_BG
            for w in (rf, nl, dl):
                w.configure(background=bg)
            nl.configure(font=("Segoe UI", 10, "bold" if name == topic else "normal"))
        self.topic = topic
        cv = getattr(self.outer, "_cv", None)
        if section:
            rec = self.sections.get((topic, section))
            if rec is not None:
                self.fold(rec, False)
                self.scroll_to(rec["head"])
                return True
        if cv is not None:
            cv.update_idletasks()
            cv.yview_moveto(0)
        return True

    def scroll_to(self, widget):
        cv, inner = getattr(self.outer, "_cv", None), getattr(self.outer, "_inner", None)
        if cv is None or inner is None or widget is None:
            return
        try:
            cv.update_idletasks()
            inner.event_generate("<Configure>")
            y, x = 0, widget
            while x is not None and x is not inner:
                y += x.winfo_y()
                x = x.master
            h = max(1, inner.winfo_reqheight())
            cv.yview_moveto(max(0.0, (y - 40) / h))
        except tk.TclError:
            pass

    def open_row(self, rec):
        """Open the row's topic and section, scroll to it and flash it."""
        self.show(rec["topic"])
        self.fold(rec["section"], False)
        w = rec["widgets"][0] if rec["widgets"] else rec["section"]["head"]
        self.scroll_to(w)
        flash(self.app, w)

    # ---- dots
    def dots_soon(self):
        if self._dots_after:
            return
        try:
            self._dots_after = self.frame.after(150, self.refresh_dots)
        except tk.TclError:
            pass

    def refresh_dots(self):
        self._dots_after = None
        app = self.app
        by_topic = {}
        try:
            for rec in self.sections.values():
                n = 0
                for rr in rec["rows"]:
                    ch = [k for k in rr["keys"] if changed(app, k)]
                    n += len(ch)
                    if rr["dot"] is not None:
                        rr["dot"].configure(text=DOT if ch else "")
                        if ch:
                            _tip(app, rr["dot"], "Changed from the default — " + "; ".join(
                                f"{k}: default {shown(default_of(app, k))}" for k in ch))
                rec["changed"].configure(text=f"{DOT} {n} changed" if n else "")
                by_topic[rec["topic"]] = by_topic.get(rec["topic"], 0) + n
            for name, (_rf, _nl, dl) in self.side.items():
                dl.configure(text=DOT if by_topic.get(name) else "")
        except tk.TclError:
            pass

    # ---- reset
    def reset(self, rec):
        app = self.app
        keys = []
        for k in rec["keys"]:
            for x in [k] + _hidden_for(k):
                if x not in keys and resettable(app, x):
                    keys.append(x)
        diff = [k for k in keys if not same(getattr(app.s.settings, k), default_of(app, k))]
        win = getattr(app, "settings_win", None) or app.root
        if not diff:
            messagebox.showinfo("Reset this section", f"Nothing in {rec['title']} is changed from its default.",
                                parent=win)
            return False
        names = {}
        for rr in rec["rows"]:
            for k in rr["keys"]:
                names.setdefault(k, " ".join(str(rr["row"]["label"]).split())[:60])
        lines = [f"• {names.get(k, k)}: {shown(getattr(app.s.settings, k))} → {shown(default_of(app, k))}"
                 for k in diff[:14]]
        more = f"\n…and {len(diff) - 14} more" if len(diff) > 14 else ""
        if not messagebox.askyesno("Reset this section",
                                   f"Put {rec['title']} back to its defaults?\n\n" + "\n".join(lines) + more +
                                   "\n\nTables (blesses, logon steps, events…) are left as they are.", parent=win):
            return False
        reset_keys(app, diff)
        app.add_log(f"Settings: {rec['topic']} › {rec['title']} put back to its defaults ({len(diff)})")
        self.refresh_dots()
        return True


def reset_keys(app, keys):
    for k in keys:
        d = default_of(app, k)
        v = app._vars.get(k)
        if v is not None:
            try:
                v.set(", ".join(d) if isinstance(d, list) else d)
                continue
            except tk.TclError:
                pass
        app._ui_pending(k)
        setattr(app.s.settings, k, d)
    if getattr(app, "_save_after", None):
        try:
            app.root.after_cancel(app._save_after)
        except tk.TclError:
            pass
    app._save_after = app.root.after(300, app._save_and_log)


# ------------------------------------------------------------------------------------------------ flash
def flash(app, w, times=6):
    try:
        cls = w.winfo_class()
        if cls not in ("TLabel", "TCheckbutton", "TRadiobutton", "TEntry", "TSpinbox", "TCombobox"):
            kids = [k for k in w.winfo_children() if k.winfo_class() in ("TLabel", "TCheckbutton", "TButton")]
            if not kids:
                return
            w, cls = kids[0], kids[0].winfo_class()
            if cls == "TButton":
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
