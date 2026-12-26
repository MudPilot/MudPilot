"""More windows from pMUD: Combat summary, Item history (with stashed coins), Quest guide."""
from __future__ import annotations

import time
import re
import tkinter as tk
from tkinter import ttk

from .windows import BG, PANEL, TEXT, MUTED, ACCENT, GRID, AMBER


def _tree(parent, cols, widths, height=10):
    f = ttk.Frame(parent)
    t = ttk.Treeview(f, columns=cols, show="headings", height=height)
    for c, w in zip(cols, widths):
        t.heading(c, text=c)
        t.column(c, width=w, anchor="w", stretch=c == cols[0])
    sb = ttk.Scrollbar(f, orient="vertical", command=t.yview)
    t.configure(yscrollcommand=sb.set)
    t.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")
    return f, t


def _pct(a, b):
    return f"{100 * a / b:.0f}%" if b else "—"


def _avg(total, n):
    return f"{total / n:.0f}" if n else "—"


class CombatSummaryPane(ttk.Frame):
    """Window → Combat summary: is the nuke landing, how much are we taking, per monster and per spell."""
    def __init__(self, master, app):
        super().__init__(master, padding=10)
        self.app, self.s = app, app.s
        top = ttk.Frame(self)
        top.pack(fill="x")
        self.head = ttk.Label(top, text="", style="Muted.TLabel")
        self.head.pack(side="left")
        ttk.Button(top, text="Reset", command=self._reset).pack(side="right")
        ttk.Label(self, text="Your attacks, by monster").pack(anchor="w", pady=(8, 2))
        f1, self.mt = _tree(self, ("Monster", "Kills", "Hit %", "Hits", "Miss", "Crit", "BS", "Avg hit", "Min–max",
                                   "Per round", "Spell dmg"),
                            (170, 50, 55, 50, 50, 45, 40, 65, 80, 75, 75), height=8)
        f1.pack(fill="both", expand=True)
        ttk.Label(self, text="What they did to you").pack(anchor="w", pady=(8, 2))
        f2, self.tt = _tree(self, ("Monster", "Hits", "Misses", "Avoided %", "Avg dmg", "Max", "Total"),
                            (170, 60, 60, 80, 70, 60, 70), height=6)
        f2.pack(fill="both", expand=True)
        row = ttk.Frame(self)
        row.pack(fill="both", expand=True, pady=(8, 0))
        left = ttk.Frame(row)
        left.pack(side="left", fill="both", expand=True)
        ttk.Label(left, text="Spells").pack(anchor="w", pady=(0, 2))
        f3, self.st = _tree(left, ("Spell", "Casts", "Hits", "Hit %", "Avg", "Min–max"),
                            (160, 50, 50, 55, 55, 80), height=6)
        f3.pack(fill="both", expand=True)
        right = ttk.Frame(row)
        right.pack(side="left", fill="both", expand=True, padx=(10, 0))
        ttk.Label(right, text="Last 10 rounds").pack(anchor="w", pady=(0, 2))
        f4, self.rt = _tree(right, ("When", "Monster", "Done", "Taken", "HP"), (70, 130, 55, 55, 90), height=6)
        f4.pack(fill="both", expand=True)
        self.refresh()

    def _reset(self):
        self.s.combatlog.reset()
        self.refresh(once=True)

    def refresh(self, once=False):
        if not self.winfo_exists():
            return
        cl = self.s.combatlog
        mins = max(1, (time.time() - cl.reset_t) / 60)
        self.head.configure(text=f"This session (since {time.strftime('%H:%M', time.localtime(cl.reset_t))}, "
                                 f"{mins:.0f} min)")
        for t in (self.mt, self.tt, self.st, self.rt):
            t.delete(*t.get_children())
        for name, m in sorted(cl.mobs.items(), key=lambda kv: -(kv[1]["dmg"] + kv[1]["spell_dmg"])):
            swings = m["hits"] + m["misses"]
            if swings or m["spell_hits"] or m["kills"]:
                self.mt.insert("", "end", values=(
                    name, m["kills"], _pct(m["hits"], swings), m["hits"], m["misses"], m["crits"], m["bs"],
                    _avg(m["dmg"], m["hits"]), f"{m['min'] or 0}–{m['max']}" if m["hits"] else "—",
                    _avg(m["round_dmg"], m["rounds"]), m["spell_dmg"] or ""))
            att = m["taken_hits"] + m["taken_miss"]
            if att:
                self.tt.insert("", "end", values=(name, m["taken_hits"], m["taken_miss"],
                                                  _pct(m["taken_miss"], att), _avg(m["taken"], m["taken_hits"]),
                                                  m["taken_max"], m["taken"]))
        for name, d in sorted(cl.spells.items(), key=lambda kv: -kv[1]["dmg"]):
            if d["casts"] or d["hits"]:
                casts = max(d["casts"], d["hits"])
                self.st.insert("", "end", values=(name, casts, d["hits"], _pct(d["hits"], casts),
                                                  _avg(d["dmg"], d["hits"]),
                                                  f"{d['min'] or 0}–{d['max']}" if d["hits"] else "—"))
        for r in reversed(list(cl.rounds)):
            self.rt.insert("", "end", values=(time.strftime("%H:%M:%S", time.localtime(r["t"])), r.get("mon") or "",
                                              r["done"], r["taken"], f"{r['hp0']}→{r['hp1']}"))
        if not once:
            self.after(2000, self.refresh)


