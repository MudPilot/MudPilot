"""Exp. Graph (Dan, 2026-12-10: "An exp graph would be cool... Maybe just an extra button to click to pull it up in
session statistics"). Modelled on another client's Exp. Graph: exp/hour over time as a filled blue area on black,
rolling-average trend lines on top (120 min cyan, 60 yellow, 30 green, 15 orange, 5 red; 12h / 8h / 4h too), a
legend top right, Graph / Trends / Clear menus.

The history outlives restarts: once a minute while you're in the game a sample (time, exp gained so far — a running
total of our own, carried across restarts and 'Reset session stats') goes into data\\expgraph.json (written
atomically, every couple of minutes and when MudPilot closes; capped at 8 days / 12,000 samples). Time with no
samples (MudPilot closed, disconnected, at the BBS menu) is a gap, never a made-up rate: two samples more than
GAP_SECS apart don't count as time played. The window's own choices (history span, trends ticked, EMA, line
thickness) live in the same file.
"""
from __future__ import annotations

import bisect
import json
import math
import os
import time
import tkinter as tk
from tkinter import ttk, messagebox

from . import config

SAMPLE_SECS = 60          # one sample a minute
GAP_SECS = 200            # samples further apart than this = offline in between (a gap on the graph)
MAX_SAMPLES = 12000       # 7 days at a sample a minute is 10,080
MAX_AGE = 8 * 86400
SAVE_EVERY = 120
REDRAW_MS = 30000

# (key, legend label, minutes, colour)
TRENDS = (("12h", "12 hours", 720, "#ff5cf0"), ("8h", "8 hours", 480, "#b08cff"), ("4h", "4 hours", 240, "#f2f2f2"),
          ("120", "120 min", 120, "#00e5ff"), ("60", "60 min", 60, "#ffe600"), ("30", "30 min", 30, "#39e639"),
          ("15", "15 min", 15, "#ff9a1a"), ("5", "5 min", 5, "#ff3030"))
HISTORY = (("4h", 4), ("12h", 12), ("24h", 24), ("48h", 48), ("7 days", 168))
DEFAULT_VIEW = {"hours": 4, "trends": ["120", "60", "30", "15", "5"], "fit_trends": False, "ema": False, "thick": 2}

MIN_PLOT_W = 300          # narrower than this (plot pixels): show less history at this scale, don't squash it

AREA_FILL, AREA_LINE = "#1747a6", "#3d7bff"
PLOT_BG, PLOT_GRID, PLOT_TEXT = "#000000", "#1c2430", "#9aa4b5"


def path() -> str:
    return os.path.join(config.DATA_DIR, "expgraph.json")


# ----------------------------------------------------------------- stored history
class History:
    def __init__(self, file: str | None = None):
        self.file = file or path()
        self.samples: list = []          # [[t, cumulative exp], ...] oldest first
        self.view = dict(DEFAULT_VIEW, trends=list(DEFAULT_VIEW["trends"]))
        self.dirty = False
        self.saved_at = time.time()
        self.load()

    def load(self):
        try:
            with open(self.file, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            return
        if not isinstance(d, dict):
            return
        smp = []
        for x in d.get("samples") or []:
            try:
                t, e = float(x[0]), int(x[1])
            except (TypeError, ValueError, IndexError):
                continue
            if not smp or t > smp[-1][0]:
                smp.append([t, max(e, smp[-1][1] if smp else e)])
        self.samples = smp
        v = d.get("view")
        if isinstance(v, dict):
            for k, dv in DEFAULT_VIEW.items():
                if k in v and isinstance(v[k], type(dv)):
                    self.view[k] = v[k]
            self.view["trends"] = [k for k in self.view["trends"] if any(k == t[0] for t in TRENDS)]
            self.view["thick"] = min(3, max(1, int(self.view["thick"])))
            if self.view["hours"] not in [h for _l, h in HISTORY]:
                self.view["hours"] = DEFAULT_VIEW["hours"]
        self.trim()

    def save(self):
        self.saved_at = time.time()
        tmp = self.file + ".tmp"
        try:
            os.makedirs(os.path.dirname(self.file) or ".", exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"v": 1, "view": self.view, "samples": [[round(t), e] for t, e in self.samples]}, f,
                          separators=(",", ":"))
            os.replace(tmp, self.file)
            self.dirty = False
        except OSError:
            pass

    def maybe_save(self, now=None):
        if self.dirty and (now or time.time()) - self.saved_at >= SAVE_EVERY:
            self.save()

    def last_exp(self) -> int:
        return self.samples[-1][1] if self.samples else 0

    def add(self, t: float, cum: int):
        if self.samples and t <= self.samples[-1][0]:
            return
        self.samples.append([t, int(cum)])
        self.dirty = True
        self.trim(t)

    def trim(self, now=None):
        now = now or time.time()
        cut = now - MAX_AGE
        i = 0
        while i < len(self.samples) and self.samples[i][0] < cut:
            i += 1
        if i:
            del self.samples[:i]
        if len(self.samples) > MAX_SAMPLES:
            del self.samples[:len(self.samples) - MAX_SAMPLES]

    def clear(self):
        self.samples = []
        self.dirty = True
        self.save()


