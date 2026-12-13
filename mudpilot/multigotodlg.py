"""The Multi Go to window: the list of stops (drag or Up/Down to reorder), and the commands for the stop you click.

Stops come from the Goto window ('+ Multi Go to' or right-click → Add to Multi Go to). Each command can wait for a
line of text and be sent again until it shows up (peruse a book that doesn't always work)."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

BG = "#151a21"


class MultiGotoWin(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app.root)
        self.app, self.s = app, app.s
        self.mg = self.s.multigoto
        self.mg.load()
        self.title("Multi Go to")
        self.geometry("760x600")
        self.configure(background=BG)
        self.transient(app.root)

        # ---- saved lists ('quest scripts')
        sv = ttk.Frame(self)
        sv.pack(fill="x", padx=8, pady=(8, 0))
        ttk.Label(sv, text="Saved lists:").pack(side="left")
        self.saved_var = tk.StringVar(value=getattr(self.mg, "name", ""))
        self.saved_cb = ttk.Combobox(sv, textvariable=self.saved_var, width=28, state="readonly")
        self.saved_cb.pack(side="left", padx=(6, 0))
        self.saved_cb.bind("<<ComboboxSelected>>", lambda e: self._open_saved())
        ttk.Button(sv, text="Save as…", command=self._save_as).pack(side="left", padx=(6, 0))
        ttk.Button(sv, text="Delete", command=self._delete_saved).pack(side="left", padx=(4, 0))
        ttk.Button(sv, text="New (empty)", command=self._new).pack(side="left", padx=(4, 0))
        self._fill_saved()

        top = ttk.Frame(self)
        top.pack(fill="both", expand=True, padx=8, pady=(6, 4))
        ttk.Label(top, text="Stops, in order (drag to move, or Up / Down). Click a stop to give it commands. "
                            "Changes to a saved list: Save as… again to keep them.",
                  style="Muted.TLabel").pack(anchor="w")
        fr = ttk.Frame(top)
        fr.pack(fill="both", expand=True, pady=(4, 0))
        self.tree = ttk.Treeview(fr, columns=("room", "cmds"), show="tree headings", selectmode="browse", height=8)
        self.tree.heading("#0", text="Stop")
        self.tree.heading("room", text="Room")
        self.tree.heading("cmds", text="Commands there")
        self.tree.column("#0", width=230)
        self.tree.column("room", width=90, anchor="center")
        self.tree.column("cmds", width=260)
        sb = ttk.Scrollbar(fr, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._show_cmds())
        self.tree.bind("<ButtonPress-1>", self._drag_start)
        self.tree.bind("<B1-Motion>", self._drag_move)
        self.tree.bind("<Delete>", lambda e: self._remove())

        b = ttk.Frame(top)
        b.pack(fill="x", pady=(4, 0))
        ttk.Button(b, text="▲ Up", command=lambda: self._move(-1)).pack(side="left")
        ttk.Button(b, text="▼ Down", command=lambda: self._move(1)).pack(side="left", padx=(4, 0))
        ttk.Button(b, text="Remove", command=self._remove).pack(side="left", padx=(4, 0))
        ttk.Button(b, text="Clear all", command=self._clear).pack(side="left", padx=(4, 0))
        self.outside = tk.BooleanVar(value=False)
        self.out_cb = ttk.Checkbutton(b, text="Stop next door", variable=self.outside, command=self._set_outside)
        self.out_cb.pack(side="left", padx=(10, 0))
        ttk.Button(b, text="Add rooms from Goto…", command=self._open_goto).pack(side="right")

        # ---- commands for the selected stop
        cf = ttk.LabelFrame(self, text="Commands at this stop (typed in order once you're there)")
        cf.pack(fill="both", expand=False, padx=8, pady=4)
        self.ctree = ttk.Treeview(cf, columns=("wait", "tries"), show="tree headings", selectmode="browse", height=5)
        self.ctree.heading("#0", text="Command")
        self.ctree.heading("wait", text="Wait for this text")
        self.ctree.heading("tries", text="Tries")
        self.ctree.column("#0", width=250)
        self.ctree.column("wait", width=250)
        self.ctree.column("tries", width=60, anchor="center")
        self.ctree.pack(fill="x", padx=6, pady=(4, 2))
        self.ctree.bind("<<TreeviewSelect>>", lambda e: self._cmd_to_fields())
        row = ttk.Frame(cf)
        row.pack(fill="x", padx=6, pady=2)
        ttk.Label(row, text="Command").grid(row=0, column=0, sticky="w")
        ttk.Label(row, text="Wait for (optional)").grid(row=0, column=1, sticky="w", padx=(6, 0))
        ttk.Label(row, text="Tries").grid(row=0, column=2, sticky="w", padx=(6, 0))
        self.c_cmd, self.c_wait, self.c_tries = tk.StringVar(), tk.StringVar(), tk.StringVar(value="1")
        ce = ttk.Entry(row, textvariable=self.c_cmd, width=30)
        ce.grid(row=1, column=0, sticky="we")
        ce.bind("<Return>", lambda e: self._cmd_add())
        ttk.Entry(row, textvariable=self.c_wait, width=30).grid(row=1, column=1, sticky="we", padx=(6, 0))
        ttk.Spinbox(row, from_=1, to=20, textvariable=self.c_tries, width=4).grid(row=1, column=2, padx=(6, 0))
        row.columnconfigure(0, weight=1)
        row.columnconfigure(1, weight=1)
        cb = ttk.Frame(cf)
        cb.pack(fill="x", padx=6, pady=(2, 6))
        ttk.Button(cb, text="Add", command=self._cmd_add).pack(side="left")
        ttk.Button(cb, text="Update", command=self._cmd_update).pack(side="left", padx=(4, 0))
        ttk.Button(cb, text="Remove", command=self._cmd_remove).pack(side="left", padx=(4, 0))
        ttk.Button(cb, text="▲", width=3, command=lambda: self._cmd_move(-1)).pack(side="left", padx=(4, 0))
        ttk.Button(cb, text="▼", width=3, command=lambda: self._cmd_move(1)).pack(side="left", padx=(2, 0))
        ttk.Label(cb, text="With 'wait for': sent again until that text shows up (each try waits ~8 s).",
                  style="Muted.TLabel").pack(side="left", padx=(8, 0))

        # ---- start / stop
        bot = ttk.Frame(self)
        bot.pack(fill="x", padx=8, pady=(4, 8))
        self.go_b = ttk.Button(bot, text="▶ Start from the top", style="Accent.TButton", command=lambda: self._start(0))
        self.go_b.pack(side="left")
        ttk.Button(bot, text="Start from the selected stop", command=self._start_sel).pack(side="left", padx=(6, 0))
        self.stop_b = ttk.Button(bot, text="■ Stop", command=self._stop)
        self.stop_b.pack(side="left", padx=(6, 0))
        self.repeat = tk.BooleanVar(value=bool(self.mg.repeat))
        ttk.Checkbutton(bot, text="Repeat when done", variable=self.repeat,
                        command=self._set_repeat).pack(side="left", padx=(10, 0))
        self.back_loop = tk.BooleanVar(value=bool(self.mg.back_loop))
        bl = ttk.Checkbutton(bot, text="Back to my loop when done", variable=self.back_loop,
                             command=self._set_back_loop)
        bl.pack(side="left", padx=(10, 0))
        try:
            from .app import Tip
            Tip(bl, "When the last stop's done, walk back to the loop you were running when you started this "
                    "(or your last loop) and carry on looping it")
        except Exception:
            pass
        ttk.Button(bot, text="Close", command=self.destroy).pack(side="right")
        self.status = ttk.Label(self, text="", style="Muted.TLabel")
        self.status.pack(fill="x", padx=8, pady=(0, 8))
        self.bind("<Escape>", lambda e: self.destroy())
        self._drag = None
        self.mg.on_change = lambda: self.after(0, self.refresh)
        self.fill()
        self._poll()

    def destroy(self):
        if self.mg.on_change is not None:
            self.mg.on_change = None
        try:
            if getattr(self.app, "_multigoto_win", None) is self:
                self.app._multigoto_win = None
        except Exception:
            pass
        super().destroy()

    # ------------------------------------------------------------ stops
    def fill(self, sel=None):
        cur = sel if sel is not None else self._sel()
        self.tree.delete(*self.tree.get_children())
        run = self.mg.run
        for i, st in enumerate(self.mg.stops):
            cmds = "; ".join(c["cmd"] + (f" (until '{c['wait']}')" if c["wait"] else "") for c in st["cmds"])
            mark = "▶ " if run and run["i"] == i else ""
            name = mark + f"{i + 1}. " + ("next to " if st["outside"] else "") + st["name"]
            self.tree.insert("", "end", iid=str(i), text=name,
                             values=(f"{st['room'][0]}/{st['room'][1]}", cmds or "—"))
        if cur is not None and cur < len(self.mg.stops):
            self.tree.selection_set(str(cur))
            self.tree.see(str(cur))
        self._show_cmds()
        self.refresh()

    def refresh(self):
        try:
            if len(self.tree.get_children()) != len(self.mg.stops) or [
                    self.tree.set(str(i), "room") if self.tree.exists(str(i)) else None
                    for i in range(len(self.mg.stops))] != [f"{st['room'][0]}/{st['room'][1]}" for st in self.mg.stops]:
                # stops added from the Goto window (+ Multi Go to / Add rooms…) while this list is open: show
                # them (12-13 live: they were saved but the list on screen stayed as it was)
                self.fill()
                return
            txt = self.mg.status_text() or ("Not running" if self.mg.stops else
                                            "Empty — add rooms from the Goto window (+ Multi Go to)")
            self.status.configure(text=txt)
            run = self.mg.run
            for i in range(len(self.mg.stops)):
                t = self.tree.item(str(i), "text")
                base = t[2:] if t.startswith("▶ ") else t
                self.tree.item(str(i), text=("▶ " if run and run["i"] == i else "") + base)
        except tk.TclError:
            pass

    def _poll(self):
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        self.refresh()
        self.after(1000, self._poll)

    def _sel(self):
        s = self.tree.selection()
        return int(s[0]) if s else None

    def _save(self, sel=None):
        self.mg.save()
        self.fill(sel)

    def _move(self, d):
        i = self._sel()
        if i is None or self.mg.running():
            return
        j = i + d
        if 0 <= j < len(self.mg.stops):
            st = self.mg.stops
            st[i], st[j] = st[j], st[i]
            self._save(j)

    def _remove(self):
        i = self._sel()
        if i is None or self.mg.running():
            return
        del self.mg.stops[i]
        self._save(min(i, len(self.mg.stops) - 1) if self.mg.stops else None)

    def _clear(self):
        if self.mg.running() or not self.mg.stops:
            return
        from tkinter import messagebox
        if messagebox.askyesno("Multi Go to", "Clear every stop from the list?", parent=self):
            self.mg.stops = []
            self._save()

    def _set_outside(self):
        i = self._sel()
        if i is None:
            return
        self.mg.stops[i]["outside"] = bool(self.outside.get())
        self._save(i)

    def _drag_start(self, ev):
        iid = self.tree.identify_row(ev.y)
        self._drag = int(iid) if iid else None

    def _drag_move(self, ev):
        if self._drag is None or self.mg.running():
            return
        iid = self.tree.identify_row(ev.y)
        if not iid:
            return
        j = int(iid)
        i = self._drag
        if j != i:
            st = self.mg.stops
            st.insert(j, st.pop(i))
            self._drag = j
            self._save(j)

    def _open_goto(self):
        from .gotodlg import Picker
        Picker(self.app, "goto", adding=True)      # picks add stops here; nothing walks

    # ------------------------------------------------------------ commands
    def _show_cmds(self):
        self.ctree.delete(*self.ctree.get_children())
        i = self._sel()
        if i is None or i >= len(self.mg.stops):
            self.outside.set(False)
            return
        st = self.mg.stops[i]
        self.outside.set(bool(st["outside"]))
        for k, c in enumerate(st["cmds"]):
            self.ctree.insert("", "end", iid=str(k), text=c["cmd"], values=(c["wait"] or "—", c["tries"]))

    def _csel(self):
        s = self.ctree.selection()
        return int(s[0]) if s else None

    def _cmd_to_fields(self):
        i, k = self._sel(), self._csel()
        if i is None or k is None:
            return
        c = self.mg.stops[i]["cmds"][k]
        self.c_cmd.set(c["cmd"])
        self.c_wait.set(c["wait"])
        self.c_tries.set(str(c["tries"]))

    def _fields(self):
        cmd = self.c_cmd.get().strip()
        if not cmd:
            return None
        try:
            tries = max(1, min(20, int(self.c_tries.get() or 1)))
        except ValueError:
            tries = 1
        wait = self.c_wait.get().strip()
        if wait and tries == 1:
            tries = 3                           # (a 'wait for' with 1 try is never retried: 3 is the useful default)
        return {"cmd": cmd, "wait": wait, "tries": tries}

    def _cmd_add(self):
        i, c = self._sel(), self._fields()
        if i is None or c is None:
            return
        self.mg.stops[i]["cmds"].append(c)
        self.c_cmd.set(""); self.c_wait.set(""); self.c_tries.set("1")
        self._save(i)

    def _cmd_update(self):
        i, k, c = self._sel(), self._csel(), self._fields()
        if i is None or k is None or c is None:
            return
        self.mg.stops[i]["cmds"][k] = c
        self._save(i)

    def _cmd_remove(self):
        i, k = self._sel(), self._csel()
        if i is None or k is None:
            return
        del self.mg.stops[i]["cmds"][k]
        self._save(i)

    def _cmd_move(self, d):
        i, k = self._sel(), self._csel()
        if i is None or k is None:
            return
        cm = self.mg.stops[i]["cmds"]
        j = k + d
        if 0 <= j < len(cm):
            cm[k], cm[j] = cm[j], cm[k]
            self._save(i)
            self.ctree.selection_set(str(j))

    # ------------------------------------------------------------ run
    def _start(self, first):
        if getattr(self.s.settings, "hands_off", False):
            try:
                self.app._var("hands_off").set(False)
            except Exception:
                pass
            self.s.hands_on("You started a Multi Go to")
        try:
            from . import uilog
            uilog.you(f"started Multi Go to from stop {first + 1}")
        except Exception:
            pass
        why = self.mg.start(first)
        if why:
            from tkinter import messagebox
            messagebox.showinfo("Multi Go to", f"Can't start: {why}", parent=self)
        self.fill()

    def _set_repeat(self):
        self.mg.repeat = bool(self.repeat.get())
        self.mg.save()
        try:
            from . import uilog
            uilog.you(f"set Multi Go to repeat: {self.mg.repeat}")
        except Exception:
            pass
        self.refresh()

    # ------------------------------------------------------------ saved lists
    def _fill_saved(self):
        try:
            self.saved_cb.configure(values=self.mg.saved())
            self.saved_var.set(getattr(self.mg, "name", "") or "")
            self.title("Multi Go to" + (f" — {self.mg.name}" if getattr(self.mg, "name", "") else ""))
        except tk.TclError:
            pass

    def _open_saved(self):
        n = self.saved_var.get().strip()
        if not n:
            return
        if self.mg.running():
            from tkinter import messagebox
            messagebox.showinfo("Multi Go to", "Stop the trip first, then open another list.", parent=self)
            self._fill_saved()
            return
        if self.mg.open_saved(n):
            try:
                from . import uilog
                uilog.you(f"opened Multi Go to list '{n}'")
            except Exception:
                pass
            self.repeat.set(bool(self.mg.repeat))
            self.back_loop.set(bool(self.mg.back_loop))
            self.fill(0 if self.mg.stops else None)
        self._fill_saved()

    def _save_as(self):
        from tkinter import simpledialog, messagebox
        if not self.mg.stops:
            messagebox.showinfo("Multi Go to", "The list is empty — add some stops first.", parent=self)
            return
        n = simpledialog.askstring("Save as", "Name for this list (e.g. Feather quest):",
                                   initialvalue=getattr(self.mg, "name", "") or "", parent=self)
        if not n:
            return
        if self.mg._safe(n) in self.mg.saved() and self.mg._safe(n) != getattr(self.mg, "name", "") and \
                not messagebox.askyesno("Save as", f"'{self.mg._safe(n)}' is already saved. Replace it?", parent=self):
            return
        used = self.mg.save_as(n)
        if not used:
            messagebox.showinfo("Multi Go to", "That name won't do — use letters and numbers.", parent=self)
        else:
            try:
                from . import uilog
                uilog.you(f"saved Multi Go to list as '{used}'")
            except Exception:
                pass
        self._fill_saved()

    def _delete_saved(self):
        from tkinter import messagebox
        n = self.saved_var.get().strip()
        if not n or n not in self.mg.saved():
            return
        if messagebox.askyesno("Delete", f"Delete the saved list '{n}'? (The list on screen stays.)", parent=self):
            self.mg.delete_saved(n)
            self._fill_saved()

    def _new(self):
        if self.mg.running():
            return
        if self.mg.stops and getattr(self.mg, "name", "") == "":
            from tkinter import messagebox
            if not messagebox.askyesno("New list", "Clear the list on screen? It isn't saved under a name.",
                                       parent=self):
                return
        self.mg.stops, self.mg.name = [], ""
        self.mg.save()
        self.fill()
        self._fill_saved()

    def _set_back_loop(self):
        self.mg.back_loop = bool(self.back_loop.get())
        self.mg.save()
        try:
            from . import uilog
            uilog.you(f"set Multi Go to back to loop: {self.mg.back_loop}")
        except Exception:
            pass

    def _start_sel(self):
        i = self._sel()
        self._start(i if i is not None else 0)

    def _stop(self):
        if self.mg.running():
            self.s.bot.stop("Stopped by you")
            self.mg.cancel("Stopped by you")
        self.fill()


def open_window(app):
    w = getattr(app, "_multigoto_win", None)
    try:
        if w is not None and w.winfo_exists():
            w.lift()
            w.fill()
            return w
    except tk.TclError:
        pass
    app._multigoto_win = MultiGotoWin(app)
    return app._multigoto_win