class ItemHistoryPane(ttk.Frame):
    """Window → Item history: every item picked up, dropped, sold, given or stashed — when and where."""
    def __init__(self, master, app):
        super().__init__(master, padding=10)
        self.app, self.s = app, app.s
        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Label(top, text="Find").pack(side="left")
        self.q = tk.StringVar()
        ttk.Entry(top, textvariable=self.q, width=24).pack(side="left", padx=4)
        self.q.trace_add("write", lambda *a: self.refresh(once=True))
        ttk.Button(top, text="Copy", command=self.copy).pack(side="right")
        f, self.t = _tree(self, ("When", "What", "Qty", "Item", "Room", "Note"), (70, 80, 45, 220, 220, 120), height=16)
        f.pack(fill="both", expand=True, pady=6)
        self.wealth = ttk.Label(self, text="", style="Muted.TLabel", wraplength=700, justify="left")
        self.wealth.pack(anchor="w")
        self.refresh()

    def _rows(self):
        w, q = self.s.world, self.q.get().strip().lower()
        for t, what, n, it, room, note in reversed(list(self.s.combatlog.items)):
            rn = ""
            if room:
                r = w.room(room)
                rn = f"{room[0]}/{room[1]} {r.name if r else ''}"
            row = (time.strftime("%H:%M:%S", time.localtime(t)), what, n, it, rn, note)
            if q and q not in " ".join(str(x) for x in row).lower():
                continue
            yield row

    def copy(self):
        txt = "\n".join("\t".join(str(x) for x in r) for r in self._rows())
        self.clipboard_clear()
        self.clipboard_append(txt)

    def refresh(self, once=False):
        if not self.winfo_exists():
            return
        self.t.delete(*self.t.get_children())
        for r in self._rows():
            self.t.insert("", "end", values=r)
        from .gamestate import COIN_VALUE
        st = self.s.state
        stash = self.s.combatlog.stashed()
        left = sum(COIN_VALUE[k] * v for k, v in stash.items())
        carried = getattr(st, "wealth", 0) or 0
        parts = [f"{v:,} {k}{'s' if v != 1 else ''}" for k, v in stash.items() if v]
        self.wealth.configure(text=(f"Coins dropped or stashed this session: {', '.join(parts)} "
                                    f"(= {left:,} copper). " if parts else "No coins stashed this session. ")
                              + (f"Carried: {carried:,} copper · total with the stash: {carried + left:,} copper."
                                 if carried else ""))
        if not once:
            self.after(3000, self.refresh)


