"""Route preview (0.8.208, Dan): before a Go to, see the way it would take — the rooms it passes, a run of rooms with
the same name shown once — and strike off any you don't like ('avoid Seher' → the way through the Negative Power
Plane; avoid that too → round by Arlysia and across the lake). 'Go this way' walks it; the rooms you struck off
count for that Go to only."""
from __future__ import annotations

import re
import tkinter as tk
from tkinter import ttk

NOTE_KINDS = {"normal": "", "": ""}


def exit_note(ex) -> str:
    """What's odd about this exit, short: a toll, a key, an item, a door, a spell, a teleport, a level gate."""
    kind = getattr(ex, "kind", "") or ""
    if kind in NOTE_KINDS:
        return ""
    t = (getattr(ex, "etype", "") or kind).strip()
    return t[:60]


def summarize(world, start, route) -> list:
    """[(name, [rooms], note)] — the start, then each room the route enters; consecutive rooms of one name are one
    row (their notes joined)."""
    rows = []

    def add(room, note):
        r = world.room(room) if room else None
        name = r.name if r else (f"{room[0]}/{room[1]}" if room else "?")
        if rows and rows[-1][0] == name:
            rows[-1][1].append(room)
            if note:
                rows[-1][2].append(note)
        else:
            rows.append((name, [room], [note] if note else []))
    if start:
        add(tuple(start), "")
    for ex in route or []:
        add(tuple(ex.to), exit_note(ex))
    return [(n, rs, "; ".join(dict.fromkeys(ns))) for n, rs, ns in rows]


def concerns(bot, start, route) -> list:
    """Dan, 2026-12-07: "a little list up top of likely issues with the path" — [(level, text)], level "bad" (red) or
    "warn" (orange), a few short lines, never every room: items/keys it needs (and whether you have them), locked
    doors to pick or bash, tolls, traps, dangerous / risky lairs, monsters that see hidden."""
    w = bot.s.world
    out = []
    try:
        held = bot.held_items()
    except Exception:
        held = None
    need, doors, toll, traps, hidden = {}, 0, 0, [], 0
    rooms = [tuple(start)] if start else []
    for ex in route or []:
        rooms.append(tuple(ex.to))
        try:
            nd = w.exit_need(ex)
        except Exception:
            nd = None
        if nd:
            num, soft = nd
            if num in w.items:
                need.setdefault(num, soft)
                need[num] = need[num] and soft
            elif soft:
                doors += 1                     # a key that isn't a real item: pick or bash only
        elif ex.kind == "door" and re.search(r"picklock|strength", ex.etype or "", re.I):
            doors += 1
        m = w.TOLL_RE.search(ex.etype or "")
        if m:
            toll += int(m.group(1))
        m = w.TRAP_RE.search(ex.etype or "")
        if m:
            traps.append(int(m.group(1)))
        if ex.kind == "hidden":
            hidden += 1
    if need:
        parts = []
        for num, soft in need.items():
            nm = w.item_name(num)
            if held is not None and num in held:
                parts.append(f"{nm} (you have it)")
            else:
                parts.append(f"{nm} ({'not carried — or pick/bash the door' if soft else 'not carried — fetched first'})")
        missing = [n for n in need if not (held and n in held)]
        lvl = "ok" if not missing else "warn" if all(need[n] for n in missing) else "bad"
        out.append((lvl, "Needs: " + ", ".join(parts)))
    if doors:
        out.append(("warn", f"{doors} locked door{'s' if doors != 1 else ''} to pick or bash"))
    if toll:
        out.append(("warn", f"Tolls: {toll:,} copper"))
    if traps:
        out.append(("warn", f"{len(traps)} trap{'s' if len(traps) != 1 else ''} (up to {max(traps)} damage)"))
    if hidden:
        out.append(("warn", f"{hidden} hidden exit{'s' if hidden != 1 else ''} to search for"))
    lim = int(getattr(bot.cfg, "route_danger_pct", 60) or 0)
    risks, seers, seen = [], {}, set()
    for k in rooms:
        if k in seen:
            continue
        seen.add(k)
        try:
            rk = bot.room_risk(k)
        except Exception:
            rk = None
        if rk:
            risks.append(rk)
        try:
            for nm in bot.hidden_seers(k):
                seers[nm] = seers.get(nm, 0) + 1
        except Exception:
            pass
    bad = [r for r in risks if lim and r[0] >= lim]
    if bad:
        worst = max(bad)
        out.append(("bad", f"{len(bad)} dangerous lair{'s' if len(bad) != 1 else ''} — worst {worst[1]} × {worst[2]}, "
                           f"~{min(worst[0], 999)}% of your HP"))
    rsk = [r for r in risks if r not in bad]
    if rsk:
        worst = max(rsk)
        out.append(("warn", f"{len(rsk)} risky lair{'s' if len(rsk) != 1 else ''} — worst {worst[1]} × {worst[2]}, "
                            f"~{worst[0]}% of your HP"))
    if seers:
        top = sorted(seers, key=lambda n: -seers[n])
        out.append(("bad" if bot.combat_mode() == "sneak" else "warn",
                    f"Monsters that see hidden: {', '.join(top[:3])}{f' +{len(top) - 3} more' if len(top) > 3 else ''}"
                    " — sneaking won't get you past them"))
    return out


