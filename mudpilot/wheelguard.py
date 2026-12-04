"""The mouse wheel never changes a setting.

(Qzyphus / Dan, 2026-12-04: scrolling down the Settings window, the wheel landed on a dropdown or number box and
changed it — "a good way to fuck up your settings and not notice".) Tk's dropdowns (TCombobox) and number boxes
(TSpinbox, and on newer Tk the sliders) step their value on the wheel. Take those wheel bindings away for the whole
program, so the wheel goes on to whatever scrolls the page (the Settings pages' own wheel handler is bound to 'all').
Click the arrows or type to change a value; an open dropdown list still scrolls with the wheel (that's a Listbox).
"""
from __future__ import annotations

CLASSES = ("TCombobox", "TSpinbox", "Spinbox", "TScale", "Scale")
WHEELISH = ("Wheel", "Button-4", "Button-5", "TouchpadScroll")


def install(root) -> list:
    """Remove value-changing wheel bindings; returns [(class, sequence)] taken away."""
    gone = []
    for cls in CLASSES:
        try:
            seqs = root.bind_class(cls)
        except Exception:
            continue
        for seq in seqs:
            if any(w in seq for w in WHEELISH):
                try:
                    root.unbind_class(cls, seq)
                    gone.append((cls, seq))
                except Exception:
                    pass
    return gone
