"""Settings → Basic (docs/settings-reorg, approved 12-30): the everyday settings in eight boxes, each with a "more…"
link to its Advanced topic, plus the window's search box. What's on the page comes from settings_layout.BASIC; the
search covers Basic and every Advanced row, folded or not (it reads the layout, not the widgets)."""
import tkinter as tk
from tkinter import ttk

from . import settings_layout as L
from . import settings_advanced as A

BASIC = "Basic"
ADVANCED = "Advanced"
MELEE_CMDS = L.MELEE_CMDS
LINK = A.LINK


def _style():
    A._style()


def build(app, parent):
    """The Basic page. app._basic_rows: every row record (settings_advanced.draw_row) on it."""
    _style()
    f = ttk.Frame(parent, padding=10)
    app._basic_rows = []
    app._basic_refresh = []
    ttk.Label(f, text="The everyday settings. Everything else is under Advanced, by topic (\"more…\" in each box, or "
                      "search above). A green ● = changed from the default.", style="Muted.TLabel").grid(
        row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
    cols = [ttk.Frame(f), ttk.Frame(f)]
    for i, c in enumerate(cols):
        c.grid(row=1, column=i, sticky="nsew", padx=(0, 10) if i == 0 else 0)
        f.columnconfigure(i, weight=1)
    for title, col, more_to, rows in L.BASIC:
        box = ttk.LabelFrame(cols[col], text=title, padding=8)
        box.pack(fill="x", pady=(0, 8))
        box.columnconfigure(3, weight=1)
        r = 0
        for row in rows:
            rec = A.draw_row(app, box, r, row)
            rec["topic"], rec["section"] = BASIC, {"title": title}
            app._basic_rows.append(rec)
            for k in row["keys"]:
                if k in app._vars:
                    app._vars[k].trace_add("write", lambda *a: dots_soon(app))
            r += 1
        topic, sid = more_to
        more = ttk.Label(box, text=f"more… ({topic})", style="Link.TLabel", cursor="hand2")
        more.grid(row=r, column=0, columnspan=4, sticky="e", pady=(4, 0))
        more.bind("<Button-1>", lambda e, t=topic, s=sid: open_place(app, t, s))
        more._mp_more = (topic, sid)
    refresh_dots(app)
    return f


def dots_soon(app):
    if getattr(app, "_basic_dots_after", None):
        return
    try:
        app._basic_dots_after = app.root.after(150, refresh_dots, app)
    except tk.TclError:
        pass


def refresh_dots(app):
    app._basic_dots_after = None
    for rec in getattr(app, "_basic_rows", None) or []:
        if rec["dot"] is None:
            continue
        try:
            rec["dot"].configure(text=A.DOT if any(A.changed(app, k) for k in rec["keys"]) else "")
        except tk.TclError:
            pass


def _mode(app):
    cfg = app.s.settings
    return "run" if not cfg.auto_combat else "sneak" if cfg.sneak_by else "fight"


def _set_mode(app, mode):
    if hasattr(app, "set_combat_mode") and hasattr(app, "_paint_combat") and getattr(app, "quick", None):
        app.set_combat_mode(mode, why="Settings → Basic")
    else:
        app._var("auto_combat").set(mode != "run")
        app._var("sneak_by").set(mode == "sneak")


# ------------------------------------------------------------------ going places
def _alive(w):
    try:
        return bool(w.winfo_exists())
    except (tk.TclError, AttributeError):
        return False


def open_place(app, topic, section=None):
    """Select Basic, or Advanced at a topic (and unfold a section)."""
    nb, tabs = getattr(app, "settings_nb", None), getattr(app, "settings_tabs", None) or {}
    if nb is None:
        return False
    try:
        if topic == BASIC:
            nb.select(tabs[BASIC])
            return True
        adv = getattr(app, "settings_adv", None)
        if adv is None or topic not in adv.pages:
            return False
        nb.select(tabs[ADVANCED])
        nb.update_idletasks()
        return adv.show(topic, section)
    except (tk.TclError, KeyError):
        return False


# ------------------------------------------------------------------ search
def _index():
    """[(topic, section title, row, searchable label, searchable rest)] from the layout — every row, folded or not."""
    out = []
    for topic, _sid, stitle, row in L.all_rows():
        if row["kind"] == "note":
            continue
        lab = " ".join(str(row.get("label") or "").split()).lower()
        rest = " ".join([A.row_tip(row), " ".join(row["keys"]), " ".join(k.replace("_", " ") for k in row["keys"]),
                         stitle, topic]).lower()
        out.append((topic, stitle, row, lab, rest))
    return out


_IDX = []


def search(app, query, limit=60):
    """[(place, row, shown text)] for rows whose label (first) or tip / setting name / section (after) holds every
    word typed. place = 'Basic' or an Advanced topic; shown = 'Section › label'."""
    words = [x for x in str(query or "").lower().split() if x]
    if not words:
        return []
    if not _IDX:
        _IDX.extend(_index())
    lab, rest, seen = [], [], set()
    for topic, stitle, row, tl, tr in _IDX:
        if id(row) in seen:
            continue
        hit = (topic, row, f"{stitle} › {A.row_text(row)}")
        if all(x in tl for x in words):
            lab.append(hit)
        elif all(x in (tl + " " + tr) for x in words):
            rest.append(hit)
        else:
            continue
        seen.add(id(row))
    order = lambda h: 1 if h[0] == BASIC else 0          # Advanced first: that's where the full set lives
    return (sorted(lab, key=order) + sorted(rest, key=order))[:limit]


def record_for(app, place, row):
    recs = getattr(app, "_basic_rows", None) if place == BASIC else \
        getattr(getattr(app, "settings_adv", None), "rows", None)
    for rec in recs or []:
        if rec["row"] is row:
            return rec
    return None


def jump_to(app, place, row):
    """Go to a search hit: its tab / topic, unfold its section, scroll to it and flash it."""
    rec = record_for(app, place, row)
    if rec is None:
        return False
    if place == BASIC:
        if not open_place(app, BASIC):
            return False
        outer = app.settings_tabs[BASIC]
        w = rec["widgets"][0] if rec["widgets"] else None
        cv, inner = getattr(outer, "_cv", None), getattr(outer, "_inner", None)
        try:
            if cv is not None and inner is not None and w is not None:
                outer.update_idletasks()
                y, x = 0, w
                while x is not None and x is not inner:
                    y += x.winfo_y()
                    x = x.master
                cv.yview_moveto(max(0.0, (y - 60) / max(1, inner.winfo_reqheight())))
            if w is not None:
                A.flash(app, w)
        except tk.TclError:
            return False
        return True
    try:
        app.settings_nb.select(app.settings_tabs[ADVANCED])
        app.settings_nb.update_idletasks()
        app.settings_adv.open_row(rec)
    except (tk.TclError, KeyError, AttributeError):
        return False
    return True


def jump_to_key(app, key):
    """Open Advanced at the row that shows this setting."""
    for topic, _sid, _st, row in L.all_rows():
        if topic != BASIC and key in row["keys"]:
            return jump_to(app, topic, row)
    return False


def flash(app, w, times=6):
    A.flash(app, w, times)


def search_bar(app, parent):
    """The "Search settings" box at the top of the window, with a results list that shows while typing."""
    bar = ttk.Frame(parent)
    ttk.Label(bar, text="Search settings").pack(side="left")
    q = tk.StringVar()
    ent = ttk.Entry(bar, textvariable=q, width=36)
    ent.pack(side="left", padx=6)
    hint = ttk.Label(bar, text="e.g. rest, bless, hang up — finds folded settings too; click one to go there",
                     style="Muted.TLabel")
    hint.pack(side="left")
    box = tk.Listbox(parent, height=8, background="#0f1318", foreground="#e0e6ef", borderwidth=0,
                     selectbackground="#1f4f7a", activestyle="none")
    hits = []

    def update(*_a):
        hits[:] = search(app, q.get())
        box.delete(0, "end")
        for place, _row, t in hits:
            box.insert("end", f"{place}  ›  {t[:120]}")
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
            place, row, _t = hits[sel[0]]
            jump_to(app, place, row)

    q.trace_add("write", update)
    box.bind("<<ListboxSelect>>", go)
    ent.bind("<Return>", go)
    ent.bind("<Escape>", lambda e: q.set(""))
    app.settings_search_var, app.settings_search_box, app._settings_hits = q, box, hits
    return bar