# ----------------------------------------------------------------- the maths
class Series:
    """Samples → time actually played. Each pair of samples no more than `gap` s apart is an interval of play holding
    the exp gained across it; anything further apart is offline and counts for nothing (no rate, no time)."""

    def __init__(self, samples, gap: float = GAP_SECS):
        self.starts, self.ends, self.exp = [], [], []
        for (t0, e0), (t1, e1) in zip(samples, samples[1:]):
            if 0 < t1 - t0 <= gap:
                self.starts.append(t0)
                self.ends.append(t1)
                self.exp.append(max(0, e1 - e0))
        self.pe, self.pd = [0.0], [0.0]
        for s, e, x in zip(self.starts, self.ends, self.exp):
            self.pe.append(self.pe[-1] + x)
            self.pd.append(self.pd[-1] + (e - s))

    def __bool__(self):
        return bool(self.ends)

    def at(self, t: float):
        """(exp, seconds played) from the start up to time t (an interval cut by t counts pro rata)."""
        i = bisect.bisect_right(self.ends, t)
        e, d = self.pe[i], self.pd[i]
        if i < len(self.starts) and self.starts[i] < t:
            s0, s1 = self.starts[i], self.ends[i]
            f = (t - s0) / (s1 - s0)
            e += self.exp[i] * f
            d += (s1 - s0) * f
        return e, d

    def online(self, t0: float, t1: float) -> float:
        return self.at(t1)[1] - self.at(t0)[1]

    def rate(self, t0: float, t1: float, min_online: float = 60.0):
        """Exp per hour of play between t0 and t1, or None if hardly any of it was played."""
        e0, d0 = self.at(t0)
        e1, d1 = self.at(t1)
        d = d1 - d0
        if d < max(min_online, 1e-6):
            return None
        return (e1 - e0) / d * 3600

    def buckets(self, t0: float, t1: float, n: int):
        """[(bucket end, exp/hr or None)] — None = (mostly) offline in that bucket: drawn as a gap."""
        n = max(1, int(n))
        w = (t1 - t0) / n
        out = []
        for i in range(n):
            a, b = t0 + i * w, t0 + (i + 1) * w
            out.append((b, self.rate(a, b, min_online=w * 0.25)))
        return out

    def rolling(self, times, window_secs: float):
        """Plain rolling average: exp/hr over the last `window_secs` of time (only the played part counts)."""
        mo = min(60.0, window_secs * 0.25)
        return [self.rate(t - window_secs, t, min_online=mo) for t in times]

    def ema(self, times, window_secs: float):
        """'Smooth trend lines (EMA)': an exponential average of the rate with a time constant of the window, taken
        over played time only (offline doesn't decay it), bias-corrected so the start isn't pulled towards 0."""
        num, wsum, j = 0.0, 0.0, 0
        n = len(self.ends)
        order = sorted(range(len(times)), key=lambda k: times[k])
        res = [None] * len(times)
        for k in order:
            t = times[k]
            while j < n and self.ends[j] <= t:
                d = self.ends[j] - self.starts[j]
                r = self.exp[j] / d * 3600
                a = 1 - math.exp(-d / max(window_secs, 1.0))
                num = num * (1 - a) + a * r
                wsum = wsum * (1 - a) + a
                j += 1
            res[k] = num / wsum if wsum > 0 else None
        return res


