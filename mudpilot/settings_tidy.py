"""(Dan, 2026-12-10: "turn the paragraph notes into hover tips too") A settings note on its own line — the grey
paragraph under a heading or a tick box — moves into the hover tip of what it explains, which gets a small ⓘ.

Only notes alone on their line (full width in a grid, or packed top to bottom) and at least NOTE_MIN characters.
A note that something keeps up to date (a status the app holds on to) stays on screen. Folded notes are hidden,
never destroyed, so code that updates one later can't fail; Settings search skips them (_mp_folded) and finds the
text in the tip of what it explains."""
import tkinter as tk

NOTE_MIN = 60
ANCHOR_CLASSES = ("TLabel", "TCheckbutton", "TRadiobutton")
MARK = " ⓘ"


def _kept(app) -> set:
    """Widgets the app keeps a handle on (status lines it changes later): never folded."""
    out = set()
    for v in list(vars(app).values()):
        if isinstance(v, tk.Misc):
            out.add(str(v))
    return out


def _is_note(w) -> bool:
    try:
        if w.winfo_class() != "TLabel" or str(w.cget("style") or "") != "Muted.TLabel":
            return False
        if str(w.cget("textvariable") or ""):
            return False
        txt = str(w.cget("text") or "").strip()
    except tk.TclError:
        return False
    return len(txt) >= NOTE_MIN and txt != MARK.strip()


def _anchor(w):
    """What the note explains: the widget just above it on its own line (a heading, tick box or label), or None."""
    mgr = w.winfo_manager()
    sibs = [k for k in w.master.winfo_children() if k is not w and k.winfo_manager() == mgr]
    if mgr == "grid":
        gi = w.grid_info()
        if int(gi.get("columnspan", 1)) < 2 or int(gi.get("column", 0)) != 0:
            return None                                   # a hint beside a box, not a paragraph
        row = int(gi.get("row", 0))
        above = [k for k in sibs if int(k.grid_info().get("row", -1)) < row]
        if not above:
            return None
        r = max(int(k.grid_info()["row"]) for k in above)
        cands = sorted((k for k in above if int(k.grid_info()["row"]) == r),
                       key=lambda k: int(k.grid_info().get("column", 0)))
        return cands[0] if cands else None
    if mgr == "pack":
        pi = w.pack_info()
        if pi.get("side", "top") not in ("top", "bottom"):
            return None                                   # a phrase inside a row of widgets
        kids = [k for k in w.master.pack_slaves()]
        i = kids.index(w) if w in kids else -1
        if i <= 0:
            return None
        prev = kids[i - 1]
        if prev.winfo_manager() == "pack" and prev.pack_info().get("side", "top") in ("left", "right"):
            return None
        return prev
    return None


def _first_anchor_widget(a):
    """A frame above a note: its first label / tick box carries the tip."""
    if a.winfo_class() in ANCHOR_CLASSES:
        return a
    stack = list(a.winfo_children())
    while stack:
        k = stack.pop(0)
        if k.winfo_class() in ANCHOR_CLASSES:
            return k
        stack.extend(k.winfo_children())
    return None


def fold(app, top, Tip) -> int:
    top.update_idletasks()
    kept = _kept(app)
    notes, stack = [], list(top.winfo_children())
    while stack:
        w = stack.pop(0)
        stack.extend(w.winfo_children())
        if _is_note(w) and str(w) not in kept:
            notes.append(w)
    n = 0
    for w in notes:
        try:
            a = _anchor(w)
            a = _first_anchor_widget(a) if a is not None else None
            if a is None or str(a) in kept or _is_note(a):
                continue
            note = str(w.cget("text")).strip()
            old = str(getattr(a, "_mp_tip", "") or "")
            Tip(a, (old + "\n\n" + note) if old else note)
            t = str(a.cget("text") or "")
            if not t.endswith(MARK):
                a.configure(text=t + MARK)
            if w.winfo_manager() == "grid":
                w.grid_remove()
            else:
                w.pack_forget()
            w._mp_folded = True
            n += 1
        except tk.TclError:
            continue
    return n