# ----------------------------------------------------------------- quest guide
# Steps the players' tutorials have that don't move the flag (keys and items for the way), so MME can't show them.
# quest flag → [(flag value it's done at, what, item name or None, note, room or None)]. 12-12 (Dan: the phoenix
# feather quest "is missing some steps" — Syntax's tutorial, the one everybody uses)
QUEST_EXTRAS = {
    133: ("phoenixquest", [
        (1, "get", "skeleton key", "for the locked doors on the way", None),
        (1, "get", "wire key", None, None),
        (7, "get", "potion of levitation", "'ask gnome potion' — 100 gold", None),
        (7, "get", "titanium fork", "'ask gnome forks'", None),
        (7, "do", None, "type 'destroy barrier' at the haunting spirit (Mossy Tunnels) — you need a skiff for the "
                        "river", "haunting spirit"),
        (7, "get", "golden egg", "north and east past the barrier", None),
    ]),
}


def _quest_extras(world, state, ab, have) -> list:
    from . import gearcalc as G
    name, rows = QUEST_EXTRAS.get(int(ab), ("", []))
    known = (state.abil_names.get(int(ab)) or "").lower()
    if known and known != name:
        return []                                # another board's flag 133
    out = []
    for after, what, item, note, mon in rows:
        where, how = [], ""
        if item:
            num = next((k for k, g in (getattr(world, "gear", None) or {}).items()
                        if (g.get("name") or "").lower() == item), None)
            src = G.sources(world, world.gear.get(num) or {}, limit=2) if num else []
            src = [x for x in src if x[0] != "source unknown"]
            how = f"get the {item}" + (f" ({'; '.join(x[0] for x in src)})" if src else "")
            where = [x[1] for x in src if x[1]][:1]
        if mon:
            m = next((m for m in world.monsters.values() if (m.get("name") or "").lower() == mon
                      and m.get("spawn_rooms")), None)
            where = [tuple(m["spawn_rooms"][0])] if m else []
        how = (how + (" — " if how and note else "") + (note or "")) if item else (note or "")
        st_ = "done" if have is not None and have > after else ("now" if have == after else "later")
        out.append({"from": after, "to": after + 1, "how": how, "where": where, "needs": [], "level": 0,
                    "state": st_, "extra": True})
    return out


def quest_guide(world, state, cfg, ab) -> list:
    """The steps of one quest flag, in order: [{from, to, how, where, needs, level, state}].
    state: done / now / level N / later."""
    from . import gearcalc as G
    steps = (getattr(world, "quest_steps", {}) or {}).get(int(ab)) or []
    cur = state.abil_rows.get(("granted", int(ab))) or state.abil_rows.get(("total", int(ab)))
    have = cur[0] if cur else (cfg.known_abils or {}).get(str(ab))
    have = int(have) if have is not None else None
    lvl = state.level or cfg.char_level or 0
    my_cls = (world.char or {}).get("class") if getattr(world, "char", None) else None
    out, seen = [], set()
    for s_ in steps:
        if s_["add"]:
            continue
        q = s_["req"]
        from .questnames import fits_party
        if not fits_party(world, q):
            continue                       # (12-24: flag 57 is Gaunt Ones only; 12-25: or someone in the party's)
        frm = 0
        for a, v in (q.get("abil_eq") or []) + (q.get("abil") or []):
            if int(a) == int(ab):
                frm = int(v)
        key = (frm, s_["value"], s_["how"], tuple(s_["where"][:1]))
        if key in seen:
            continue
        seen.add(key)
        needs = []
        for it in q.get("items") or []:
            g = (getattr(world, "gear", None) or {}).get(it) or {}
            src = [x[0] for x in (G.sources(world, g, limit=2) if g else []) if x[0] != "source unknown"]
            needs.append(world.item_name(it) + (f" ({'; '.join(src)})" if src else ""))
        for a, v in q.get("abil") or []:
            if int(a) != int(ab):
                needs.append(f"{state.abil_names.get(int(a)) or 'ability ' + str(a)} {v}+")
        if q.get("price"):
            needs.append(f"{q['price']:,} copper")
        if have is not None and have >= s_["value"]:
            st_ = "done"
        elif q.get("level") and lvl and lvl < q["level"]:
            st_ = f"level {q['level']}"
        elif have is not None and frm <= have < s_["value"]:
            st_ = "now"
        else:
            st_ = "later"
        out.append({"from": frm, "to": s_["value"], "how": s_["how"], "where": s_["where"][:1], "needs": needs,
                    "level": q.get("level") or 0, "state": st_, "_items": list(q.get("items") or [])})
    out = _merge_alternatives(out)
    out += _npc_item_rows(world, state, ab, out)
    out += _quest_extras(world, state, ab, have)
    out.sort(key=lambda x: (x["to"], not x.get("extra"), x["from"]))
    return out


