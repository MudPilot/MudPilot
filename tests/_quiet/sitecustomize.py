"""Test runs only (runall puts this folder on PYTHONPATH): MudPilot's windows don't jump in front of what you're doing.
Dan, 12-13: "keep all the mudpilot as it runs tests from becoming the focus on my screen". The app raises pop-ups,
makes them topmost for a moment and forces focus; in tests those do nothing at the OS level (Tk still works)."""
try:
    import tkinter as _tk

    _orig_attr = _tk.Wm.wm_attributes

    def _attributes(self, *args, **kw):
        a = list(args)
        for i, x in enumerate(a[:-1]):
            if str(x) in ("-topmost", "topmost") and str(a[i + 1]).lower() in ("1", "true", "yes"):
                return ""
        if kw.get("topmost") in (1, True, "1", "true"):
            return ""
        return _orig_attr(self, *args, **kw)
    _tk.Wm.wm_attributes = _tk.Wm.attributes = _attributes

    _orig_raise = _tk.Misc.tkraise

    def _raise(self, *a, **k):
        if isinstance(self, _tk.Wm):
            return None                       # a window to the front: not in tests
        return _orig_raise(self, *a, **k)
    _tk.Misc.tkraise = _tk.Misc.lift = _raise

    def _focus_force(self):
        try:
            self.focus_set()                  # Tk's own focus, without taking the desktop's
        except _tk.TclError:
            pass
    _tk.Misc.focus_force = _focus_force

    _orig_focus_get = _tk.Misc.focus_get

    def _focus_get(self):
        # the window never gets the desktop's focus here, so Tk's answer is None: give the widget it would have
        w = _orig_focus_get(self)
        if w is not None:
            return w
        try:
            name = self.tk.call("focus", "-lastfor", self._w)
            return self._nametowidget(name) if name else None
        except Exception:
            return None
    _tk.Misc.focus_get = _focus_get
except Exception:
    pass
