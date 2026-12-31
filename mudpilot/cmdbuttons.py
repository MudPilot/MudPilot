"""Your own toolbar buttons and the Customize toolbar window.

Dan, 12-29 (players' feature requests: a get-all button, a deposit-all button): "build the buttons, default should be
not displayed but i'd like the toolbar to be customizable and the ability to add buttons for both. Maybe even a
double click deposit-all button will make the party deposit-all also."

- Settings.command_buttons = [{"label", "cmd"}] — none by default, so nothing new shows until you add one.
- Click: runs the command (like a macro: '^M' between commands). Double-click: runs it, and every party member is
  asked to run it too ('/<name> @do <cmd>' — MudPilot and MegaMUD members both take @do from their leader).
- Settings.toolbar_hidden: toolbar switches you've hidden.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

PRESETS = (("Get all", "get all"), ("Deposit all", "deposit all"))
DOUBLE_MS = 320                   # a second click this soon = double-click (the single one waits that long)
MAX_LABEL = 16


def clean(buttons) -> list:
    """The saved list, tidied: label and command both there, label kept short."""
    out = []
    for b in buttons or []:
        if not isinstance(b, dict):
            continue
        label = str(b.get("label") or "").strip()[:MAX_LABEL]
        cmd = str(b.get("cmd") or "").strip()
        if label and cmd:
            out.append({"label": label, "cmd": cmd})
    return out


def as_macro(cmd: str) -> str:
    """A button sends at once: 'get all' → 'get all^M' (a command already ending '^M' is left alone)."""
    c = (cmd or "").strip()
    return c if c.lower().endswith("^m") else c + "^M"


def party_cmds(cmd: str, party, me: str) -> list:
    """The telepaths that ask each party member to run it too."""
    c = (cmd or "").strip()
    while c.lower().endswith("^m"):
        c = c[:-2].rstrip()
    if not c:
        return []
    me_l = (me or "").strip().lower()
    names = []
    for n in party or {}:
        first = (n or "").split()[0] if (n or "").split() else ""
        if first and first.lower() != me_l and first not in names:
            names.append(first)
    return [f"/{n} @do {c}" for n in names]


class Bar:
    """The command buttons on the toolbar (a frame after the switches)."""

    def __init__(self, app, parent, panel, text, muted):
        self.app, self.parent = app, parent
        self.colours = (panel, text, muted)
        self.frame = tk.Frame(parent, background=panel)
        self.frame.pack(side="left", padx=(6, 0))
        self._pending = {}
        self.build()

    def build(self):
        for w in self.frame.winfo_children():
            w.destroy()
        panel, text, _muted = self.colours
        from .app import Tip
        for i, b in enumerate(clean(getattr(self.app.s.settings, "command_buttons", None))):
            w = tk.Label(self.frame, text=b["label"], font=("Segoe UI", 9, "bold"), padx=8, pady=3,
                         background="#2b3a52", foreground=text, cursor="hand2", borderwidth=0)
            w.pack(side="left", padx=2)
            w.bind("<ButtonRelease-1>", lambda e, b=b, i=i: self._click(i, b))
            w.bind("<Double-Button-1>", lambda e, b=b, i=i: self._double(i, b))
            w.bind("<Button-3>", lambda e: self.app._toolbar_menu(e))
            Tip(w, f"{b['label']}: sends '{b['cmd']}'\nDouble-click: you and everyone in your party "
                   f"(each member is sent @do)")

    def _click(self, i, b):
        if i in self._pending:
            return                                   # (the second click of a double-click: _double has it)
        self._pending[i] = self.app.root.after(DOUBLE_MS, lambda: self._single(i, b))

    def _single(self, i, b):
        self._pending.pop(i, None)
        from . import uilog
        uilog.you(f"clicked the '{b['label']}' button")
        self.app.run_macro(as_macro(b["cmd"]))

    def _double(self, i, b):
        aid = self._pending.pop(i, None)
        if aid is not None:
            try:
                self.app.root.after_cancel(aid)
            except tk.TclError:
                pass
        self._pending[i] = None                      # (swallow the release that follows)
        self.app.root.after(DOUBLE_MS, lambda: self._pending.pop(i, None))
        from . import uilog
        s = self.app.s
        tells = party_cmds(b["cmd"], s.state.party, s.settings.my_name)
        uilog.you(f"double-clicked the '{b['label']}' button" + (" (party too)" if tells else ""))
        self.app.run_macro(as_macro(b["cmd"]))
        for t in tells:
            s.send(t)
        if tells:
            self.app.add_log(f"{b['label']}: asked {len(tells)} party member{'s' if len(tells) != 1 else ''} "
                             f"to '{b['cmd']}' too")
        elif s.state.party:
            self.app.add_log(f"{b['label']}: nobody else in the party to ask")


class Customize(tk.Toplevel):
    """Toolbar switches shown / hidden, and your own command buttons."""

    def __init__(self, app, quick_buttons):
        super().__init__(app.root)
        self.app = app
        self.title("Customize toolbar")
        self.transient(app.root)
        self.resizable(False, False)
        cfg = app.s.settings
        pad = {"padx": 10, "pady": 4}
        sw = ttk.LabelFrame(self, text="Switches on the toolbar (untick to hide)", padding=8)
        sw.grid(row=0, column=0, sticky="nsew", **pad)
        hidden = set(getattr(cfg, "toolbar_hidden", None) or [])
        self.show = {}
        for n, (key, label, _tip) in enumerate(quick_buttons):
            v = tk.BooleanVar(value=key not in hidden)
            self.show[key] = v
            ttk.Checkbutton(sw, text=label, variable=v).grid(row=n % 12, column=n // 12, sticky="w", padx=(0, 12))

        cb = ttk.LabelFrame(self, text="Your buttons (none shown until you add one)", padding=8)
        cb.grid(row=0, column=1, sticky="nsew", **pad)
        self.items = clean(getattr(cfg, "command_buttons", None))
        self.lb = tk.Listbox(cb, height=8, width=34, activestyle="none", exportselection=False,
                             background="#0f1318", foreground="#e0e6ef", selectbackground="#2e3d52")
        self.lb.grid(row=0, column=0, columnspan=4, sticky="we")
        self.lb.bind("<<ListboxSelect>>", lambda e: self._pick())
        ttk.Label(cb, text="Label").grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.v_label = tk.StringVar()
        ttk.Entry(cb, textvariable=self.v_label, width=16).grid(row=1, column=1, columnspan=3, sticky="w", pady=(6, 0))
        ttk.Label(cb, text="Command").grid(row=2, column=0, sticky="w")
        self.v_cmd = tk.StringVar()
        ttk.Entry(cb, textvariable=self.v_cmd, width=30).grid(row=2, column=1, columnspan=3, sticky="w")
        row = ttk.Frame(cb)
        row.grid(row=3, column=0, columnspan=4, sticky="w", pady=(6, 0))
        ttk.Button(row, text="Add", command=self._add).pack(side="left")
        ttk.Button(row, text="Change", command=self._change).pack(side="left", padx=4)
        ttk.Button(row, text="Remove", command=self._remove).pack(side="left")
        ttk.Button(row, text="◀", width=3, command=lambda: self._move(-1)).pack(side="left", padx=(8, 0))
        ttk.Button(row, text="▶", width=3, command=lambda: self._move(1)).pack(side="left", padx=2)
        pr = ttk.Frame(cb)
        pr.grid(row=4, column=0, columnspan=4, sticky="w", pady=(6, 0))
        ttk.Label(pr, text="Quick add:").pack(side="left")
        for label, cmd in PRESETS:
            ttk.Button(pr, text=label, command=lambda l=label, c=cmd: self._preset(l, c)).pack(side="left", padx=3)
        ttk.Label(cb, text="Click = you. Double-click = you and your whole party (each member gets '@do <command>').\n"
                           "Several commands: put ^M between them, e.g.  get all^Mi",
                  foreground="#8a96a8", justify="left").grid(row=5, column=0, columnspan=4, sticky="w", pady=(8, 0))

        bt = ttk.Frame(self)
        bt.grid(row=1, column=0, columnspan=2, sticky="e", padx=10, pady=(4, 10))
        ttk.Button(bt, text="Save", command=self._save).pack(side="left")
        ttk.Button(bt, text="Cancel", command=self.destroy).pack(side="left", padx=6)
        self._fill()
        self.grab_set()

    def _fill(self, sel=None):
        self.lb.delete(0, "end")
        for b in self.items:
            self.lb.insert("end", f"{b['label']}  —  {b['cmd']}")
        if sel is not None and 0 <= sel < len(self.items):
            self.lb.selection_set(sel)
            self.lb.see(sel)

    def _sel(self):
        s = self.lb.curselection()
        return s[0] if s else None

    def _pick(self):
        i = self._sel()
        if i is not None:
            self.v_label.set(self.items[i]["label"])
            self.v_cmd.set(self.items[i]["cmd"])

    def _values(self):
        label, cmd = self.v_label.get().strip()[:MAX_LABEL], self.v_cmd.get().strip()
        if not label or not cmd:
            from tkinter import messagebox
            messagebox.showinfo("Customize toolbar", "Give the button a label and a command.", parent=self)
            return None
        return {"label": label, "cmd": cmd}

    def _add(self):
        v = self._values()
        if v:
            self.items.append(v)
            self._fill(len(self.items) - 1)

    def _preset(self, label, cmd):
        self.items.append({"label": label, "cmd": cmd})
        self._fill(len(self.items) - 1)

    def _change(self):
        i, v = self._sel(), self._values()
        if i is not None and v:
            self.items[i] = v
            self._fill(i)

    def _remove(self):
        i = self._sel()
        if i is not None:
            del self.items[i]
            self._fill(min(i, len(self.items) - 1))

    def _move(self, d):
        i = self._sel()
        if i is None or not 0 <= i + d < len(self.items):
            return
        self.items[i], self.items[i + d] = self.items[i + d], self.items[i]
        self._fill(i + d)

    def _save(self):
        cfg = self.app.s.settings
        cfg.toolbar_hidden = [k for k, v in self.show.items() if not v.get()]
        cfg.command_buttons = clean(self.items)
        cfg.save()
        self.app.toolbar_changed()
        from . import uilog
        uilog.you(f"saved the toolbar: {len(cfg.command_buttons)} button(s) of your own, "
                  f"{len(cfg.toolbar_hidden)} switch(es) hidden")
        self.destroy()