def nice_ticks(t0: float, t1: float, max_ticks: int = 8):
    """Clock-time ticks for the x axis: [(t, label)]."""
    span = max(t1 - t0, 60)
    steps = (300, 600, 900, 1800, 3600, 7200, 10800, 21600, 43200, 86400)
    step = next((s for s in steps if span / s <= max_ticks), 86400)
    off = time.localtime(t0).tm_gmtoff or 0           # local time, so the ticks sit on the hour
    first = math.ceil((t0 + off) / step) * step - off
    fmt = "%a %H:%M" if step >= 21600 or span > 86400 else "%H:%M"
    out, t = [], first
    while t <= t1:
        out.append((t, time.strftime(fmt, time.localtime(t))))
        t += step
    return out


def fmt_k(rate) -> str:
    return f"{rate / 1000:,.0f}k/hr" if rate is not None else "—"


# ----------------------------------------------------------------- recording
class Recorder:
    """Takes a sample once a minute while the session is in the game. Exp comes from state.exp_gained; the stored
    figure is our own running total, so restarts and 'Reset session stats' just carry on from where it was."""

    def __init__(self, hist: History):
        self.h = hist
        self._sess = None
        self._base = 0               # exp_gained already counted into the history
        self._last = 0.0

    def tick(self, session, now=None, force=False):
        now = now or time.time()
        if session is not self._sess:
            self._sess, self._base = session, 0          # (a new session's exp_gained starts at 0)
        st = getattr(session, "state", None)
        gained = int(getattr(st, "exp_gained", 0) or 0)
        if gained < self._base:
            self._base = 0                                # stats were reset: it all counts again
        live = bool(getattr(getattr(session, "telnet", None), "connected", False)) and \
            bool(getattr(session, "_entered", False))
        if live and (force or now - self._last >= SAMPLE_SECS):
            self._last = now
            self.h.add(now, self.h.last_exp() + max(0, gained - self._base))
            self._base = gained
        self.h.maybe_save(now)


def install(app):
    """Start recording for this app (once). Called when the Session statistics pane is built at start-up, so the
    history fills whether or not the graph is open. → the Recorder."""
    rec = getattr(app, "_expgraph", None)
    if rec is not None:
        return rec
    rec = app._expgraph = Recorder(History())
    root = getattr(app, "root", None)
    if root is None:
        return rec

    def loop():
        try:
            rec.tick(app.s)
        except Exception:
            pass
        try:
            root.after(15000, loop)
        except Exception:
            pass

    def closing(e):
        if e.widget is root:
            try:
                rec.tick(app.s, force=True)
                rec.h.save()
            except Exception:
                pass
    try:
        root.bind("<Destroy>", closing, add="+")
        root.after(15000, loop)
    except Exception:
        pass
    return rec


# ----------------------------------------------------------------- the window
def open_window(app):
    from .windows import popout
    w = popout(app, "Exp. Graph", lambda w: ExpGraphPane(w, app), "900x460", key="Exp graph")
    tied = getattr(app, "_tied_windows", None)
    if tied and w in tied:
        tied.remove(w)               # (our own title: "Exp. Graph — Miserable (Mage)")
    _set_title(app, w)
    return w


def _who(app):
    s = app.s
    cfg = s.settings
    name = getattr(cfg, "my_name", "") or getattr(cfg, "profile", "") or "MudPilot"
    cls = getattr(s.state, "char_class", "") or getattr(cfg, "char_class", "") or ""
    return name, cls


def _set_title(app, w):
    name, cls = _who(app)
    t = f"Exp. Graph — {name}" + (f" ({cls})" if cls else "")
    try:
        if w.title() != t:
            w.title(t)
    except Exception:
        pass