class RoutePreview(tk.Toplevel):
    def __init__(self, app, target, label="", outside=False):
        super().__init__(app.root)
        self.app, self.s = app, app.s
        self.target = tuple(target)
        # outside: target is a boss's room — the way goes to the room next door (worked out with the route)
        self.inner = tuple(target) if outside else None
        self.avoid = set()
        self.route = None
        self.rows = []
        r = self.s.world.room(self.target)
        self.title(f"Route to {label or (r.name if r else '')} ({self.target[0]}/{self.target[1]})")
        self.geometry("620x520")
        top = ttk.Frame(self, padding=8)
        top.pack(fill="both", expand=True)
        self.note = ttk.Label(top, text="Working out the route…", wraplength=590, justify="left")
        self.note.pack(anchor="w", pady=(0, 6))
        self.cbox = ttk.Frame(top)                 # the short list of concerns (filled in show())
        self.cbox.pack(fill="x", pady=(0, 6))
        cols = ("rooms", "where", "note")
        self.tree = ttk.Treeview(top, columns=cols, show="tree headings", selectmode="extended")
        self.tree.heading("#0", text="Room")
        self.tree.heading("rooms", text="×")
        self.tree.heading("where", text="Map/room")
        self.tree.heading("note", text="On the way in")
        self.tree.column("#0", width=230)
        self.tree.column("rooms", width=36, anchor="e")
        self.tree.column("where", width=80)
        self.tree.column("note", width=240)
        sb = ttk.Scrollbar(top, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        self.tree.bind("<Double-1>", lambda e: self.avoid_selected())
        self.tree.tag_configure("seer", foreground="#ff6b6b")      # monsters here see hidden (Dan: "a comment in red")
        self.tree.tag_configure("danger", foreground="#ff6b6b")    # a lair expected to take ≥ route_danger_pct of HP
        self.tree.tag_configure("risky", foreground="#ffb347")     # ≥ Bot.RISKY_PCT
        b = ttk.Frame(self, padding=(8, 0, 8, 8))
        b.pack(fill="x")
        ttk.Button(b, text="Avoid selected & find another way", command=self.avoid_selected).pack(side="left")
        self.clear_btn = ttk.Button(b, text="Clear avoided", command=self.clear_avoid, state="disabled")
        self.clear_btn.pack(side="left", padx=6)
        ttk.Button(b, text="Close", command=self.destroy).pack(side="right")
        self.go_btn = ttk.Button(b, text="Go this way", style="Accent.TButton", command=self.go, state="disabled")
        self.go_btn.pack(side="right", padx=6)
        self.after(50, self.replan)

    # ------------------------------------------------------------------ planning
    def replan(self):
        from . import bgplan
        bot, w = self.s.bot, self.s.world
        here = self.s.state.room
        if not here:
            self.note.configure(text="Not sure which room you're in yet — look around and try again.")
            return
        if getattr(bot, "_planning", False):
            self.after(500, self.replan)
            return
        self.note.configure(text="Working out the route…")
        self.go_btn.configure(state="disabled")
        avoid = frozenset(self.avoid)

        def fn(_ask):
            old = getattr(w, "user_avoid", None)
            w.user_avoid = avoid or None
            try:
                tgt = self.target
                if self.inner is not None:
                    tgt = bot.outside_of(self.inner)
                    if not tgt:
                        raise ValueError(f"no way into {self.inner[0]}/{self.inner[1]} found")
                return here, tuple(tgt), *preview_route(bot, here, tgt)
            finally:
                w.user_avoid = old

        def done(res, err):
            if not self.winfo_exists():
                return
            if err is not None:
                self.note.configure(text=f"Couldn't work out a route: {err}")
                return
            start, tgt, route, self.keyed = res
            if self.inner is not None:
                self.target, self.inner = tgt, None       # the room outside: Go this way / re-plans walk there
            self.show(start, route)
        bgplan.plan(self.s, fn, done=done, after=self.app.root.after)

    def show(self, start, route):
        self.tree.delete(*self.tree.get_children())
        self.route = route
        n_av = len({self.s.world.room(r).name if self.s.world.room(r) else r for r in self.avoid})
        av = f" Avoiding {n_av} place(s)." if self.avoid else ""
        if route is None:
            why = getattr(self.s.bot, "no_route_msg", "") or "no way found"
            self.note.configure(text=f"No route{' without the rooms you struck off' if self.avoid else ''}: {why}."
                                     f"{av} 'Clear avoided' to start over.")
            self.rows = []
            return
        self.rows = summarize(self.s.world, start, route)
        self._show_concerns(start, route)
        n_seer = n_danger = n_risky = 0
        bot = self.s.bot
        lim = int(getattr(self.s.settings, "route_danger_pct", 60) or 0)
        for i, (name, rooms, note) in enumerate(self.rows):
            k = rooms[0]
            where = f"{k[0]}/{k[1]}" if k else ""
            seers = []
            for r in rooms:
                for nm in self.s.bot.hidden_seers(r) if r else []:
                    if nm not in seers:
                        seers.append(nm)
            tags = ()
            risk = max((rk for rk in (bot.room_risk(r) for r in rooms if r) if rk), default=None)
            if risk:
                pct, n, worst = risk
                bad = bool(lim and pct >= lim)
                n_danger += bad
                n_risky += not bad
                note = ((note + "; ") if note else "") +                     f"{'Dangerous' if bad else 'Risky'}: {n} × {worst}, ~{min(pct, 999)}% of your HP"
                tags = ("danger" if bad else "risky",)
            if seers:
                n_seer += 1
                more = f" +{len(seers) - 3}" if len(seers) > 3 else ""
                note = (note + "; " if note else "") + "Sees hidden: " + ", ".join(seers[:3]) + more
                tags = ("seer",)
            self.tree.insert("", "end", iid=str(i), text=name, values=(len(rooms) if len(rooms) > 1 else "", where,
                                                                        note), tags=tags)
        warn = (" Keys / items for doors on the way get fetched (or the doors picked / bashed) first."
                if getattr(self, "keyed", False) else "")
        self.note.configure(text=f"{len(route)} rooms, {len(self.rows)} places.{warn}{av} Pick a place you'd rather "
                                 "not go through and 'Avoid' it (or double-click) — it finds another way.")
        self.go_btn.configure(state="normal")

    COLOURS = {"bad": "#ff6b6b", "warn": "#ffb347", "ok": "#9aa4b2"}

    def _show_concerns(self, start, route):
        box = getattr(self, "cbox", None)
        if box is None:
            return
        for c in box.winfo_children():
            c.destroy()
        try:
            items = concerns(self.s.bot, start, route)
        except Exception:
            items = []
        self.concern_lines = items
        if not items:
            tk.Label(box, text="✓ Nothing to worry about on this route", foreground="#5cff7a", background="#151a21",
                     anchor="w").pack(fill="x")
            return
        for lvl, txt in items:
            tk.Label(box, text=("⚠ " if lvl != "ok" else "• ") + txt, foreground=self.COLOURS.get(lvl, "#ffb347"),
                     background="#151a21", anchor="w", justify="left", wraplength=590).pack(fill="x")

    # ------------------------------------------------------------------ actions
    def avoid_selected(self):
        sel = [int(i) for i in self.tree.selection() if i.isdigit()]
        sel = [i for i in sel if 0 < i < len(self.rows) - 1] or [i for i in sel if 0 < i < len(self.rows)]
        if not sel:
            self.note.configure(text="Pick a place on the way (not where you're standing or where you're going).")
            return
        for i in sel:
            self.avoid |= {r for r in self.rows[i][1] if r and r != self.target}
        self.clear_btn.configure(state="normal")
        self.replan()

    def clear_avoid(self):
        self.avoid.clear()
        self.clear_btn.configure(state="disabled")
        self.replan()

    def go(self):
        bot = self.s.bot
        bot._trip_avoid = (self.target, frozenset(self.avoid)) if self.avoid else None
        if self.avoid:
            names = sorted({self.s.world.room(r).name for r in self.avoid if self.s.world.room(r)})
            self.s.log("Go to: staying out of " + ", ".join(names[:6]) + (" …" if len(names) > 6 else ""))
        self.destroy()
        self.app.goto_room(self.target)


def preview_route(bot, here, target):
    """(route, keyed) — the way Go to would take. Go to falls back to the 'every key' route (keys / openers fetched,
    doors picked or bashed) when there's no plain way; the preview didn't, so it said 'No route: no way found' for
    Dark-Elf City from the slums with a level-25 party member, while Go walked it (player report, 2026-12-12)."""
    r = bot.plan_route(here, target, None)
    if r is not None or not (bot.cfg.auto_get_items or bot.cfg.bash_key_doors):
        return r, False
    bot._avoid_blocked = None
    k = bot.keyed_route(here, target, None)
    return k, k is not None


def open_preview(app, target, label="", outside=False):
    try:
        return RoutePreview(app, target, label, outside=outside)
    except tk.TclError:
        return None
