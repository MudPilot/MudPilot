"""The tracker panel right of the game text (Dan, 12-24): a boss hunt's lairs ticking off, a quest run's steps. Only
there while a sweep (a boss with several lairs) or a quest run is going; drag its edge to size it, ◂/▸ folds it to a
small button. Width and folded/open are kept in Settings (side_panel_width / side_panel_open)."""
from __future__ import annotations

import time
import tkinter as tk

BG = "#10141a"
FG = "#c9d1dc"
MUTED = "#6f7a8a"
GOOD = "#2fbf71"
NOW = "#e6b450"
BAD = "#d9534f"
HEAD = "#9fc3ff"
MIN_W, MAX_W = 140, 700
STRIP_W = 46
EVERY_MS = 1000


class SidePanel:
    def __init__(self, app, pane: tk.PanedWindow):
        self.app, self.s, self.pane = app, app.s, pane
        self.shown = False                      # in the paned window at all
        self.frame = tk.Frame(pane, background=BG)
        top = tk.Frame(self.frame, background=BG)
        top.pack(fill="x")
        self.btn = tk.Label(top, text="▸", background=BG, foreground=HEAD, cursor="hand2",
                            font=("Segoe UI", 10, "bold"), padx=6)
        self.btn.pack(side="left")
        self.btn.bind("<ButtonRelease-1>", lambda e: self.toggle())
        self.title = tk.Label(top, text="", background=BG, foreground=HEAD, font=("Segoe UI", 9, "bold"), anchor="w")
        self.title.pack(side="left", fill="x", expand=True)
        self.text = tk.Text(self.frame, background=BG, foreground=FG, borderwidth=0, wrap="word", padx=6, pady=2,
                            font=("Segoe UI", 9), state="disabled", width=10, cursor="arrow")
        self.text.pack(fill="both", expand=True)
        for tag, col in (("done", MUTED), ("now", NOW), ("bad", BAD), ("todo", FG), ("head", HEAD), ("good", GOOD)):
            self.text.tag_configure(tag, foreground=col)
        self.text.tag_configure("head", font=("Segoe UI", 9, "bold"), spacing1=4)
        self.text.tag_configure("done", overstrike=True)
        # folded: a narrow strip with a vertical-ish button
        self.strip = tk.Label(self.frame, text="◂", background=BG, foreground=NOW, cursor="hand2",
                              font=("Segoe UI", 10, "bold"), justify="center", anchor="n", pady=6)
        self.strip.bind("<ButtonRelease-1>", lambda e: self.toggle())
        pane.bind("<ButtonRelease-1>", self._sash_moved, add="+")
        self._last = None
        self.app.root.after(EVERY_MS, self._tick)

    # ------------------------------------------------------------ layout
    @property
    def open_(self) -> bool:
        return bool(getattr(self.s.settings, "side_panel_open", True))

    def _width(self) -> int:
        w = int(getattr(self.s.settings, "side_panel_width", 260) or 260)
        return max(MIN_W, min(MAX_W, w))

    def toggle(self):
        st = self.s.settings
        st.side_panel_open = not self.open_
        try:
            st.save()
        except Exception:
            pass
        try:
            self.app.add_log(f"You: tracker panel {'opened' if st.side_panel_open else 'folded'}")
        except Exception:
            pass
        self._layout()
        self._last = None

    def _layout(self):
        if not self.shown:
            return
        if self.open_:
            self.strip.pack_forget()
            self.btn.master.pack(fill="x")
            self.text.pack(fill="both", expand=True)
            self.pane.paneconfigure(self.frame, minsize=MIN_W, width=self._width())
        else:
            self.btn.master.pack_forget()
            self.text.pack_forget()
            self.strip.pack(fill="both", expand=True)
            self.pane.paneconfigure(self.frame, minsize=STRIP_W, width=STRIP_W)
        self._place_sash()

    def _place_sash(self):
        try:
            self.pane.update_idletasks()
            total = self.pane.winfo_width()
            want = self._width() if self.open_ else STRIP_W
            if total > want + 100:
                self.pane.sash_place(0, total - want, 0)
        except Exception:
            pass

    def _sash_moved(self, _e=None):
        if not self.shown or not self.open_:
            return
        try:
            w = self.frame.winfo_width()
        except Exception:
            return
        if MIN_W <= w <= MAX_W and abs(w - self._width()) > 4:
            self.s.settings.side_panel_width = int(w)
            try:
                self.s.settings.save()
            except Exception:
                pass

    def _show(self, on: bool):
        if on == self.shown:
            return
        self.shown = on
        if on:
            self.pane.add(self.frame, minsize=MIN_W, width=self._width(), stretch="never")
            self._layout()
        else:
            self.pane.forget(self.frame)

    # ------------------------------------------------------------ content
    def _tick(self):
        try:
            self.refresh()
        except Exception:
            pass
        try:
            self.app.root.after(EVERY_MS, self._tick)
        except Exception:
            pass

    def lines(self):
        """[(text, tag)] for what's going on, and the short title for the folded button. [] = nothing to track."""
        out, short = [], []
        bh = getattr(self.s, "bosshunt", None)
        a = getattr(bh, "active", None) if bh else None
        if a and a.get("lairs", 0) > 1:
            order = a.get("order") or []
            skipped = {tuple(x) for x in a.get("skipped") or []}
            left = {tuple(x) for x in a.get("sweep") or []}
            cur = tuple(a["room"]) if a.get("room") else None
            done = sum(1 for k in order if tuple(k) not in left and tuple(k) != cur and tuple(k) not in skipped)
            out.append((f"HUNTING {a['name']}  {done}/{a['lairs']}\n", "head"))
            short.append(f"{done}/{a['lairs']}")
            w = self.s.world
            for k in order:
                k = tuple(k)
                r = w.room(k) if w else None
                nm = f"{k[0]}/{k[1]} {r.name if r else ''}".strip()
                if a.get("killed") and k == cur:
                    out.append((f"★ {nm} — killed\n", "good"))
                elif k == cur:
                    out.append((f"› {nm}\n", "now"))
                elif k in skipped:
                    out.append((f"✗ {nm} (can't get there)\n", "bad"))
                elif k in left:
                    out.append((f"· {nm}\n", "todo"))
                else:
                    out.append((f"✓ {nm}\n", "done"))
        qr = getattr(self.s, "questrun", None)
        r = getattr(qr, "run", None) if qr else None
        qf = getattr(getattr(self.s, "partysync", None), "quest_from", None)
        if not r and qf and time.time() - qf.get("t", 0) < 4 * 3600 and qr:
            # a member: the leader's run, as its party sync tells us (Dan, 12-24: the panel on every MudPilot)
            r = {"ab": qf["ab"], "party": True, "phase": f"{qf['by']}'s run", "who": [],
                 "step": {"from": qf["from"], "to": qf["to"]}, "low": qf["from"], "stop_before": qf.get("stop")}
        if r:
            ab = r["ab"]
            try:
                fl = qr.flags(ab)
            except Exception:
                fl = {}
            vals = [v for v in fl.values() if v is not None]
            low = r["low"] if "low" in r else (min(vals) if vals else 0)
            steps, seen = [], set()
            for x in qr.steps(ab):
                if (x["from"], x["to"]) in seen:
                    continue
                seen.add((x["from"], x["to"]))
                steps.append(x)
            cur = r.get("step") or {}
            # (Dan 12-25: "the quest tracker should stop where I told it to stop so I can see what's left") the steps
            # up to the one marked 'stop here' — not the whole quest
            sb = r.get("stop_before")
            stop_x, after = None, 0
            if sb:
                stop_x = next((x for x in steps if (x["from"], x["to"]) == tuple(sb)), None)
                cut = [x for x in steps if x["from"] >= sb[0]]
                after = len(cut)
                steps = [x for x in steps if x["from"] < sb[0]]
            ndone = sum(1 for x in steps if x["to"] <= low)
            out.append((f"QUEST {qr.qname(ab)}  {ndone}/{len(steps)}\n", "head"))
            short.append(f"Q {ndone}/{len(steps)}")
            for x in steps:
                how = x.get("cmd") or x["how"]
                if x.get("kill"):
                    how = x["how"]
                wh = x.get("where")
                txt = f"{how}" + (f"  ({wh[0]}/{wh[1]})" if wh else "")
                if (x["from"], x["to"]) == (cur.get("from"), cur.get("to")):
                    out.append((f"› {txt}\n", "now"))
                    ph = r.get("phase") or ""
                    who = ", ".join(r.get("who") or [])
                    out.append((f"    {ph}" + (f" — for {who}" if who and r.get("party") else "") + "\n", "todo"))
                elif x["to"] <= low:
                    out.append((f"✓ {txt}\n", "done"))
                else:
                    out.append((f"· {txt}\n", "todo"))
            if sb:
                what = (stop_x.get("cmd") or stop_x["how"]) if stop_x else f"step {sb[0]} → {sb[1]}"
                out.append((f"■ stops here, before: {what}" + (f"  ({after - 1} more after it)" if after > 1 else "")
                            + "\n", "head"))
            st_ = (getattr(self.s.bot, "status", "") or "")
            if st_:
                out.append((f"\n{st_[:160]}\n", "todo"))
        return out, " · ".join(short)

    def refresh(self):
        out, short = self.lines()
        self._show(bool(out))
        if not out:
            self._last = None
            return
        key = (tuple(out), self.open_)
        if key == self._last:
            return
        self._last = key
        self.strip.configure(text="◂\n\n" + short.replace(" · ", "\n\n"))
        self.title.configure(text="Tracker")
        if not self.open_:
            return
        y = self.text.yview()[0]
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        for t, tag in out:
            self.text.insert("end", t, tag)
        self.text.configure(state="disabled")
        self.text.yview_moveto(y)