_ABOUT_RE = re.compile(r"^(talk to .+? about )'(.+)'$")


def _merge_alternatives(rows) -> list:
    """'talk to Meia about 'tolgard'' / 'box' / 'package' — the same step said three ways: one line,
    "talk to Meia about 'tolgard' (or 'box', 'package')" (Dan 12-24: three ► next rows for one step)."""
    out, by = [], {}
    for x in rows:
        m = _ABOUT_RE.match(x["how"] or "")
        key = (x["from"], x["to"], tuple(map(tuple, x["where"] or [])), m.group(1) if m else None)
        if m and key in by:
            first = by[key]
            first.setdefault("alts", []).append(m.group(2))
            continue
        if m:
            by[key] = x
        out.append(x)
    for x in out:
        if x.get("alts"):
            x["how"] = f"{x['how']} (or {', '.join(repr(a) for a in x.pop('alts'))})".replace('"', "'")
    return out


def _npc_item_rows(world, state, ab, rows) -> list:
    """A step needing an item an NPC hands out (the heavy box from Master Trader Tolgard) gets its own row before it:
    "get the heavy box: 'ask Tolgard favour'" — it moves no flag, so MME has it only as the step's need (Dan 12-24)."""
    out = []
    gives = getattr(world, "npc_gives", {}) or {}
    for x in rows:
        if x.get("extra"):
            continue
        for it in x.get("_items") or []:
            asks = [a for a in gives.get(it) or []
                    if not any(int(k) == int(ab) and int(v) != x["from"] for k, v in
                               ((a.get("req") or {}).get("abil_eq") or []))]
            if not asks:
                continue
            a = asks[0]
            out.append({"from": x["from"], "to": x["to"], "how": f"get the {world.item_name(it)}: '{a['cmd']}'",
                        "where": [tuple(a["room"])], "needs": [], "level": 0, "state": x["state"], "extra": True})
    return out