class ExpGraphPane(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=0)
        self.app = app
        self.rec = install(app)
        self.h = self.rec.h
        from .windows import PANEL, TEXT
        bar = tk.Frame(self, background=PANEL)
        bar.pack(fill="x")
        mb_opts = dict(background=PANEL, foreground=TEXT, activebackground="#24303d", activeforeground=TEXT,
                       relief="flat", borderwidth=0, padx=10, pady=3, font=("Segoe UI", 9))
        # Graph
        self.v_hours = tk.IntVar(value=self.h.view["hours"])
        g = tk.Menubutton(bar, text="Graph", **mb_opts)
        gm = tk.Menu(g, tearoff=0)
        hm = tk.Menu(gm, tearoff=0)
        for label, hrs in HISTORY:
            hm.add_radiobutton(label=label, value=hrs, variable=self.v_hours, command=self._changed)
        gm.add_cascade(label="History", menu=hm)
        g.configure(menu=gm)
        g.pack(side="left")
        # Trends
        t = tk.Menubutton(bar, text="Trends", **mb_opts)
        tm = tk.Menu(t, tearoff=0)
        self.v_tr = {}
        for key, label, _m, _c in TRENDS:
            v = self.v_tr[key] = tk.BooleanVar(value=key in self.h.view["trends"])
            tm.add_checkbutton(label=label, variable=v, command=self._changed)
        tm.add_separator()
        self.v_fit = tk.BooleanVar(value=self.h.view["fit_trends"])
        tm.add_checkbutton(label="Scale axis to trend lines", variable=self.v_fit, command=self._changed)
        self.v_ema = tk.BooleanVar(value=self.h.view["ema"])
        tm.add_checkbutton(label="Smooth trend lines (EMA)", variable=self.v_ema, command=self._changed)
        thm = tk.Menu(tm, tearoff=0)
        self.v_thick = tk.IntVar(value=self.h.view["thick"])
        for n in (1, 2, 3):
            thm.add_radiobutton(label=str(n), value=n, variable=self.v_thick, command=self._changed)
        tm.add_cascade(label="Thickness", menu=thm)
        t.configure(menu=tm)
        t.pack(side="left")
        tk.Button(bar, text="Clear", command=self.clear, **mb_opts).pack(side="left")
        self.c = tk.Canvas(self, background=PLOT_BG, highlightthickness=0)
        self.c.pack(fill="both", expand=True)
        self._resize_after = None
        self._tick_after = None
        self.c.bind("<Configure>", self._on_resize)
        self._hover_x = None
        self.c.bind("<Motion>", self._on_motion)
        self.c.bind("<Leave>", self._on_leave)
        self.refresh()

    # -- menus
    def _changed(self):
        v = self.h.view
        v["hours"] = int(self.v_hours.get())
        v["trends"] = [k for k, *_r in TRENDS if self.v_tr[k].get()]
        v["fit_trends"] = bool(self.v_fit.get())
        v["ema"] = bool(self.v_ema.get())
        v["thick"] = int(self.v_thick.get())
        self.h.save()
        self.draw()

    def clear(self):
        if not messagebox.askyesno("Clear exp graph", "Are you sure? This wipes the whole exp history.",
                                   parent=self.winfo_toplevel()):
            return
        self.h.clear()
        self.draw()

    # -- hover: the legend shows the trend figures at the time under the mouse, with its time stamp
    def _on_motion(self, e):
        self._hover_x = e.x
        self.draw_legend()

    def _on_leave(self, _e=None):
        self._hover_x = None
        self.draw_legend()

    # -- drawing
    def _on_resize(self, _e=None):
        if self._resize_after:
            self.after_cancel(self._resize_after)
        self._resize_after = self.after(150, self.draw)

    def refresh(self):
        if self._tick_after:
            self.after_cancel(self._tick_after)
            self._tick_after = None
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        try:
            self.rec.tick(self.app.s)
        except Exception:
            pass
        top = self.winfo_toplevel()
        if top is not getattr(self.app, "root", None):
            _set_title(self.app, top)
        self.draw()
        self._tick_after = self.after(REDRAW_MS, self.refresh)

    def model(self, W, H, now=None):
        """Everything the plot needs, worked out apart from the canvas (the test checks it)."""
        now = now or time.time()
        v = self.h.view
        pad_l, pad_r, pad_t, pad_b = 56, 14, 12, 26
        pw = max(10, W - pad_l - pad_r)
        full = v["hours"] * 3600
        # (eelman, 12-11: a narrow window cuts the history short instead of scaling it down to mush)
        shown = full if pw >= MIN_PLOT_W else max(SAMPLE_SECS * 5, full * pw / MIN_PLOT_W)
        t1, t0 = now, now - shown
        ser = Series(self.h.samples)
        span = t1 - t0
        n = max(1, min(int(pw / 2), int(span / SAMPLE_SECS)))
        bk = ser.buckets(t0, t1, n)
        times = [b for b, _r in bk]
        online = [r is not None for _b, r in bk]
        lines = []
        for key, label, mins, colour in TRENDS:
            if key not in v["trends"]:
                continue
            vals = ser.ema(times, mins * 60) if v["ema"] else ser.rolling(times, mins * 60)
            vals = [x if ok else None for x, ok in zip(vals, online)]
            last = next((x for x in reversed(vals) if x is not None), None)
            lines.append((key, label, colour, vals, last))
        tv = [x for *_a, vals, _l in lines for x in vals if x is not None]
        av = [r for _b, r in bk if r is not None]
        top = max(tv) if (v["fit_trends"] and tv) else max(av + tv) if (av or tv) else 0
        ymax = max(1000.0, top * 1.08)
        return {"t0": t0, "t1": t1, "pad": (pad_l, pad_r, pad_t, pad_b), "buckets": bk, "lines": lines,
                "ymax": ymax, "has_data": bool(av), "cut": shown < full, "hours": v["hours"]}

    @staticmethod
    def index_at(m, x, W):
        """The bucket under canvas x (None off the plot)."""
        pad_l, pad_r = m["pad"][0], m["pad"][1]
        x0, x1 = pad_l, W - pad_r
        if not m["buckets"] or x < x0 or x > x1:
            return None
        n = len(m["buckets"])
        return min(n - 1, max(0, int((x - x0) / (x1 - x0) * n)))

    def draw(self):
        self._resize_after = None
        c = self.c
        try:
            c.delete("all")
            W, H = c.winfo_width(), c.winfo_height()
        except tk.TclError:
            return
        if W < 80 or H < 60:
            return
        m = self.model(W, H)
        self._last_model = m
        pad_l, pad_r, pad_t, pad_b = m["pad"]
        t0, t1, ymax = m["t0"], m["t1"], m["ymax"]
        x0, x1, y0, y1 = pad_l, W - pad_r, pad_t, H - pad_b
        font = ("Segoe UI", 8)

        def X(t):
            return x0 + (x1 - x0) * (t - t0) / (t1 - t0)

        def Y(r):
            return y1 - (y1 - y0) * min(max(r, 0), ymax) / ymax

        # grid: y in k/hr (1210, 968, 726…), x in clock times
        for i in range(6):
            val = ymax * (5 - i) / 5
            gy = Y(val)
            c.create_line(x0, gy, x1, gy, fill=PLOT_GRID)
            c.create_text(x0 - 6, gy, anchor="e", fill=PLOT_TEXT, font=font, text=f"{val / 1000:,.0f}")
        c.create_text(4, y0 - 2, anchor="nw", fill=PLOT_TEXT, font=font, text="k/hr")
        for t, label in nice_ticks(t0, t1, max(2, int((x1 - x0) / 90))):
            gx = X(t)
            c.create_line(gx, y0, gx, y1, fill=PLOT_GRID)
            c.create_text(gx, y1 + 11, fill=PLOT_TEXT, font=font, text=label)
        c.create_line(x0, y1, x1, y1, fill="#3a4556")
        # exp/hour: filled blue area, one polygon per run of played buckets (offline = a gap)
        bk = m["buckets"]
        w = (t1 - t0) / max(1, len(bk))
        run = []

        def flush():
            if not run:
                return
            pts = [X(run[0][0] - w), y1]
            for b, r in run:
                pts += [X(b - w), Y(r), X(b), Y(r)]
            pts += [X(run[-1][0]), y1]
            c.create_polygon(*pts, fill=AREA_FILL, outline=AREA_LINE)
            run.clear()
        for b, r in bk:
            if r is None:
                flush()
            else:
                run.append((b, r))
        flush()
        # trend lines
        th = int(self.h.view["thick"])
        for _k, _label, colour, vals, _last in m["lines"]:
            seg = []
            for (b, _r), val in zip(bk, vals):
                if val is None:
                    if len(seg) >= 4:
                        c.create_line(*seg, fill=colour, width=th)
                    seg = []
                    continue
                seg += [X(b), Y(val)]
            if len(seg) >= 4:
                c.create_line(*seg, fill=colour, width=th)
        if m["cut"]:
            hrs = (t1 - t0) / 3600
            c.create_text(x0 + 4, y0 + 2, anchor="nw", fill=PLOT_TEXT, font=font,
                          text=f"last {hrs:.1f}h of {m['hours']}h — widen to see more")
        self.draw_legend()
        if not m["has_data"]:
            c.create_text((x0 + x1) / 2, (y0 + y1) / 2, fill=PLOT_TEXT, font=("Segoe UI", 10),
                          text="No exp history for this span yet — it builds up while you play (a sample a minute).")

    def draw_legend(self):
        """Legend top right: the latest trend figures, or — with the mouse over the plot — the figures at that moment
        (time stamp on top) and a cursor line there."""
        c = self.c
        m = getattr(self, "_last_model", None)
        try:
            c.delete("legend")
            W = c.winfo_width()
        except tk.TclError:
            return
        if not m:
            return
        pad_l, pad_r, pad_t, pad_b = m["pad"]
        x1, y0, y1 = W - pad_r, pad_t, c.winfo_height() - pad_b
        i = self.index_at(m, self._hover_x, W) if self._hover_x is not None else None
        items, head = [], None
        if i is None:
            items = [(f"{label}: {fmt_k(last)}", colour) for _k, label, colour, _v, last in m["lines"]
                     if last is not None]
        else:
            b, r = m["buckets"][i]
            w = (m["t1"] - m["t0"]) / max(1, len(m["buckets"]))
            fmt = "%a %H:%M" if m["t1"] - m["t0"] > 86400 or time.localtime(b).tm_yday != time.localtime().tm_yday \
                else "%H:%M"
            head = time.strftime(fmt, time.localtime(b))
            items = [(f"Exp/hr: {fmt_k(r)}", AREA_LINE)]
            items += [(f"{label}: {fmt_k(vals[i])}", colour) for _k, label, colour, vals, _l in m["lines"]]
            gx = pad_l + (x1 - pad_l) * (b - w / 2 - m["t0"]) / (m["t1"] - m["t0"])
            c.create_line(gx, y0, gx, y1, fill="#6c7a8f", dash=(2, 3), tags="legend")
        if not items:
            return
        rows = ([(head, "#ffffff")] if head else []) + items
        lw = 8 + max(len(s) for s, _c in rows) * 6.3
        lx, ly = x1 - lw - 6, y0 + 6
        if i is not None and self._hover_x >= lx - 12:
            lx = pad_l + 6                                  # (don't sit on the spot being pointed at)
        c.create_rectangle(lx, ly, lx + lw, ly + 6 + 15 * len(rows), fill="#05070a", outline="#2a3340", tags="legend")
        for k, (s, colour) in enumerate(rows):
            c.create_text(lx + 6, ly + 11 + 15 * k, anchor="w", fill=colour, tags="legend",
                          font=("Segoe UI", 9, "bold") if head and k == 0 else ("Segoe UI", 9), text=s)