class QuestGuidePane(ttk.Frame):
    """Window → Quest guide (pMUD): every quest flag MME knows, step by step — done, now, needs level N, later —
    with where each step happens (click to walk there) and what it needs (and where that comes from)."""
    def __init__(self, master, app):
        super().__init__(master, padding=10)
        self.app, self.s = app, app.s
        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Button(top, text="Read my quest flags (abil)", command=self._read).pack(side="left")
        self.hide_done = tk.BooleanVar(value=True)
        ttk.Checkbutton(top, text="Hide finished quests", variable=self.hide_done, command=self.fill).pack(side="left", padx=10)
        # (Dan, 12-24) Run it: walk the quest's steps by itself (questrun.py), for the whole party or just you, up to
        # the step marked 'stop here'
        self.run_party = tk.BooleanVar(value=True)
        ttk.Button(top, text="▶ Run it", command=self._run).pack(side="left", padx=(10, 2))
        ttk.Checkbutton(top, text="Whole party", variable=self.run_party).pack(side="left", padx=4)
        # (Dan 12-25: "ideally I just select which members in the party we're questing for") For: ▾ — tick who the run
        # is for; everyone else in the party comes along as support. Nothing ticked = whoever needs it
        self.for_vars: dict = {}
        self.for_btn = ttk.Menubutton(top, text="For: whoever needs it ▾")
        self.for_menu = tk.Menu(self.for_btn, tearoff=0, postcommand=self._for_fill)
        self.for_btn["menu"] = self.for_menu
        self.for_btn.pack(side="left", padx=4)
        ttk.Button(top, text="■ Stop", command=self._stop_run).pack(side="left", padx=2)
        self.run_lbl = ttk.Label(top, text="", style="Muted.TLabel")
        self.run_lbl.pack(side="left", padx=8)
        self.stop_at: dict = {}                    # quest flag → (from, to) of the step not to do
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, pady=6)
        lf, self.qt = _tree(body, ("Quest", "Yours", "Steps", "Next step"), (170, 50, 60, 300), height=20)
        lf.pack(side="left", fill="y")
        self.txt = tk.Text(body, background="#0f1318", foreground=TEXT, borderwidth=0, wrap="word",
                           font=("Segoe UI", 10), width=70)
        self.txt.pack(side="left", fill="both", expand=True, padx=(8, 0))
        for tag, col in (("done", "#5cff7a"), ("now", "#ffd166"), ("level", "#ff9a3c"), ("later", MUTED),
                         ("head", "#e8c470"), ("link", "#6cb8ff")):
            self.txt.tag_configure(tag, foreground=col)
        self.txt.tag_configure("link", underline=True)
        self.txt.tag_bind("link", "<Enter>", lambda e: self.txt.configure(cursor="hand2"))
        self.txt.tag_bind("link", "<Leave>", lambda e: self.txt.configure(cursor=""))
        self.qt.bind("<<TreeviewSelect>>", lambda e: self.show())
        ttk.Label(self, text="Steps for your class and race only. Yellow = your next step, orange = needs a higher level. "
                             "Click a room to walk there. ▶ Run it does the steps by itself — click 'stop here' on a "
                             "step you'd rather do yourself and the run stops before it.", style="Muted.TLabel",
                  wraplength=900, justify="left").pack(anchor="w")
        self.fill()
        self._run_status()

    def _for_names(self) -> list:
        me = getattr(self.s.settings, "my_name", None) or "me"
        try:
            mem = list(self.s.questrun.members())
        except Exception:
            mem = []
        return [me] + [n for n in mem if n.lower() != me.lower()]

    def _for_fill(self):
        m = self.for_menu
        m.delete(0, "end")
        names = self._for_names()
        for n in list(self.for_vars):
            if n not in names:
                del self.for_vars[n]
        m.add_command(label="Whoever needs it (clear the ticks)", command=self._for_clear)
        m.add_separator()
        for n in names:
            v = self.for_vars.setdefault(n, tk.BooleanVar(value=False))
            m.add_checkbutton(label=n, variable=v, command=self._for_label)

    def _for_clear(self):
        for v in self.for_vars.values():
            v.set(False)
        self._for_label()

    def _for_picked(self) -> list:
        names = self._for_names()
        return [n for n in names if self.for_vars.get(n) is not None and self.for_vars[n].get()]

    def _for_label(self):
        p = self._for_picked()
        self.for_btn.configure(text=("For: " + ", ".join(p) if p else "For: whoever needs it") + " ▾")

    def _sel_ab(self):
        sel = self.qt.selection()
        return int(str(sel[0]).split(":")[0]) if sel else None

    def _sel_part(self):
        """The part row picked ('127:3' = the 3rd neutral quest), else None (Dan 12-25: "click do 3rd neutral and not
        have to find the part that goes into 4th to click stop")."""
        sel = self.qt.selection()
        if not sel or ":" not in str(sel[0]):
            return None
        return int(str(sel[0]).split(":")[1])

    def _part_rows(self, ab):
        """{part number: [guide rows]} for an alignment quest, in order; {} for any other quest."""
        from .questnames import part_of
        w = self.s.world
        out = {}
        for x in quest_guide(w, self.s.state, self.s.settings, ab):
            pt = part_of(w, ab, x["to"])
            m = re.match(r"Part (\d+)", pt or "")
            if m:
                out.setdefault(int(m.group(1)), []).append(x)
        return out

    def _part_stop(self, ab, part):
        """(from, to) of the first step after that part — where its run stops."""
        rows = self._part_rows(ab)
        later = [x for n, xs in rows.items() if n > part for x in xs if not x.get("extra")]
        if not later:
            return None
        f = min(later, key=lambda x: (x["to"], x["from"]))
        return (f["from"], f["to"])

    def _run(self):
        ab = self._sel_ab()
        if ab is None:
            self.run_lbl.configure(text="pick a quest first")
            return
        qr = self.s.questrun
        if qr.run:
            # (12-24: clicked 4 times in 20 s with no sign a run was already going — the clicks did nothing)
            msg = (f"Already running: {qr.qname(qr.run['ab'])} — {qr.status_text() or 'working'}. "
                   f"■ Stop first to start it over.")
            self.s.log(f"Quest run: {msg}")
            self.run_lbl.configure(text=msg)
            try:
                from tkinter import messagebox
                messagebox.showinfo("Quest run", msg, parent=self)
            except Exception:
                pass
            return
        stop = self.stop_at.get(ab)
        part = self._sel_part()
        if part is not None:
            ps = self._part_stop(ab, part)
            if ps and (not stop or ps[1] < stop[1]):
                stop = ps                          # (the end of the part picked, unless you marked a stop before it)
        picked = self._for_picked()
        why = qr.start(ab, party=self.run_party.get() or bool(picked), stop_before=stop, only=picked or None)
        self.run_lbl.configure(text=why or "running…")
        if why:
            return
        if stop:
            self.s.log(f"Quest run: will stop before step {stop[0]} → {stop[1]}"
                       + (f" (the end of part {part})" if part is not None and stop != self.stop_at.get(ab) else ""))

    def _stop_run(self):
        self.s.questrun.cancel("Stopped by you (Quest guide)")

    def _run_status(self):
        try:
            if not self.winfo_exists():
                return
            self.run_lbl.configure(text=self.s.questrun.status_text() or "")
            self.after(1000, self._run_status)
        except tk.TclError:
            pass

    def _toggle_stop(self, ab, key):
        if self.stop_at.get(ab) == key:
            self.stop_at.pop(ab, None)
        else:
            self.stop_at[ab] = key
        r = self.s.questrun.run
        if r and r.get("ab") == ab:
            r["stop_before"] = self.stop_at.get(ab)  # (changes a run that's going, too)
        self.show()

    def _read(self):
        if self.s.telnet.connected:
            self.s.send("abil", from_bot=True)
            self.after(4000, self.fill)

    def _align_started(self):
        """({alignment quests you've started}, {ones a party member's MudPilot says they're on}) — flag above 0."""
        from .questnames import KNOWN, ALIGN_QUEST
        st, cfg = self.s.state, self.s.settings
        mine, theirs = set(), set()
        for ab, (nm, _t) in KNOWN.items():
            if nm not in ALIGN_QUEST:
                continue
            cur = st.abil_rows.get(("granted", ab)) or st.abil_rows.get(("total", ab))
            v = cur[0] if cur else (cfg.known_abils or {}).get(str(ab))
            try:
                if v is not None and int(v) > 0:
                    mine.add(ab)
            except (TypeError, ValueError):
                pass
            try:
                for _n, q in (self.s.partysync.quest_flags() or {}).items():
                    if int((q or {}).get(str(ab)) or 0) > 0:
                        theirs.add(ab)
            except Exception:
                pass
        return mine, theirs

    def _party_needs(self, ab, g) -> bool:
        """Someone in the party (their MudPilot's quest flags) hasn't finished this quest — you can lead them through
        it even when you're done (Dan 12-25)."""
        try:
            last = max(x["to"] for x in g if not x.get("extra"))
            q = self.s.partysync.quest_flags() or {}
            me = (self.s.settings.my_name or "").lower()
            for n in (self.s.state.party or {}):
                if n.lower() == me:
                    continue
                v = next((d for k, d in q.items() if k.lower() == n.lower()), {}).get(str(ab))
                if v is None or int(v) < last:
                    return True
        except Exception:
            pass
        return False

    def _qname(self, ab):
        from .questnames import title
        try:
            return title(self.s.world, ab, self.s.state.abil_names.get(int(ab)) or "")
        except Exception:
            return self.s.state.abil_names.get(int(ab)) or f"quest flag {ab}"

    def fill(self):
        sel = self.qt.selection()
        self.qt.delete(*self.qt.get_children())
        w, st, cfg = self.s.world, self.s.state, self.s.settings
        try:
            self.s.route_char()
        except Exception:
            pass
        started_align, member_align = self._align_started()
        for ab in sorted(getattr(w, "quest_steps", {}) or {}):
            g = quest_guide(w, st, cfg, ab)
            if not g:
                continue
            try:
                from .questnames import for_alignment, party_alignments, KNOWN, ALIGN_QUEST
                if ab in started_align:
                    pass                           # (yours, started: whatever your alignment is now)
                elif KNOWN.get(ab, ("",))[0] in ALIGN_QUEST and (started_align or member_align):
                    # (Dan 12-25: Miserable did the neutral quest to 8, then turned Good — the guide swapped in the
                    #  Good quest and hid his. One you've started wins; another side shows only for a party member
                    #  whose MudPilot says they're on it)
                    if ab not in member_align:
                        continue
                else:
                    aligns = [getattr(st, "alignment", "")] + party_alignments(w)
                    if not any(for_alignment(w, ab, a) for a in aligns if a) and any(aligns):
                        continue                   # (Dan, 12-24: the good quest for good characters, and so on —
                        #                             12-25: or for someone in your party, so you can lead them through)
            except Exception:
                pass
            done = sum(1 for x in g if x["state"] == "done")
            if self.hide_done.get() and done == len(g) and not self._party_needs(ab, g):
                continue
            cur = st.abil_rows.get(("granted", ab)) or st.abil_rows.get(("total", ab))
            yours = cur[0] if cur else (cfg.known_abils or {}).get(str(ab), "?")
            # the next step at a glance (0.8.208, Dan: GoodQuest 16 — the dark phoenix is 17's, 16 is 'success')
            unread = not cur and str(yours) == "?"
            nx = next((x for x in g if x["state"] == "now"), None) or \
                next((x for x in g if x["state"].startswith("level")), None)
            if unread:
                # (Dan 12-25: Tank's Good quest, flag not read, said "kill the dark phoenix" — the first step needing a
                #  higher level, 39 steps in. Not read yet: the quest's first step, and say so)
                first = min((x for x in g if not x.get("extra")), key=lambda x: (x["from"], x["to"]), default=None)
                if first:
                    r = w.room(tuple(first["where"][0])) if first["where"] else None
                    nxt = f"{first['how']}" + (f" — {r.name}" if r else "") + " (if not started — flag not read yet)"
                else:
                    nxt = "flag not read yet"
            elif nx:
                r = w.room(tuple(nx["where"][0])) if nx["where"] else None
                nxt = (f"{nx['how']}" + (f" — {r.name}" if r else "") +
                       ("" if nx["state"] == "now" else f" ({nx['state']})"))
            else:
                nxt = "all done" if done == len(g) else ""
            nm = self._qname(ab)
            try:
                from .questnames import part_of
                nx_ = None if unread else next((x for x in g if x["state"] in ("now",) or x["state"].startswith("level")),
                                               None)
                pt = part_of(w, ab, nx_["to"]) if nx_ else ""
                if pt:
                    # (12-25: '(NeutralQuest, flag 127)' — the name's bracket isn't always '(flag')
                    nm = re.sub(r" \(", f" — {pt.lower()} (", nm, count=1) if " (" in nm else f"{nm} — {pt.lower()}"
            except Exception:
                pass
            try:
                from .questnames import align_warning
                aw = align_warning(w, ab, getattr(st, "alignment", "") or "")
                if aw:
                    nxt = aw.split(" (you're")[0] + " — " + nxt
            except Exception:
                pass
            self.qt.insert("", "end", iid=str(ab), values=(nm, yours, f"{done}/{len(g)}", nxt))
            try:
                ords = {1: "1st", 2: "2nd", 3: "3rd"}
                for n, xs in self._part_rows(ab).items():
                    core = [x for x in xs if not x.get("extra")]
                    pd = sum(1 for x in xs if x["state"] == "done")
                    if self.hide_done.get() and pd == len(xs) and not self._party_needs(ab, xs):
                        continue
                    px = next((x for x in xs if x["state"] == "now"), None) or \
                        next((x for x in xs if x["state"] != "done"), None)
                    lv = min((int((x.get("req") or {}).get("level") or 0) for x in core
                              if (x.get("req") or {}).get("level")), default=n * 10)
                    side_ = self._qname(ab).split(" quest")[0].lower()
                    pr = w.room(tuple(px["where"][0])) if px and px["where"] else None
                    self.qt.insert("", "end", iid=f"{ab}:{n}", values=(
                        f"    ↳ {ords.get(n, f'{n}th')} {side_} (level {lv}+)", "", f"{pd}/{len(xs)}",
                        (f"{px['how']}" + (f" — {pr.name}" if pr else "")) if px else "all done"))
            except Exception:
                pass
        if sel and self.qt.exists(sel[0]):
            self.qt.selection_set(sel)
        elif self.qt.get_children():
            self.qt.selection_set(self.qt.get_children()[0])
        self.show()

    def show(self):
        self.txt.delete("1.0", "end")
        sel = self.qt.selection()
        if not sel:
            self.txt.insert("end", "No quest steps found in MME for your class and race.")
            return
        ab = int(str(sel[0]).split(":")[0])
        only = self._sel_part()
        w = self.s.world
        self.txt.insert("end", f"{self._qname(ab)}\n\n", ("head",))
        try:
            from .questnames import align_warning
            aw = align_warning(w, ab, getattr(self.s.state, "alignment", "") or "")
            if aw:
                self.txt.insert("end", aw + "\n\n", ("level",))
        except Exception:
            pass
        try:
            from .questnames import part_of
        except Exception:
            part_of = None
        last_part = ""
        for i, x in enumerate(quest_guide(w, self.s.state, self.s.settings, ab), 1):
            pt = part_of(w, ab, x["to"]) if part_of else ""
            if only is not None and not (pt or "").startswith(f"Part {only} "):
                continue                           # (a part row picked: just its steps)
            if pt and pt != last_part:
                # (Dan 12-24: the alignment quest's parts, one per level gate)
                self.txt.insert("end", f"{'' if not last_part else chr(10)}— {pt} —\n", ("head",))
                last_part = pt
            tag = "level" if x["state"].startswith("level") else x["state"]
            label = {"done": "✓ done", "now": "► next", "later": "later"}.get(x["state"], f"needs {x['state']}")
            if x.get("extra"):                     # a tutorial step that doesn't move the flag
                self.txt.insert("end", f"{i}. [{label}] {x['how']}", (tag,))
            else:
                self.txt.insert("end", f"{i}. [{label}] {x['from']} → {x['to']}: {x['how']}", (tag,))
            if x["where"]:
                rk = tuple(x["where"][0])
                r = w.room(rk)
                self.txt.insert("end", "  at ")
                lt = f"go{i}"
                self.txt.insert("end", f"{r.name if r else ''} ({rk[0]}/{rk[1]})", ("link", lt))
                self.txt.tag_bind(lt, "<Button-1>", lambda e, k=rk: self.app.goto_room(k))
            if not x.get("extra") and x["state"] != "done":
                key = (x["from"], x["to"])
                marked = self.stop_at.get(ab) == key
                st_tag = f"stop{i}"
                self.txt.insert("end", "   ")
                self.txt.insert("end", "■ run stops here (click to clear)" if marked else "stop here",
                                ("level" if marked else "link", st_tag))
                self.txt.tag_bind(st_tag, "<Button-1>", lambda e, a=ab, k=key: self._toggle_stop(a, k))
            if x["needs"]:
                self.txt.insert("end", "\n     needs: " + ", ".join(x["needs"]), ("later",))
            self.txt.insert("end", "\n")
