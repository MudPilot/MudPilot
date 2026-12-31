"""Game Data window (MegaMUD's Options > Game Data): Players, Monsters, Items, Spells,
Rooms, Paths, Macros — plus the Spell Book and CP/Exp calculator windows."""
from __future__ import annotations

import re
import time
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog

from . import expcalc as X
from . import gearcalc as G
from .macros import ALL_KEYS, split as macro_split
from .players import RELATIONSHIPS
from .spells import calc as spell_calc, is_attack_spell, spell_kind, ELEMENT_ABIL
from . import gamerules as GR
from . import itemedits as IE

MUTED = "#8a94a6"
ELEMENTS = {0: "cold", 1: "fire", 2: "stone", 3: "lightning", 5: "water"}


def _ago(t):
    if not t:
        return "never"
    d = time.time() - float(t)
    if d < 90:
        return "just now"
    if d < 3600:
        return f"{int(d // 60)} min ago"
    if d < 86400:
        return f"{d / 3600:.1f} h ago"
    return time.strftime("%d %b %Y", time.localtime(float(t)))


def _tree(parent, cols, widths, height=16):
    f = ttk.Frame(parent)
    t = ttk.Treeview(f, columns=cols[1:], show="headings tree" if False else "headings", height=height)
    t.configure(columns=cols)
    for c, w in zip(cols, widths):
        t.heading(c, text=c, command=lambda c=c: _sort(t, c))
        t.column(c, width=w, anchor="w")
    sb = ttk.Scrollbar(f, orient="vertical", command=t.yview)
    t.configure(yscrollcommand=sb.set)
    t.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")
    return f, t


def _sort(tree, col, again=False):
    """Click a heading to sort by it, click again to flip. Blank cells always go to the bottom (Dan, 2026-11-16:
    click Get and see everything on auto-grab, not 2,000 blank rows first). again=True re-applies the last sort
    after the list is refilled (typing in Find)."""
    if again:
        col, rev = getattr(tree, "_last", (None, False))
        if not col:
            return
    else:
        rev = getattr(tree, "_rev", {}).get(col, False)
    rows = [(tree.set(k, col), k) for k in tree.get_children("")]
    def key(v):
        s = v[0].replace(",", "").replace("%", "")
        try:
            return (0, float(s), "")
        except ValueError:
            return (1, 0, s.lower())
    full = [r for r in rows if r[0].strip()]
    full.sort(key=key, reverse=rev)
    rows = full + [r for r in rows if not r[0].strip()]
    for i, (_v, k) in enumerate(rows):
        tree.move(k, "", i)
    if rows:
        tree.see(rows[0][1])
    tree._last = (col, rev)
    if again:
        return
    tree._rev = dict(getattr(tree, "_rev", {}), **{col: not rev})


def _search_bar(parent, on_search, label="Find"):
    bar = ttk.Frame(parent)
    var = tk.StringVar()
    ttk.Label(bar, text=label).pack(side="left")
    e = ttk.Entry(bar, textvariable=var, width=30)
    e.pack(side="left", padx=6)
    e.bind("<Return>", lambda ev: on_search(var.get()))
    var.trace_add("write", lambda *a: on_search(var.get()))
    return bar, var


ORDER_SEND_MAX = 40          # a list longer than this sends only the monsters with an order (not 'normal' for each)
ORDER_MSG_CHARS = 180


def area_monsters(session, key=None, max_rooms=600) -> tuple:
    """(area name, [monster names]) for the area you're in: the rooms joined to this one that share its name ('White
    Corridor', 'Great Pyramid'), and what MME says turns up in them."""
    from .areafolder import area_name
    w = session.world
    key = tuple(key or session.state.room or ())
    if not key:
        return "", []
    area = area_name(w, key)
    seen, todo = {key}, [key]
    while todo and len(seen) < max_rooms:
        r = w.room(todo.pop())
        for ex in (r.exits.values() if r else ()):
            k = ex.to
            if k and k not in seen and area_name(w, k) == area:
                seen.add(k)
                todo.append(k)
    names = []
    for k in seen:
        for m, _how in w.room_spawns(k):
            n = (m.get("name") or "").lower()
            if n and n not in names:
                names.append(n)
    return area, sorted(names)


def pick_loop(parent, loops):
    """A small list of loops to pick from (searchable). None = cancelled."""
    if not loops:
        messagebox.showinfo("Send to party", "No loops loaded.", parent=parent)
        return None
    d = tk.Toplevel(parent)
    d.title("Which loop?")
    d.geometry("420x420")
    q = tk.StringVar()
    e = ttk.Entry(d, textvariable=q)
    e.pack(fill="x", padx=8, pady=(8, 4))
    lb = tk.Listbox(d, activestyle="none")
    lb.pack(fill="both", expand=True, padx=8)
    shown, got = [], []

    def fill(*_a):
        lb.delete(0, "end")
        shown.clear()
        t = q.get().strip().lower()
        for p_ in sorted(loops, key=lambda x: (x.title or "").lower()):
            if not t or t in (p_.title or "").lower():
                shown.append(p_)
                lb.insert("end", p_.title or p_.start_label)

    def ok(_e=None):
        sel = lb.curselection()
        if sel:
            got.append(shown[sel[0]])
        d.destroy()
    q.trace_add("write", fill)
    lb.bind("<Double-1>", ok)
    lb.bind("<Return>", ok)
    ttk.Button(d, text="Send", command=ok).pack(pady=6)
    fill()
    e.focus_set()
    d.transient(parent)
    d.grab_set()
    parent.wait_window(d)
    return got[0] if got else None


def loop_monsters(session, mp) -> list:
    """Monster names MME says turn up in the rooms a loop walks through."""
    w = session.world
    rooms = []
    for st_ in (mp.steps or []):
        for k in (st_.room, st_.dest):
            if k and tuple(k) not in rooms:
                rooms.append(tuple(k))
    names = []
    for k in rooms:
        for m, _how in w.room_spawns(k):
            n = (m.get("name") or "").lower()
            if n and n not in names:
                names.append(n)
    return sorted(names)


def current_loop(session):
    """The loop being walked, else the last one walked; None if neither."""
    b = session.bot
    if getattr(b, "loop", False) and getattr(b, "path", None):
        return b.path
    lp = getattr(b, "last_path", None)
    return lp if lp is not None and getattr(b, "last_loop", False) else None


def send_order(session, names=None, label=""):
    """Send this character's attack order for these monsters (the Monsters list as shown) to every party member:
    '/<member> @order a=first; b=last; c=normal'. No names = the monsters of the area you're in (Dan, 12-13: "I just
    want it to be for the area we're in", not every order ever set). Returns (members told, what) or (None, why not)."""
    from . import gamerules as GR
    cfg, st = session.settings, session.state
    me = (cfg.my_name or "").lower()
    members = [m for m in (st.party or {}) if m.lower() != me]
    if not members:
        return None, "You're not in a party — nobody to send it to."
    order = GR.eff(cfg, "monster_order")
    area = label
    if names is None:
        area, names = area_monsters(session)
        if not area:
            return None, "Where you are isn't known yet — look or 'pro' first."
        if not names:
            return None, f"MME lists no monsters for {area}."
    uniq = list(dict.fromkeys((n or "").lower() for n in names if n))
    if len(uniq) > ORDER_SEND_MAX:
        uniq = [n for n in uniq if order.get(n)]
    if not uniq:
        return None, f"None of {area or 'these'} monsters has an attack order to send."
    parts = [f"{n}={order.get(n) or 'normal'}" for n in uniq]
    msgs, cur = [], ""
    for p_ in parts:
        if cur and len(cur) + len(p_) + 2 > ORDER_MSG_CHARS:
            msgs.append(cur)
            cur = ""
        cur = f"{cur}; {p_}" if cur else p_
    if cur:
        msgs.append(cur)
    for m in members:
        for x in msgs:
            session.send(f"/{m} @order {x}")
    firsts = [n for n in uniq if order.get(n) == "first"]
    lasts = [n for n in uniq if order.get(n) == "last"]
    what = (f"{area}: " if area else "") + f"{len(uniq)} monster(s)" + (f" — first: {', '.join(firsts[:4])}" if firsts else "") + \
        (f" — last: {', '.join(lasts[:4])}" if lasts else "")
    return len(members), what


class GameData(ttk.Frame):
    TABS = ("Players", "Monsters", "Items", "Spells", "Rooms", "Paths", "Macros", "Aliases", "Messages")

    def __init__(self, master, app, tab=None):
        super().__init__(master, padding=8)
        self.app, self.s = app, app.s
        self.scope = tk.StringVar(value="char")      # who Monsters / Items changes are for (gamerules)
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True)
        self.tabs = {}
        for name in self.TABS:
            f = getattr(self, "_" + name.lower())(self.nb)
            self.nb.add(f, text=name)
            self.tabs[name] = f
        if tab in self.tabs:
            self.nb.select(self.tabs[tab])

    def select(self, tab):
        if tab in self.tabs:
            self.nb.select(self.tabs[tab])

    def _scope_bar(self, parent, refill):
        """'Changes are for: this character / everyone on <board> / every character' (Dan, 12-13)."""
        bar = ttk.Frame(parent)
        ttk.Label(bar, text="Changes are for:").pack(side="left")
        board = getattr(self.s.settings, "board", "") or "this board"
        for sc in GR.SCOPES:
            ttk.Radiobutton(bar, text=GR.scope_label(sc, board).capitalize(), value=sc, variable=self.scope,
                            command=refill).pack(side="left", padx=(6, 0))
        ttk.Label(bar, text="  · this character's own setting wins, then the board's, then every character's "
                            "(shown as (board) / (all))", style="Muted.TLabel").pack(side="left")
        return bar

    def _tag(self, field, key) -> str:
        src = GR.source(self.s.settings, field, key)
        return {"board": " (board)", "all": " (all)"}.get(src, "")

    def _scoped_set(self, field, key, value, display):
        """Set (value) or clear (None) one monster's / item's rule at the chosen level. Clearing it for this character
        while a shared level still sets it writes "normal", so it really is normal here."""
        cfg, sc = self.s.settings, self.scope.get()
        key_l = key.lower()
        cur = GR.layer(cfg, sc, field)
        if field == "item_rules":
            cur = [ln for ln in cur if GR._rule_key(ln) != key_l]
            if value:
                cur.append(f"{key}: {value}")
            elif sc == "char" and any(GR._rule_key(ln) == key_l for s_ in ("board", "all")
                                      for ln in GR.layer(cfg, s_, field)):
                cur.append(f"{key}: {GR.NORMAL}")
        else:
            cur.pop(key_l, None)
            if value:
                cur[key_l] = value
            elif sc == "char" and any(key_l in GR.layer(cfg, s_, field) for s_ in ("board", "all")):
                cur[key_l] = GR.NORMAL
        GR.set_layer(cfg, sc, field, cur)
        try:
            self.s.log(f"Game Data: {key} → {display} (for {GR.scope_label(sc, getattr(cfg, 'board', ''))})")
        except Exception:
            pass

    # ------------------------------------------------------------ players
    def _players(self, nb):
        f = ttk.Frame(nb, padding=8)
        top = ttk.Frame(f)
        top.pack(fill="x")
        bar, self.p_find = _search_bar(top, lambda q: self.p_fill())
        bar.pack(side="left")
        ttk.Checkbutton(top, text="Look at players once to learn their gear", variable=self.app._var("learn_players")
                        ).pack(side="left", padx=12)
        ttk.Label(top, text="every").pack(side="left")
        ttk.Spinbox(top, from_=1, to=720, width=5, textvariable=self.app._var("look_player_hours")).pack(side="left", padx=4)
        ttk.Label(top, text="hours at most").pack(side="left")
        body = ttk.Frame(f)
        body.pack(fill="both", expand=True, pady=6)
        cols = ("Name", "Relationship", "@", "Align", "Gang", "Title", "Class", "Last seen", "Looked", "Items")
        tf, self.p_tree = _tree(body, cols, (130, 80, 45, 60, 140, 120, 80, 90, 90, 40))
        tf.pack(side="left", fill="both", expand=True)
        self.p_tree.tag_configure("Friend", foreground="#5cff7a")
        self.p_tree.tag_configure("Enemy", foreground="#ff6b6b")
        self.p_tree.bind("<Double-1>", lambda e: self.p_edit())
        side = ttk.Frame(body)
        side.pack(side="left", fill="y", padx=(8, 0))
        for txt, fn in (("New…", lambda: self.p_edit(new=True)), ("Modify…", self.p_edit), ("Remove", self.p_remove),
                        ("Look now", self.p_look), ("@ all on/off", self.p_all_remote)):
            ttk.Button(side, text=txt, command=fn, width=12).pack(pady=2)
        # (Dan, 12-20) @ commands go to all my characters on this BBS unless this is ticked
        self.p_this_only = tk.BooleanVar(value=False)
        ttk.Checkbutton(side, text="@ just this\ncharacter", variable=self.p_this_only).pack(anchor="w", pady=(6, 0))
        ttk.Label(f, text="Friends never trigger a hang-up. Enemies cause a hang-up when seen (PvP tab). "
                          "Players in shadow form show no gear; MudPilot still waits the full interval before looking again.",
                  style="Muted.TLabel", wraplength=760).pack(anchor="w")
        self.s.players.on_change = lambda: self.app.root.after(0, self.p_fill)
        self.p_fill()
        return f

    def p_fill(self):
        if not self.p_tree.winfo_exists():
            return
        q = self.p_find.get().strip().lower()
        self.p_tree.delete(*self.p_tree.get_children())
        for p in self.s.players.rows():
            if q and not any(q in (p.get(k) or "").lower() for k in ("name", "surname", "class", "gang", "title")):
                continue
            looked = "don't look" if p.get("dont_look") else _ago(p.get("last_looked"))
            self.p_tree.insert("", "end", iid=p["name"].lower(), tags=(p.get("relationship", "Unknown"),), values=(
                p["name"] + (f" {p['surname']}" if p.get("surname") else ""), p.get("relationship", "Unknown"),
                remote_label(self.s.settings, p["name"]), p.get("alignment") or "", p.get("gang") or "", p.get("title") or "",
                p.get("class") or "?", _ago(p.get("last_seen") or p.get("last_online")),
                looked, len(p.get("wearing") or [])))

    def _p_sel(self):
        sel = self.p_tree.selection()
        return self.s.players.data.get(sel[0]) if sel else None

    def p_remove(self):
        p = self._p_sel()
        if p and messagebox.askyesno("Remove player", f"Forget everything about {p['name']}?", parent=self):
            self.s.players.remove(p["name"])
            self.s.players.save()
            self.p_fill()

    def p_all_remote(self):
        """Dan: when he gives someone @'s it's nearly always all of them — one click on, one click off."""
        p = self._p_sel()
        if not p:
            return
        from .remote import CATEGORIES
        from . import remoteperms
        st = self.s.settings
        only = bool(getattr(self, "p_this_only", None) and self.p_this_only.get())
        where = "this character" if only else "all my characters on this BBS"
        if set(remoteperms.perms(st, p["name"])) >= set(CATEGORIES):
            if not messagebox.askyesno("Remote control", f"Take away all of {p['name']}'s @ commands ({where})?",
                                       parent=self):
                return
            remoteperms.grant(st, p["name"], [], only)
        else:
            if not messagebox.askyesno(
                    "Remote control", f"Give {p['name']} every @ command for {where} — including @do (type anything "
                    "as you), hang up / relog and divert telepaths?", parent=self):
                return
            remoteperms.grant(st, p["name"], list(CATEGORIES), only)
        got = remoteperms.perms(st, p["name"])
        self.app.add_log(f"Remote control: {p['name']} — " + ("all @ commands" if got else "none") + f" ({where})")
        try:
            self.app.refresh_remote()
        except Exception:
            pass
        self.p_fill()

    def p_look(self):
        p = self._p_sel()
        if p and self.s.telnet.connected:
            self.s.players.look_now(p["name"])

    def p_edit(self, new=False):
        if new:
            nm = simpledialog.askstring("New player", "Player name:", parent=self)
            if not nm or not nm.strip():
                return
            p = self.s.players.get(nm.strip().split()[0])
        else:
            p = self._p_sel()
            if not p:
                return
        PlayerDialog(self, self.app, p)
        self.s.players.save()
        self.p_fill()

    # ------------------------------------------------------------ monsters / items / spells (MME data, read-only)
    def _monsters(self, nb):
        f = ttk.Frame(nb, padding=8)
        cols = ("#", "Name", "Exp", "HP", "AC/DR", "MR", "Resists", "Boss", "Regen", "My spell", "Attitude", "Order")
        tf, t = _tree(f, cols, (50, 180, 80, 60, 60, 45, 150, 45, 60, 110, 90, 55))
        mine_only = tk.BooleanVar(value=False)
        def fill(q=None):
            if q is None:
                q = ""
            t.delete(*t.get_children())
            q = (q or "").strip().lower()
            n = 0
            for num, m in sorted(self.s.world.monsters.items()):
                if q and q not in m["name"].lower():
                    continue
                choice = self._mon_choice(m)
                order = GR.eff(self.s.settings, "monster_order")
                if mine_only.get() and choice == "" and not order.get(m["name"].lower()) and \
                        not GR.eff(self.s.settings, "monster_attitude").get(m["name"].lower()):
                    continue
                ab = m.get("abils") or {}
                res = ", ".join(f"r{n_[:3]} {ab.get(str(a), ab.get(a))}" for a, n_ in
                                ((3, "cold"), (5, "fire"), (65, "stone"), (66, "lit"), (147, "water"))
                                if ab.get(str(a), ab.get(a)))
                t.insert("", "end", values=(num, m["name"], f"{int(m.get('exp') or 0):,}", m.get("hp", ""),
                                            f"{m.get('ac', '')}/{m.get('dr', '')}", m.get("mr", ""), res,
                                            "yes" if m.get("boss") else "", f"{m['regen_h']}h" if m.get("regen_h") else "",
                                            choice, self._attitude(m),
                                            ((order.get(m["name"].lower()) or "").capitalize()
                                             + (self._tag("monster_order", m["name"]) if order.get(m["name"].lower()) else ""))),
                                     iid=str(num))
                n += 1
                if n >= 2000:
                    break
        bar, v = _search_bar(f, fill)
        bar.pack(fill="x")
        ttk.Checkbutton(bar, text="Only monsters I've set a spell, attitude or order for", variable=mine_only,
                        command=lambda: fill(v.get())).pack(side="left", padx=12)
        self._scope_bar(f, lambda: fill(v.get())).pack(fill="x", pady=(4, 0))
        tf.pack(fill="both", expand=True, pady=6)
        drops = ttk.Label(f, text="Pick a monster to see what it drops.", style="Muted.TLabel", wraplength=900,
                          justify="left")
        drops.pack(anchor="w", pady=(0, 4))
        ttk.Label(f, text="Double-click a monster to choose the spell MudPilot hits it with (or melee). Your choice "
                          "beats the automatic pick and spell-efficiency learning.", style="Muted.TLabel").pack(anchor="w")

        def show_drops(_e=None):
            sel = t.selection()
            m = (self.s.world.monsters.get(int(sel[0])) if sel else None)
            if not m:
                return
            cl = self.s.combatlog
            mme = cl.mme_drops(m)
            kills, seen = cl.seen_drops(m["name"])
            parts = []
            for nm, pct in mme[:14]:
                got = seen.get(nm.lower())
                parts.append(f"{nm} {pct:g}%" + (f" (seen {got[0]}×, last {time.strftime('%m-%d %H:%M', time.localtime(got[1]))})"
                                                  if got else ""))
            extra = [f"{nm} (seen {c[0]}×)" for nm, c in seen.items() if nm not in {x[0].lower() for x in mme}]
            txt = f"{m['name']} drops — MME: " + (", ".join(parts) if parts else "nothing listed")
            if extra:
                txt += "  ·  also seen after your kills: " + ", ".join(extra[:10])
            txt += f"  ·  your kills counted: {kills}"
            drops.configure(text=txt)
        t.bind("<<TreeviewSelect>>", show_drops, add="+")

        def edit(_e=None):
            sel = t.selection()
            if not sel:
                return
            m = self.s.world.monsters.get(int(sel[0])) or self.s.world.monsters.get(sel[0])
            if m:
                MonsterSpellDialog(self, self.app, m)
                fill(v.get())
                t.selection_set(sel[0]) if t.exists(sel[0]) else None
        t.bind("<Double-1>", edit)

        def set_att(att):
            # Enemy / Neutral / Friend, as on MegaMUD's monster list (0.8.208, Dan): beats MME's alignment
            sel = list(t.selection())
            for iid in sel:
                m = self.s.world.monsters.get(int(iid))
                if m:
                    self._scoped_set("monster_attitude", m["name"], att, att or "default (MME alignment)")
            fill(v.get())
            for iid in sel:
                if t.exists(iid):
                    t.selection_add(iid)

        def set_order(o):
            # attack first / last when it's in a room with other monsters (Dan, 2026-11-24: storm commander,
            # storm giant king — non-hostile bosses — last, the little guys first)
            sel = list(t.selection())
            for iid in sel:
                m = self.s.world.monsters.get(int(iid))
                if m:
                    self._scoped_set("monster_order", m["name"], o, f"attack {o or 'in the normal order'}")
            fill(v.get())
            for iid in sel:
                if t.exists(iid):
                    t.selection_add(iid)

        menu = tk.Menu(t, tearoff=0)
        menu.add_command(label="Enemy — attack it", command=lambda: set_att("enemy"))
        menu.add_command(label="Neutral — leave it alone unless it attacks", command=lambda: set_att("neutral"))
        menu.add_command(label="Friend — never start a fight with it", command=lambda: set_att("friend"))
        menu.add_command(label="Run — leave the room when it's there", command=lambda: set_att("run"))
        menu.add_command(label="Passive — kill them one at a time, rest with them here (only fight if provoked)",
                         command=lambda: set_att("passive"))
        menu.add_command(label="Default (MME's alignment)", command=lambda: set_att(None))
        menu.add_separator()
        menu.add_command(label="Attack first — before the others in the room", command=lambda: set_order("first"))
        menu.add_command(label="Attack last — clear the others first", command=lambda: set_order("last"))
        menu.add_command(label="Normal attack order", command=lambda: set_order(None))
        menu.add_separator()
        menu.add_command(label="Choose its spell…", command=edit)

        def popup(e):
            iid = t.identify_row(e.y)
            if iid and iid not in t.selection():
                t.selection_set(iid)
            if t.selection():
                menu.tk_popup(e.x_root, e.y_root)
        t.bind("<Button-3>", popup)
        att_bar = ttk.Frame(f)
        att_bar.pack(fill="x", before=drops)
        ttk.Label(att_bar, text="Attitude:").pack(side="left")
        for lbl, att in (("Enemy", "enemy"), ("Neutral", "neutral"), ("Friend", "friend"), ("Run", "run"),
                         ("Passive", "passive"), ("Default", None)):
            ttk.Button(att_bar, text=lbl, command=lambda a=att: set_att(a)).pack(side="left", padx=(4, 0))
        ttk.Label(att_bar, text="  (right-click works too · '@enemy <name>' remotely)",
                  style="Muted.TLabel").pack(side="left")
        ord_bar = ttk.Frame(f)
        ord_bar.pack(fill="x", before=drops, pady=(4, 0))
        ttk.Label(ord_bar, text="Attack order:").pack(side="left")
        for lbl, o in (("First", "first"), ("Last", "last"), ("Normal", None)):
            ttk.Button(ord_bar, text=lbl, command=lambda a=o: set_order(a)).pack(side="left", padx=(4, 0))

        def send_party():
            # Dan, 12-13: three MudPilots scripting the nanati — set the order on one, push it to the others
            # (Dan, 12-13: "asking what loop we're doing and basing the 'area' on just the loop")
            mp = current_loop(self.s)
            loops = [p_ for p_ in (self.s.paths or []) if p_.is_loop]
            if mp is not None and not messagebox.askyesno(
                    "Send to party", f"Send the attack order for the monsters on '{mp.title}'?\n\n"
                                     "No = pick another loop.", parent=self):
                mp = None
            if mp is None:
                mp = pick_loop(self, loops)
                if mp is None:
                    return
            if not getattr(mp, "resolved", False):
                messagebox.showinfo("Send to party", f"'{mp.title}' isn't matched to MME's map, so its rooms (and "
                                                     "monsters) aren't known.", parent=self)
                return
            names = loop_monsters(self.s, mp)
            if not names:
                messagebox.showinfo("Send to party", f"MME lists no monsters on '{mp.title}'.", parent=self)
                return
            n, out = send_order(self.s, names, label=mp.title)
            if n is None:
                messagebox.showinfo("Send to party", out, parent=self)
                return
            self.s.log(f"Attack order sent to the party: {out}")
            messagebox.showinfo("Send to party", f"Sent to {n} party member(s): {out}", parent=self)
        # (12-13: packed after the long hint it fell off the edge of a narrow window — the button goes first now)
        ttk.Button(ord_bar, text="Send a loop's order to party…", command=send_party).pack(side="left", padx=(12, 0))
        ttk.Label(ord_bar, text="  (when it's in a room with other monsters: e.g. a boss that doesn't attack you, last)",
                  style="Muted.TLabel").pack(side="left")
        fill("")
        return f

    def _attitude(self, m) -> str:
        att = GR.eff(self.s.settings, "monster_attitude").get((m.get("name") or "").lower())
        if att:
            nm = (m.get("name") or "").lower()
            if not GR.source(self.s.settings, "monster_attitude", nm) and \
                    GR.SHIPPED.get("monster_attitude", {}).get(nm) == att:
                return att.capitalize() + " (MudPilot's default)"
            return att.capitalize() + self._tag("monster_attitude", m.get("name") or "")
        try:
            return "" if self.s.bot.hostile(m) else "(not hostile)"
        except Exception:
            return ""

    def _mon_choice(self, m) -> str:
        ov = self.s.bot.monster_spell(m)
        if ov is None:
            return ""
        return ov or "melee only"

    def _items(self, nb):
        f = ttk.Frame(nb, padding=8)
        cols = ("#", "Name", "Get", "Slot", "Type", "Notes")
        tf, t = _tree(f, cols, (50, 220, 90, 80, 90, 320))
        t.configure(selectmode="extended")
        gear = getattr(self.s.world, "gear", {}) or {}
        cfg = self.s.settings

        def rules():
            """The Loot tab's item rules ('rope and grapple: get, max 1') — what the Get column shows and sets."""
            out = {}
            for ln in GR.eff(cfg, "item_rules"):      # (this character's, the board's and every character's)
                if ":" in ln:
                    k, v = ln.split(":", 1)
                    out[k.strip().lower()] = v.strip()
            return out

        def get_text(spec):
            t_ = get_text0(spec)
            if "stash" in [x.strip() for x in re.split(r"[,;]", (spec or "").lower())]:
                return (t_ + ", stash") if t_ else "stash"
            return t_

        def get_text0(spec):
            sp = (spec or "").lower()
            if "never" in sp:
                return "never"
            if "drop" in [x.strip() for x in re.split(r"[,;]", sp)]:
                return "drop"
            m = re.search(r"max\s+(\d+)", sp)
            if "get" in sp:
                return f"auto, max {m.group(1)}" if m else "auto"
            return f"max {m.group(1)}" if m else ""

        mine_only = tk.BooleanVar(value=False)

        def fill(q=""):
            t.delete(*t.get_children())
            q = q.strip().lower()
            rs = rules()
            only = q in ("auto", "auto-get", "get")
            only_st = q in ("stash", "auto-stash")
            only_ed = q in ("edited", "added", "my items")
            n = 0
            for num, g in sorted((getattr(self.s.world, "gear", {}) or {}).items()):     # (this board's — ui2 12-20)
                nm = g.get("name") or ""
                if mine_only.get() and not rs.get(nm.lower()):
                    continue                           # (a player's ask, 12-12: like Monsters' 'Only monsters I've set…')
                ed = "added by you" if IE.is_added(self.s.world, num) else \
                    ("edited" if IE.is_edited(self.s.world, num) else "")
                if only_ed:
                    if not ed:
                        continue
                elif only_st:
                    if "stash" not in rs.get(nm.lower(), "").lower():
                        continue
                elif only:
                    if "get" not in rs.get(nm.lower(), ""):
                        continue
                elif q and q not in nm.lower():
                    continue
                try:
                    note = G.describe(self.s.world, g)
                except Exception:
                    note = ""
                if ed:
                    note = f"✎ {ed} · {note}" if note else f"✎ {ed}"
                gt = get_text(rs.get(nm.lower()))
                t.insert("", "end", iid=str(num), values=(num, nm, gt + (self._tag("item_rules", nm) if gt else ""),
                                                          G.WORN_SLOT.get(int(g.get("Worn") or 0), ""),
                                                          IE.ITEM_TYPES.get(int(g.get("ItemType") if g.get("ItemType") is not None else -1),
                                                                          "item").lower(), note))
                n += 1
                if n >= 10000:                         # (was 2000 — Paradigm has 2,748 items, the rest never showed)
                    break
            _sort(t, None, again=True)                 # keep the column sort while typing in Find

        def set_rule(kind):
            """MegaMUD's item flags (Dan, 2026-11-01: everybody's coming from MegaMUD — set it in Game Data → Items):
            auto-get, auto-get up to N, never pick up, or back to normal."""
            names = [t.set(i, "Name") for i in t.selection()]
            if not names:
                return
            spec = {"auto": "get", "never": "never", "clear": "", "drop": "drop"}.get(kind)
            if kind == "max":
                n = simpledialog.askinteger("Auto-get", "Pick up until you have how many?", parent=self, minvalue=1,
                                            maxvalue=999, initialvalue=1)
                if not n:
                    return
                spec = f"get, max {n}"
            rs = rules()
            stashed = {x.lower() for x in names if kind not in ("clear", "never", "drop") and
                       "stash" in [p.strip() for p in re.split(r"[,;]", rs.get(x.lower(), "").lower())]}
            for x in names:
                self._scoped_set("item_rules", x, (spec + (", stash" if x.lower() in stashed else "")) if spec else None,
                                 get_text(spec) or "normal")
            if spec and "get" in spec and not cfg.auto_loot:
                cfg.auto_loot = True                   # (looting has to be on for it to pick anything up)
                cfg.save()
            fill_sel()
            try:
                self.s.log(f"Game Data → Items: {', '.join(names)} → {get_text(spec) or 'normal'}")
            except Exception:
                pass

        def fill_sel():
            rs = rules()
            for i in t.selection():
                nm_ = t.set(i, "Name")
                gt = get_text(rs.get(nm_.lower()))
                t.set(i, "Get", gt + (self._tag("item_rules", nm_) if gt else ""))

        def toggle_stash():
            """0.8.200 (Dan): per item, hide it in the stash room as well as picking it up — the cudgels, not the
            ears. Ticks on for the selection, or off if they're all on already. Turning it on picks it up too."""
            names = [t.set(i, "Name") for i in t.selection()]
            if not names:
                return
            rs = rules()

            def parts(x):
                return [p.strip() for p in re.split(r"[,;]", rs.get(x.lower(), "")) if p.strip()]
            on = not all("stash" in [p.lower() for p in parts(x)] for x in names)
            for x in names:
                ps = [p for p in parts(x) if p.lower() not in ("stash", "never")]
                if on:
                    if not any(p.lower() == "get" for p in ps):
                        ps.insert(0, "get")
                    ps.append("stash")
                self._scoped_set("item_rules", x, ", ".join(ps) if ps else None,
                                 f"auto-stash {'on' if on else 'off'}")
            if on and not cfg.auto_loot:
                cfg.auto_loot = True
                cfg.save()
            fill_sel()
            try:
                self.s.log(f"Game Data → Items: {', '.join(names)} → auto-stash {'on' if on else 'off'}"
                                 + ("" if not on or cfg.stash_room or cfg.loop_stash or cfg.party_stash_room or cfg.stash_loop_start else
                                    " (no stash room set yet: Loot tab, Paths → More, or a member's @stash)"))
            except Exception:
                pass

        def edit(add=False):
            """The item editor (Dan, 12-29): add an item the map hasn't got, or change one's details."""
            from .itemeditor import ItemEditor
            sel = t.selection()
            if not add and len(sel) != 1:
                messagebox.showinfo("Items", "Select one item to edit.", parent=self)
                return

            def saved(num):
                fill(_v.get())
                if num is not None and t.exists(str(num)):
                    t.selection_set(str(num))
                    t.see(str(num))
            ItemEditor(self, self.app, None if add else int(sel[0]), on_saved=saved,
                       name=(_v.get().strip() if add and _v.get().strip().lower() not in
                             ("auto", "auto-get", "get", "stash", "auto-stash", "edited", "added", "my items")
                             else ""))

        bar, _v = _search_bar(f, fill)
        bar.pack(fill="x")
        ttk.Button(bar, text="Add item…", command=lambda: edit(True)).pack(side="left", padx=(12, 0))
        ttk.Button(bar, text="Edit item…", command=edit).pack(side="left", padx=4)
        ttk.Checkbutton(bar, text="Only items I've set auto-get, stash, never or max for", variable=mine_only,
                        command=lambda: fill(_v.get())).pack(side="left", padx=12)
        self._scope_bar(f, lambda: fill(_v.get())).pack(fill="x", pady=(4, 0))
        tf.pack(fill="both", expand=True, pady=6)
        bb = ttk.Frame(f)
        bb.pack(fill="x")
        ttk.Button(bb, text="Auto-get", command=lambda: set_rule("auto")).pack(side="left")
        ttk.Button(bb, text="Auto-get up to…", command=lambda: set_rule("max")).pack(side="left", padx=4)
        ttk.Button(bb, text="Never get", command=lambda: set_rule("never")).pack(side="left")
        ttk.Button(bb, text="Normal", command=lambda: set_rule("clear")).pack(side="left", padx=4)
        ttk.Button(bb, text="Auto-stash", command=toggle_stash).pack(side="left")
        # (Dan 12-13: books a room command hands you — 'pull book' — fill the pack; drop them as they come)
        ttk.Button(bb, text="Drop", command=lambda: set_rule("drop")).pack(side="left", padx=4)
        ttk.Label(bb, text="select items (Ctrl/Shift for several) · Auto-stash = get it and hide it in the stash room "
                           "· Drop = never pick it up, drop it when it's in your pack · find 'auto', 'stash' or "
                           "'edited' lists them · right-click → Edit item",
                  style="Muted.TLabel").pack(side="left", padx=8)
        t.bind("<Double-1>", lambda e: set_rule("clear" if t.set(t.focus(), "Get") else "auto") if t.focus() else None)
        menu = tk.Menu(t, tearoff=0)
        menu.add_command(label="Edit item…", command=edit)
        menu.add_command(label="Add item…", command=lambda: edit(True))

        def popup(e):
            row = t.identify_row(e.y)
            if row:
                t.selection_set(row)
                t.focus(row)
            menu.tk_popup(e.x_root, e.y_root)
        t.bind("<Button-3>", popup)
        if not gear:
            ttk.Label(f, text="No item data yet — re-import this board's MME file.", style="Muted.TLabel").pack(anchor="w")
        fill()
        return f

    def _spells(self, nb):
        f = ttk.Frame(nb, padding=8)
        cols = ("Short", "Name", "Level", "Mana", "Kind", "Element", "Class")
        tf, t = _tree(f, cols, (60, 200, 50, 60, 80, 80, 120), height=12)
        cfg = self.s.settings
        from .spells import describe, apply_mana_overrides

        def mana_text(sp):
            m, mme = int(sp.get("ManaCost") or 0), sp.get("_mme_mana")
            return f"{m}*" if mme is not None and mme != m else str(m)

        def fill(q=""):
            t.delete(*t.get_children())
            q = q.strip().lower()
            for num, sp in sorted(self.s.world.spells.items()):
                nm = sp.get("Name", "")
                if q and q not in nm.lower() and q != (sp.get("Short") or "").lower():
                    continue
                t.insert("", "end", iid=str(num), values=(sp.get("Short", ""), nm, sp.get("ReqLevel", ""), mana_text(sp),
                                                          spell_kind(sp) or ("attack" if is_attack_spell(sp) else ""),
                                                          ELEMENTS.get(int(sp.get("AttType") or -1), "") if is_attack_spell(sp) else "",
                                                          sp.get("Learned From", "")))

        info = tk.Text(f, height=9, wrap="word", borderwidth=0)
        try:
            info.configure(background=self.app.term.cget("background"), foreground="#e0e0e0")
        except Exception:
            pass

        def show(_e=None):
            sel = t.selection()
            sp = self.s.world.spells.get(int(sel[0])) if sel else None
            info.configure(state="normal")
            info.delete("1.0", "end")
            if sp:
                info.insert("1.0", describe(self.s.world, sp, self.s.state.level or cfg.char_level or 0))
            info.configure(state="disabled")

        def set_mana(reset=False):
            """Your own mana cost: a low character casts (and so engages, and earns its share) without the mana
            for it — the spell just never goes off (Dan, 2026-11-01, power-levelling)."""
            sel = t.selection()
            if not sel:
                return
            sp = self.s.world.spells.get(int(sel[0]))
            if not sp:
                return
            ov = dict(cfg.spell_mana or {})
            if reset:
                ov.pop(str(sel[0]), None)
            else:
                n = simpledialog.askinteger("Mana cost", f"Mana cost for {sp.get('Name')} "
                                            f"(MME says {sp.get('_mme_mana', sp.get('ManaCost'))}; 0 = cast it whatever "
                                            "your mana):", parent=self, minvalue=0, maxvalue=9999,
                                            initialvalue=int(sp.get("ManaCost") or 0))
                if n is None:
                    return
                ov[str(sel[0])] = n
            cfg.spell_mana = ov
            cfg.save()
            apply_mana_overrides(self.s.world, ov)
            t.set(sel[0], "Mana", mana_text(sp))
            show()
            try:
                self.app.add_log(f"Game Data → Spells: {sp.get('Name')} mana {sp.get('ManaCost')}"
                                 + (" (MME's again)" if reset else ""))
            except Exception:
                pass

        bar, _v = _search_bar(f, fill)
        bar.pack(fill="x")
        tf.pack(fill="both", expand=True, pady=6)
        bb = ttk.Frame(f)
        bb.pack(fill="x")
        ttk.Button(bb, text="Set mana cost…", command=set_mana).pack(side="left")
        ttk.Button(bb, text="MME's cost", command=lambda: set_mana(True)).pack(side="left", padx=4)
        ttk.Label(bb, text="click a spell for what it does · * = your own mana cost (0 = cast it even without the "
                           "mana — it engages, the spell just doesn't go off)", style="Muted.TLabel").pack(side="left", padx=8)
        info.pack(fill="x", pady=(6, 0))
        t.bind("<<TreeviewSelect>>", show)
        t.bind("<Double-1>", lambda e: set_mana())
        fill()
        return f

    # ------------------------------------------------------------ rooms
    def _rooms(self, nb):
        f = ttk.Frame(nb, padding=8)
        cols = ("Map/Room", "Name", "Stop before boss", "Exits", "Hash")
        tf, t = _tree(f, cols, (80, 240, 200, 230, 80))
        cfg = self.s.settings

        # (ui2 hunt 12-20: self.s.world, not the map the window opened with — after a board switch this tab
        #  searched, named and walked to the old board's rooms)
        def room_bosses(k):
            # 0.8.227.8 (Dan: "I'd like the box to be able to be unticked as the character gets bigger and wants to
            # just roll right in"): the room's bosses, with the same Stop list as the Bosses tab (boss_no_stop)
            return [b for b in (self.s.world.bosses_by_room().get(k) or []) if b.get("exp", 0) > 0]

        def stop_txt(k):
            bs = room_bosses(k)
            if not bs:
                return ""
            skip = {n.strip().lower() for n in (cfg.boss_no_stop or [])}
            names = ", ".join(sorted({b["name"] for b in bs}))
            return ("☐ " if all(b["name"].lower() in skip for b in bs) else "☑ ") + names

        def fill(q=""):
            t.delete(*t.get_children())
            q = q.strip()
            if q.lower() == "bosses":
                hits = sorted(k for k in self.s.world.bosses_by_room() if room_bosses(k) and self.s.world.room(k))
                for k in hits:
                    r = self.s.world.room(k)
                    t.insert("", "end", iid=f"{k[0]}/{k[1]}", values=(f"{k[0]}/{k[1]}", r.name, stop_txt(k), "", ""))
                return
            if len(q) < 2:
                return
            hits = []
            if "/" in q:
                try:
                    a, b = (int(x) for x in q.split("/", 1))
                    if self.s.world.room((a, b)):
                        hits = [(a, b)]
                except ValueError:
                    pass
            if not hits:
                ql = q.lower()
                hits = [k for k, r in self.s.world.rooms.items() if ql in r.name.lower()][:500]
            for k in sorted(hits):
                r = self.s.world.room(k)
                ex = ", ".join(f"{d.lower()}→{e.to[0]}/{e.to[1]}" if e.to else d.lower() for d, e in r.exits.items())
                h = r.mega_hash or ""
                t.insert("", "end", iid=f"{k[0]}/{k[1]}", values=(f"{k[0]}/{k[1]}", r.name, stop_txt(k), ex, h))
        bar, var = _search_bar(f, fill, "Find room (name or map/room, or 'bosses')")

        def toggle_stop(k):
            bs = room_bosses(k)
            if not bs:
                return
            names = {b["name"].lower() for b in bs}
            lst = list(cfg.boss_no_stop or [])
            if any(n.lower() in names for n in lst):          # unticked: tick again (stop before it)
                lst = [n for n in lst if n.lower() not in names]
                on = True
            else:
                lst += sorted({b["name"] for b in bs})
                on = False
            cfg.boss_no_stop = lst
            cfg.save()
            self.s.log(("Stopping before " if on else "Walking straight in on ") + ", ".join(sorted({b["name"] for b in bs}))
                       + f" ({k[0]}/{k[1]})")
            iid = f"{k[0]}/{k[1]}"
            if t.exists(iid):
                t.set(iid, "Stop before boss", stop_txt(k))
            try:
                self.app.refresh_bosses()
            except Exception:
                pass

        def click(e):
            if t.identify_region(e.x, e.y) != "cell" or t.column(t.identify_column(e.x), "id") != "Stop before boss":
                return None
            iid = t.identify_row(e.y)
            if iid:
                toggle_stop(tuple(int(x) for x in iid.split("/")))
                return "break"
            return None
        t.bind("<Button-1>", click, add="+")
        bar.pack(fill="x")
        tf.pack(fill="both", expand=True, pady=6)
        act = ttk.Frame(f)
        act.pack(fill="x")
        def sel():
            s = t.selection()
            return tuple(int(x) for x in s[0].split("/")) if s else None
        def go():
            k = sel()
            if k:
                self.app.goto_room(k)
        def here():
            k = sel()
            if k:
                self.s.state.set_room(k)
                self.s.log(f"Location set by hand: {k[0]}/{k[1]} {getattr(self.s.world.room(k), 'name', '')}")
        def relearn():
            self.s.state.candidates = []
            b = self.s.bot
            b._locate_failed, b._locate_at, b._unsure_since = 0, 0.0, time.time() - 10
            self.s.send("")
            self.s.log("Relearning where you are…")
        ttk.Button(act, text="Go there", command=go).pack(side="left")
        ttk.Button(act, text="I'm here", command=here).pack(side="left", padx=4)
        ttk.Button(act, text="Relearn current room", command=relearn).pack(side="left")
        def camp():
            k = sel()
            if k:
                self.s.log(self.s.lair_camp.add(k))   # Paths → Camp lairs (0.8.201)
        ttk.Button(act, text="Add to Camp lairs", command=camp).pack(side="left", padx=4)
        ttk.Button(act, text="Show current room", command=lambda: var.set(
            f"{self.s.state.room[0]}/{self.s.state.room[1]}" if self.s.state.room else "")).pack(side="left", padx=4)
        ttk.Button(act, text="Boss rooms", command=lambda: var.set("bosses")).pack(side="left", padx=4)
        ttk.Label(f, text="Rooms come from this board's MME file. \"Relearn\" makes MudPilot work out the room again "
                          "(look, then your board's locate command if needed). Click a boss room's ☑ to walk straight "
                          "in on that boss from now on (☐), and again to stop before it.", style="Muted.TLabel",
                  wraplength=760).pack(anchor="w", pady=(6, 0))
        return f

    # ------------------------------------------------------------ paths
    def _paths(self, nb):
        f = ttk.Frame(nb, padding=8)
        cols = ("Name", "Kind", "Steps", "From", "To")
        tf, t = _tree(f, cols, (220, 60, 50, 200, 200))
        shown = {}                   # iid → the path that row shows
        def rname(k):
            r = self.s.world.room(k) if k else None
            return f"{k[0]}/{k[1]} {r.name}" if r else "?"
        def fill(q=""):
            t.delete(*t.get_children())
            shown.clear()
            q = q.strip().lower()
            for i, mp in enumerate(self.s.paths):
                a = mp.steps[0].room if mp.steps else None
                b = mp.steps[-1].room if mp.steps else None
                loop = bool(mp.steps) and a == b or getattr(mp, "is_loop", False)
                txt = " ".join((mp.title, rname(a), rname(b))).lower()
                if q and q not in txt:
                    continue
                t.insert("", "end", iid=str(i), values=(mp.title, "loop" if loop else "path", len(mp.steps), rname(a), rname(b)))
                shown[str(i)] = mp
        bar, _v = _search_bar(f, fill, "Find path / loop (name or room)")
        bar.pack(fill="x")
        tf.pack(fill="both", expand=True, pady=6)
        act = ttk.Frame(f)
        act.pack(fill="x")
        def chosen():
            # (ui2 hunt 12-20: was self.s.paths[row number] — once the list changed under an open window (a path
            #  deleted or imported, another board) Run started a different path than the one picked, or IndexError)
            s_ = t.selection()
            return shown.get(s_[0]) if s_ else None
        def run(loop):
            mp = chosen()
            if mp:
                if mp.steps and mp.steps[0].room and self.s.state.room and not any(x.room == self.s.state.room for x in mp.steps):
                    self.s.bot.goto(mp.steps[0].room, then=mp, ask=getattr(self.app, 'ask_route', None))
                else:
                    self.s.bot.start_path(mp, loop=loop)
        ttk.Button(act, text="Run", command=lambda: run(False)).pack(side="left")
        ttk.Button(act, text="Run as loop", command=lambda: run(True)).pack(side="left", padx=4)
        ttk.Button(act, text="Import .mp…", command=lambda: (self.app.import_mp_files(), fill())).pack(side="left")
        fill()
        return f

    # ------------------------------------------------------------ macros
    # ------------------------------------------------------------ messages (MegaMUD Messages file)
    def _messages(self, nb):
        from . import messagerules as MR
        f = ttk.Frame(nb, padding=8)
        top = ttk.Frame(f)
        top.pack(fill="x")
        bar, self.ms_find = _search_bar(top, lambda q: self.ms_fill())
        bar.pack(side="left")
        ttk.Checkbutton(top, text="Use message rules", variable=self.app._var("message_rules_on")).pack(side="left", padx=12)
        self.ms_all = tk.BooleanVar(value=False)
        ttk.Checkbutton(top, text="Show entries that do nothing too", variable=self.ms_all,
                        command=self.ms_fill).pack(side="left")
        body = ttk.Frame(f)
        body.pack(fill="both", expand=True, pady=6)
        cols = ("Name", "Means", "Do", "Reply", "Message", "Wears off with")
        tf, self.ms_tree = _tree(body, cols, (100, 120, 90, 70, 220, 160), height=12)
        side = ttk.Frame(body)
        side.pack(side="right", fill="y", padx=(8, 0))
        tf.pack(side="left", fill="both", expand=True)
        self.ms_tree.bind("<Double-1>", lambda e: self.ms_edit())
        for txt, fn in (("New…", lambda: self.ms_edit(new=True)), ("Edit…", self.ms_edit), ("Remove", self.ms_remove),
                        ("Import MegaMUD file…", self.ms_import), ("Make them mine", self.ms_own)):
            ttk.Button(side, text=txt, command=fn, width=20).pack(pady=2)
        rv = ttk.LabelFrame(f, text="Needs review: death lines MudPilot didn't know (seen just before the exp)", padding=6)
        rv.pack(fill="x")
        self.ms_review = tk.Listbox(rv, height=4, background="#0f1318", foreground="#e0e6ef", borderwidth=0)
        self.ms_review.pack(side="left", fill="x", expand=True)
        ttk.Button(rv, text="Clear", command=self.ms_review_clear).pack(side="left", padx=6)
        self.ms_note = ttk.Label(f, text="", style="Muted.TLabel", wraplength=860, justify="left")
        self.ms_note.pack(anchor="w")
        self.ms_fill()
        return f

    def ms_fill(self):
        from . import messagerules as MR
        m = self.s.msgrules
        t = self.ms_tree
        t.delete(*t.get_children())
        q = self.ms_find.get().strip().lower()
        for i, r in enumerate(m.rules):
            if not self.ms_all.get() and not MR.does_something(r):
                continue
            if q and q not in r["name"].lower() and q not in r["start"].lower():
                continue
            means = ", ".join(n.replace("_", " ") for b, n in MR.BITS.items() if r["mask"] & b)
            if r["mask"] & MR.F_ENDS_COMBAT:
                means += (", " if means else "") + "ends combat"
            if r["mask"] & MR.F_FAILED:
                means += (", " if means else "") + "last action failed"
            do = MR.MODES.get(r["mode"], str(r["mode"])) if r["mode"] else ""
            reply = (r.get("resp") or "").replace("^M", " ⏎ ").strip()
            if r.get("bundled") and (reply or r["mode"] in (3, 4, 6)):
                reply = ("(off) " + reply) if reply else reply
                do = ("(off) " + do) if r["mode"] in (3, 4, 6) else do
            t.insert("", "end", iid=str(i), values=(r["name"], means, do, reply, r["start"], r.get("end", "")))
        bundled = any(r.get("bundled") for r in m.rules)
        self.ms_note.configure(text=(
            f"{len(m.rules)} entries, {len(m.active)} that do something. "
            + ("These are the shipped MegaMUD messages: conditions work, but their replies and hang-ups are off "
               "(they were someone else's choices). Import your own MegaMUD Messages file, or press Make them mine "
               "to switch them all on." if bundled else "Your own messages file (data\\messages.md).")))
        self.ms_review.delete(0, "end")
        for rv in reversed(m.review[-50:]):
            self.ms_review.insert("end", f"{rv['line']}   — {rv.get('monster') or '?'} ×{rv['n']}")

    def _ms_sel(self):
        sel = self.ms_tree.selection()
        return int(sel[0]) if sel else None

    def ms_remove(self):
        i = self._ms_sel()
        if i is None:
            return
        m = self.s.msgrules
        del m.rules[i]
        m.save(); m.compile(); self.ms_fill()

    def ms_import(self):
        path = filedialog.askopenfilename(parent=self, title="MegaMUD Messages file",
                                          filetypes=[("MegaMUD messages", "*.md *.txt *.msg"), ("All files", "*.*")])
        if not path:
            return
        replace = messagebox.askyesno("Import", "Replace the current list with this file?\n\n"
                                                "No = add the new entries to it.", parent=self)
        try:
            n = self.s.msgrules.import_file(path, replace=replace)
        except OSError as ex:
            messagebox.showerror("Import", str(ex), parent=self)
            return
        messagebox.showinfo("Import", f"{n} entries read.", parent=self)
        self.ms_fill()

    def ms_own(self):
        m = self.s.msgrules
        for r in m.rules:
            r.pop("bundled", None)
        m.save(); m.compile(); self.ms_fill()

    def ms_review_clear(self):
        self.s.msgrules.review = []
        self.s.msgrules.save_review()
        self.ms_fill()

    def ms_edit(self, new=False):
        from . import messagerules as MR
        m = self.s.msgrules
        i = None if new else self._ms_sel()
        if not new and i is None:
            return
        r = {"name": "", "mask": 0, "mode": 0, "resp": "", "start": "", "end": ""} if new else dict(m.rules[i])
        d = tk.Toplevel(self)
        d.title("Message rule")
        d.transient(self.winfo_toplevel())
        d.grab_set()
        fr = ttk.Frame(d, padding=12)
        fr.pack(fill="both", expand=True)
        v = {k: tk.StringVar(value=str(r.get(k) or "")) for k in ("name", "start", "end", "resp")}
        for row, (lbl, k, w) in enumerate((("Name", "name", 30), ("Message", "start", 64),
                                           ("Wears off with (optional)", "end", 64),
                                           ("Reply (^M = Enter)", "resp", 40))):
            ttk.Label(fr, text=lbl).grid(row=row, column=0, sticky="w", pady=2)
            ttk.Entry(fr, textvariable=v[k], width=w).grid(row=row, column=1, sticky="w", pady=2)
        ttk.Label(fr, text="{target}, {dmg} … match anything", style="Muted.TLabel").grid(row=4, column=1, sticky="w")
        bits = ttk.LabelFrame(fr, text="It means", padding=6)
        bits.grid(row=5, column=0, columnspan=2, sticky="we", pady=6)
        bv = {}
        allbits = dict(MR.BITS)
        allbits.update({MR.F_ENDS_COMBAT: "ends combat", MR.F_FAILED: "last action failed",
                        MR.F_ANYWHERE: "find anywhere in the line", MR.F_CONVO: "also in conversations",
                        MR.F_DISABLED: "disabled"})
        for j, (b, name) in enumerate(allbits.items()):
            bv[b] = tk.BooleanVar(value=bool(r["mask"] & b))
            ttk.Checkbutton(bits, text=name.replace("_", " "), variable=bv[b]).grid(row=j // 4, column=j % 4, sticky="w")
        ttk.Label(fr, text="Then").grid(row=6, column=0, sticky="w")
        mv = tk.StringVar(value=MR.MODES.get(r["mode"], "nothing"))
        ttk.Combobox(fr, textvariable=mv, values=list(MR.MODES.values()), state="readonly", width=26).grid(
            row=6, column=1, sticky="w")

        def ok():
            if not v["start"].get().strip():
                messagebox.showinfo("Message rule", "The message can't be empty.", parent=d)
                return
            rr = {"name": v["name"].get().strip() or "rule", "start": v["start"].get().strip(),
                  "end": v["end"].get().strip(), "resp": v["resp"].get().strip(),
                  "mask": sum(b for b, var in bv.items() if var.get()),
                  "mode": next((k for k, t in MR.MODES.items() if t == mv.get()), 0)}
            if new:
                m.rules.append(rr)
            else:
                m.rules[i] = rr
            m.save(); m.compile()
            d.destroy()
        b = ttk.Frame(fr)
        b.grid(row=7, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(b, text="OK", style="Accent.TButton", command=ok).pack(side="left", padx=4)
        ttk.Button(b, text="Cancel", command=d.destroy).pack(side="left")
        d.wait_window()
        self.ms_fill()

    def _macros(self, nb):
        f = ttk.Frame(nb, padding=8)
        body = ttk.Frame(f)
        body.pack(fill="both", expand=True)
        cols = ("Key", "Macro", "Use")
        tf, self.m_tree = _tree(body, cols, (110, 380, 60))
        tf.pack(side="left", fill="both", expand=True)
        self.m_tree.bind("<Double-1>", lambda e: self.m_edit())
        side = ttk.Frame(body)
        side.pack(side="left", fill="y", padx=(8, 0))
        for txt, fn in (("New…", lambda: self.m_edit(new=True)), ("Modify…", self.m_edit), ("Remove", self.m_remove)):
            ttk.Button(side, text=txt, command=fn, width=12).pack(pady=2)
        ttk.Checkbutton(f, text="Number pad runs macros (turn off to type digits with it)",
                        variable=self.app._var("keypad_macros")).pack(anchor="w", pady=(6, 0))
        ttk.Label(f, text="^M means Enter: \"n^Ml n^M\" walks north then looks north. Text after the last ^M is left in "
                          "the input box for you to finish. Char = this character only; Def = every character. "
                          "Keys: F-keys (Shift/Ctrl too), the number pad, Ctrl+a letter (use \"Press a key…\"), "
                          "Home/End/Insert. A macro can send an alias (\"bs^M\"). F1, Ctrl+S, Page Up/Down are "
                          "MudPilot's own.",
                  style="Muted.TLabel", wraplength=760).pack(anchor="w")
        self.m_fill()
        return f

    def m_fill(self):
        self.m_tree.delete(*self.m_tree.get_children())
        for k, txt, use in self.s.macros.table():
            self.m_tree.insert("", "end", iid=k, values=(k, txt, use))

    def m_remove(self):
        s_ = self.m_tree.selection()
        if s_:
            use = self.m_tree.set(s_[0], "Use")
            self.s.macros.remove(s_[0], use)
            self.m_fill()

    def m_edit(self, new=False):
        key, txt, use = "F1", "", "Char"
        if not new:
            s_ = self.m_tree.selection()
            if not s_:
                return
            key, txt, use = s_[0], self.m_tree.set(s_[0], "Macro"), self.m_tree.set(s_[0], "Use")
        d = tk.Toplevel(self)
        d.title("Macro")
        d.transient(self.winfo_toplevel())
        d.grab_set()
        fr = ttk.Frame(d, padding=12)
        fr.pack(fill="both", expand=True)
        kv, tv, uv = tk.StringVar(value=key), tk.StringVar(value=txt), tk.StringVar(value=use)
        ttk.Label(fr, text="Key").grid(row=0, column=0, sticky="w")
        kr = ttk.Frame(fr)
        kr.grid(row=0, column=1, sticky="w", pady=3)
        from .macros import FREE_KEYS, RESERVED_KEYS
        ttk.Combobox(kr, textvariable=kv, values=FREE_KEYS, width=16).pack(side="left")
        cap = ttk.Button(kr, text="Press a key…")
        cap.pack(side="left", padx=6)

        def capture():
            # pMUD's Capture: the next key you press (with Ctrl / Shift) becomes the macro key
            import sys
            from .macros import key_name
            cap.configure(text="…press it now")
            def got(e):
                win = sys.platform.startswith("win")
                nm = key_name(e.keysym, e.keycode, e.state, win, extended=bool(e.state & 0x40000) if win else True)
                if e.keysym in ("Control_L", "Control_R", "Shift_L", "Shift_R", "Alt_L", "Alt_R"):
                    return "break"
                d.unbind("<KeyPress>")
                cap.configure(text="Press a key…")
                if nm in RESERVED_KEYS:
                    messagebox.showinfo("Macro", f"MudPilot already uses {nm} for {RESERVED_KEYS[nm]} — pick "
                                                 "another key.", parent=d)
                elif nm:
                    kv.set(nm)
                else:
                    messagebox.showinfo("Macro", f"'{e.keysym}' can't be a macro key (it types) — try F-keys, the "
                                                 "number pad, Ctrl+a letter, Home/End/Insert…", parent=d)
                return "break"
            d.bind("<KeyPress>", got)
            d.focus_set()
        cap.configure(command=capture)
        ttk.Label(fr, text="Macro").grid(row=1, column=0, sticky="w")
        ttk.Entry(fr, textvariable=tv, width=48).grid(row=1, column=1, sticky="we", pady=3)
        ttk.Label(fr, text="Use").grid(row=2, column=0, sticky="w")
        ttk.Combobox(fr, textvariable=uv, values=("Char", "Def"), width=8, state="readonly").grid(row=2, column=1, sticky="w")
        prev = ttk.Label(fr, text="", style="Muted.TLabel", wraplength=420, justify="left")
        prev.grid(row=3, column=0, columnspan=2, sticky="w", pady=6)
        def show(*a):
            sends, rest = macro_split(tv.get())
            prev.configure(text="Sends: " + (" | ".join(repr(x)[1:-1] or "(Enter)" for x in sends) or "nothing")
                           + (f"\nLeaves in the input box: {rest}" if rest else ""))
        tv.trace_add("write", show)
        show()
        def ok():
            if kv.get().strip() in RESERVED_KEYS and (new or kv.get().strip() != key):
                messagebox.showinfo("Macro", f"MudPilot already uses {kv.get().strip()} for "
                                             f"{RESERVED_KEYS[kv.get().strip()]} — pick another key.", parent=d)
                return
            if not new and (kv.get() != key or uv.get() != use):
                self.s.macros.remove(key, use)
            self.s.macros.set(kv.get(), tv.get(), uv.get())
            d.destroy()
            self.m_fill()
        b = ttk.Frame(fr)
        b.grid(row=4, column=0, columnspan=2, sticky="e")
        ttk.Button(b, text="OK", style="Accent.TButton", command=ok).pack(side="left", padx=4)
        ttk.Button(b, text="Cancel", command=d.destroy).pack(side="left")
        d.wait_window()

    # ------------------------------------------------------------ aliases (0.8.201, aliases.py)
    def _aliases(self, nb):
        f = ttk.Frame(nb, padding=8)
        body = ttk.Frame(f)
        body.pack(fill="both", expand=True)
        tf, self.a_tree = _tree(body, ("Alias", "Sends"), (110, 440))
        tf.pack(side="left", fill="both", expand=True)
        self.a_tree.bind("<Double-1>", lambda e: self.a_edit())
        side = ttk.Frame(body)
        side.pack(side="left", fill="y", padx=(8, 0))
        for txt, fn in (("New…", lambda: self.a_edit(new=True)), ("Modify…", self.a_edit), ("Remove", self.a_remove)):
            ttk.Button(side, text=txt, command=fn, width=12).pack(pady=2)
        ttk.Label(f, text="Type the alias as the first word on the command line: \"bs\" → bash door. ^M or ; starts the "
                          "next command. $1 $2… are the words you type after it, $* is all of them; with no $ they go on "
                          "the end (\"k orc\" with k = kill → kill orc). Only what you type or a macro key sends expands — "
                          "never @do or other remote commands. This character only.",
                  style="Muted.TLabel", wraplength=760).pack(anchor="w", pady=(6, 0))
        self.a_fill()
        return f

    def a_fill(self):
        self.a_tree.delete(*self.a_tree.get_children())
        for k, v in sorted((self.s.settings.aliases or {}).items(), key=lambda kv: kv[0].lower()):
            self.a_tree.insert("", "end", iid=k, values=(k, v))

    def a_save(self, old, name, text):
        """Add / change an alias. Returns why it can't be saved, or None."""
        from .aliases import name_problem
        name, text = (name or "").strip(), (text or "").strip()
        st = self.s.settings
        why = name_problem(name, st.aliases, old)
        if why:
            return why
        if not text:
            return "What should it send?"
        al = {k: v for k, v in (st.aliases or {}).items() if not (old and k.lower() == old.lower())}
        al[name] = text
        st.aliases = al
        st.save()
        self.a_fill()
        return None

    def a_remove(self):
        s_ = self.a_tree.selection()
        if s_:
            st = self.s.settings
            st.aliases = {k: v for k, v in (st.aliases or {}).items() if k != s_[0]}
            st.save()
            self.a_fill()

    def a_edit(self, new=False):
        from .aliases import expand
        name, txt = "", ""
        if not new:
            s_ = self.a_tree.selection()
            if not s_:
                return
            name, txt = s_[0], (self.s.settings.aliases or {}).get(s_[0], "")
        d = tk.Toplevel(self)
        d.title("Alias")
        d.transient(self.winfo_toplevel())
        d.grab_set()
        fr = ttk.Frame(d, padding=12)
        fr.pack(fill="both", expand=True)
        nv, tv, ex = tk.StringVar(value=name), tk.StringVar(value=txt), tk.StringVar(value="")
        ttk.Label(fr, text="Alias").grid(row=0, column=0, sticky="w")
        ttk.Entry(fr, textvariable=nv, width=16).grid(row=0, column=1, sticky="w", pady=3)
        ttk.Label(fr, text="Sends").grid(row=1, column=0, sticky="w")
        ttk.Entry(fr, textvariable=tv, width=48).grid(row=1, column=1, sticky="we", pady=3)
        ttk.Label(fr, text="Try it with").grid(row=2, column=0, sticky="w")
        ttk.Entry(fr, textvariable=ex, width=24).grid(row=2, column=1, sticky="w", pady=3)
        prev = ttk.Label(fr, text="", style="Muted.TLabel", wraplength=420, justify="left")
        prev.grid(row=3, column=0, columnspan=2, sticky="w", pady=6)

        def show(*a):
            n = nv.get().strip() or "alias"
            al = dict(self.s.settings.aliases or {})
            al = {k: v for k, v in al.items() if k.lower() not in (n.lower(), (name or "").lower())}
            al[n] = tv.get()
            typed = (n + " " + ex.get()).strip()
            out = expand(typed, al, self.s.settings.command_splitter or ";")
            prev.configure(text=f"\"{typed}\" sends: " + (" | ".join(out) or "nothing"))
        for v in (nv, tv, ex):
            v.trace_add("write", show)
        show()

        def ok():
            why = self.a_save(name or None, nv.get(), tv.get())
            if why:
                messagebox.showinfo("Alias", why, parent=d)
                return
            d.destroy()
        b = ttk.Frame(fr)
        b.grid(row=4, column=0, columnspan=2, sticky="e")
        ttk.Button(b, text="OK", style="Accent.TButton", command=ok).pack(side="left", padx=4)
        ttk.Button(b, text="Cancel", command=d.destroy).pack(side="left")
        d.wait_window()


class MonsterSpellDialog:
    """Game Data → Monsters → double-click: which spell to hit this monster with."""
    def __init__(self, parent, app, m):
        from .spelltune import family
        s, cfg = app.s, app.s.settings
        d = tk.Toplevel(parent)
        d.title(f"Spell for {m['name']}")
        d.transient(parent.winfo_toplevel())
        d.grab_set()
        fr = ttk.Frame(d, padding=12)
        fr.pack(fill="both", expand=True)
        ttk.Label(fr, text=m["name"], style="Title.TLabel" if False else "TLabel",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w")
        ttk.Label(fr, text=f"{int(m.get('exp') or 0):,} exp · {m.get('hp', '?')} HP · AC/DR {m.get('ac', '?')}/{m.get('dr', '?')}"
                           f" · MR {m.get('mr', '?')}", style="Muted.TLabel").pack(anchor="w", pady=(0, 8))
        lvl = cfg.char_level or s.state.level
        sc = s.bot.spellcasting()
        rows = []
        for sp in s.spell_candidates(all_known=True):
            try:
                eff = spell_calc(sp, lvl, m, sc, cfg.spell_dmg_bonus).round_dmg
            except Exception:
                eff = 0
            rows.append((eff, sp))
        rows.sort(key=lambda r: -r[0])
        opts = ["(automatic — let MudPilot decide)", "Melee only (no spells)"]
        keys = [None, ""]
        for eff, sp in rows:
            short = sp.get("Short") or sp["Name"]
            opts.append(f"{short:<6} {sp['Name']} — ~{eff} dmg/round vs this one, {sp.get('ManaCost', '?')} mana")
            keys.append(short)
        name = m["name"].lower()
        fam = family(name)
        ms = cfg.monster_spells or {}
        cur = s.bot.monster_spell(m)
        var = tk.StringVar(value=opts[keys.index(cur)] if cur in keys else opts[0])
        ttk.Label(fr, text="Hit it with").pack(anchor="w")
        ttk.Combobox(fr, textvariable=var, values=opts, width=64, state="readonly").pack(anchor="w", pady=(2, 8))
        varis = tk.BooleanVar(value=bool((ms.get(fam) or {}).get("variants")) and name not in ms)
        if fam != name or any(family(x["name"]) == fam and x["name"].lower() != name
                              for x in s.world.monsters.values()):
            ttk.Checkbutton(fr, text=f"Same for every \"{fam}\" (large, nasty, tall … versions too)",
                            variable=varis).pack(anchor="w")
        ent_ = ms.get(name) if name in ms else ((ms.get(fam) or {}) if (ms.get(fam) or {}).get("variants") else {})
        allma = tk.BooleanVar(value=bool((ent_ or {}).get("all_mana")))
        ttk.Checkbutton(fr, text="Keep casting it below 'Min mana for combat spells' (for a boss: spend it all)",
                        variable=allma).pack(anchor="w")
        if not rows:
            ttk.Label(fr, text="No attack spells known yet — MudPilot reads them from 'spells' when you're in the game.",
                      style="Muted.TLabel", wraplength=480).pack(anchor="w", pady=(6, 0))

        def ok():
            pick = keys[opts.index(var.get())] if var.get() in opts else None
            new = dict(cfg.monster_spells or {})
            new.pop(name, None)
            if varis.get():
                new.pop(fam, None)
                if pick is not None:
                    new[fam] = {"spell": pick, "variants": True}
            elif pick is not None:
                new[name] = {"spell": pick, "variants": False}
            for k_ in ((fam,) if varis.get() else (name,)):
                if k_ in new and allma.get() and pick:
                    new[k_]["all_mana"] = True
            cfg.monster_spells = new
            cfg.save()
            s.log(f"Monster spell: {m['name']} → " + ("automatic" if pick is None else (pick or "melee only"))
                  + (f" (all {fam})" if pick is not None and varis.get() else "")
                  + (" — even below Min mana for combat spells" if pick and allma.get() else ""))
            d.destroy()
        b = ttk.Frame(fr)
        b.pack(anchor="e", pady=(12, 0))
        ttk.Button(b, text="OK", style="Accent.TButton", command=ok).pack(side="left", padx=4)
        ttk.Button(b, text="Cancel", command=d.destroy).pack(side="left")
        d.wait_window()


def remote_label(settings, name) -> str:
    """The Players list's @ column: 'all', '3/9', or blank."""
    from .remote import CATEGORIES
    from . import remoteperms
    perms = remoteperms.perms(settings, name)
    have = len(set(perms) & set(CATEGORIES))
    return "all" if have == len(CATEGORIES) else (f"{have}/{len(CATEGORIES)}" if have else "")


class PlayerDialog:
    def __init__(self, parent, app, p):
        d = tk.Toplevel(parent)
        d.title("Player details")
        d.transient(parent.winfo_toplevel())
        d.grab_set()
        from .windows import fitting_dialog
        fr, b, fit = fitting_dialog(d)          # OK/Cancel always on screen; the rest scrolls on a small screen
        left = ttk.LabelFrame(fr, text="Details", padding=8)
        left.grid(row=0, column=0, sticky="nsew")
        right = ttk.LabelFrame(fr, text="Last seen wearing", padding=8)
        right.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        mid = ttk.LabelFrame(fr, text="Allowed remote control", padding=8)
        mid.grid(row=1, column=0, sticky="nsew", pady=(10, 0))
        v = {k: tk.StringVar(value=str(p.get(k) or "")) for k in ("name", "surname", "class", "race", "gang", "notes")}
        rel = tk.StringVar(value=p.get("relationship", "Unknown"))
        dont = tk.BooleanVar(value=bool(p.get("dont_look")))
        alert = tk.BooleanVar(value=bool(p.get("alert_enter")))
        inv = tk.BooleanVar(value=bool(p.get("invite_if_seen")))
        joi = tk.BooleanVar(value=bool(p.get("join_if_invited")))
        nheal = tk.BooleanVar(value=bool(p.get("dont_heal")))
        trk = tk.BooleanVar(value=bool(p.get("auto_track")))
        w = app.s.world
        rows = (("Player name", "name", None), ("Surname", "surname", None),
                ("Class", "class", [c.get("Name") for c in w.classes.values()]),
                ("Race", "race", [r.get("Name") for r in w.races.values()]), ("Gang", "gang", None), ("Notes", "notes", None))
        for i, (lbl, k, vals) in enumerate(rows):
            ttk.Label(left, text=lbl).grid(row=i, column=0, sticky="w", pady=2)
            (ttk.Combobox(left, textvariable=v[k], values=vals, width=22) if vals else
             ttk.Entry(left, textvariable=v[k], width=24)).grid(row=i, column=1, sticky="w", pady=2)
        i = len(rows)
        ttk.Label(left, text="Relationship").grid(row=i, column=0, sticky="w", pady=2)
        ttk.Combobox(left, textvariable=rel, values=RELATIONSHIPS, width=12, state="readonly").grid(row=i, column=1, sticky="w")
        ttk.Checkbutton(left, text="Don't look (never look at this player)", variable=dont).grid(row=i + 1, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(left, text="Alert when this player shows up (phone too)", variable=alert).grid(row=i + 2, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(left, text="Auto-track: when they come on and I'm idle, track them down",
                        variable=trk).grid(row=i + 4, column=0, columnspan=2, sticky="w")
        pf = ttk.LabelFrame(fr, text="Party", padding=8)
        pf.grid(row=2, column=0, sticky="nsew", pady=(10, 0))
        ttk.Checkbutton(pf, text="Invite to party if seen", variable=inv).pack(anchor="w")
        ttk.Checkbutton(pf, text="Join party if invited", variable=joi).pack(anchor="w")
        ttk.Checkbutton(pf, text="Don't heal", variable=nheal).pack(anchor="w")
        who = " · ".join(x for x in (p.get("alignment"), p.get("title"),
                                     "gossip/auction off" if p.get("who_flag") == "x" else "") if x)
        ttk.Label(left, text=(f"who: {who}\n" if who else "") +
                  f"Last seen: {_ago(p.get('last_seen'))}\nLast online: {_ago(p.get('last_online'))}\n"
                  f"Last looked at: {_ago(p.get('last_looked'))}", style="Muted.TLabel", justify="left").grid(
            row=i + 3, column=0, columnspan=2, sticky="w", pady=(6, 0))
        plf = ttk.LabelFrame(fr, text="Places seen (last 10)", padding=8)
        plf.grid(row=1, column=1, rowspan=2, sticky="nsew", padx=(10, 0), pady=(10, 0))
        pl = tk.Listbox(plf, width=46, height=8, background="#0f1318", foreground="#e0e6ef", borderwidth=0,
                        font=("Consolas", 10))
        pl.pack(fill="both", expand=True)
        for place, n, when, *rest in p.get("places") or []:
            pl.insert("end", f"{place}{f' ×{n}' if n > 1 else ''}  — {_ago(when)}")
        if not p.get("places"):
            pl.insert("end", "(not seen in a room yet)")
        lb = tk.Listbox(right, width=46, height=16, background="#0f1318", foreground="#e0e6ef", borderwidth=0,
                        font=("Consolas", 10))
        lb.pack(fill="both", expand=True)
        for item, slot in p.get("wearing") or []:
            lb.insert("end", f"{item:<30} ({slot})")
        if not p.get("wearing"):
            lb.insert("end", "(nothing seen yet — or shadow form)")
        from .remote import CATEGORIES
        from . import remoteperms
        perms = set(remoteperms.perms(app.s.settings, p["name"]))
        p_only = tk.BooleanVar(value=remoteperms.source(app.s.settings, p["name"]) == "char")
        pv = {}
        for j, (cat, label) in enumerate(CATEGORIES.items() if isinstance(CATEGORIES, dict) else [(c, c) for c in CATEGORIES]):
            pv[cat] = tk.BooleanVar(value=cat in perms)
            ttk.Checkbutton(mid, text=label if isinstance(label, str) else cat, variable=pv[cat]).grid(
                row=j // 2, column=j % 2, sticky="w")

        def all_none():
            on = not all(b.get() for b in pv.values())
            for b in pv.values():
                b.set(on)
        ttk.Button(mid, text="All / None", command=all_none).grid(row=len(pv) // 2 + 1, column=0, sticky="w", pady=(4, 0))
        ttk.Checkbutton(mid, text="Just this character (else all my characters on this BBS)", variable=p_only).grid(
            row=len(pv) // 2 + 2, column=0, columnspan=2, sticky="w", pady=(4, 0))

        def ok():
            for k in ("surname", "class", "race", "gang", "notes"):
                p[k] = v[k].get().strip()
            p["relationship"] = rel.get()
            p["dont_look"] = dont.get()
            p["alert_enter"] = alert.get()
            p["auto_track"] = trk.get()
            p["invite_if_seen"], p["join_if_invited"], p["dont_heal"] = inv.get(), joi.get(), nheal.get()
            st = app.s.settings
            chosen = [c for c, b in pv.items() if b.get()]
            if set(chosen) != perms or p_only.get() != (remoteperms.source(st, p["name"]) == "char"):
                remoteperms.grant(st, p["name"], chosen, p_only.get())
                try:
                    app.refresh_remote()
                except Exception:
                    pass
            st.save()
            d.destroy()
        ttk.Button(b, text="Cancel", command=d.destroy).pack(side="right")
        ttk.Button(b, text="OK", style="Accent.TButton", command=ok).pack(side="right", padx=4)
        d.bind("<Return>", lambda e: None if isinstance(e.widget, tk.Listbox) else ok())
        d.bind("<Escape>", lambda e: d.destroy())
        fit()
        d.wait_window()


# ----------------------------------------------------------------- spell book
class SpellBookPane(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=10)
        self.app, self.s = app, app.s
        top = ttk.Frame(self)
        top.pack(fill="x")
        self.show_all = tk.BooleanVar(value=False)
        self.level = tk.StringVar(value=str(self.s.state.level or self.s.settings.char_level or 1))
        ttk.Label(top, text="Level").pack(side="left")
        ttk.Spinbox(top, from_=1, to=255, width=5, textvariable=self.level, command=self.fill).pack(side="left", padx=4)
        ttk.Checkbutton(top, text="Show every spell my class can learn", variable=self.show_all,
                        command=self.fill).pack(side="left", padx=10)
        ttk.Button(top, text="Re-read from game", command=self.reread).pack(side="right")
        cols = ("Short", "Name", "Lvl", "Mana", "Kind", "Element", "Damage", "Avg", "Dmg/mana", "Status")
        tf, self.tree = _tree(self, cols, (55, 180, 40, 45, 70, 70, 85, 55, 70, 120), height=18)
        tf.pack(fill="both", expand=True, pady=6)
        self.tree.tag_configure("attack", foreground="#e6b450")
        self.tree.tag_configure("off", foreground=MUTED)
        self.note = ttk.Label(self, text="", style="Muted.TLabel", wraplength=820, justify="left")
        self.note.pack(anchor="w")
        self.fill()

    def reread(self):
        if self.s.telnet.connected:
            self.s.bot._spells_asked = False
            self.s.send(self.s.bot.spell_list_cmd(), from_bot=True)
            self.after(2500, self.fill)

    def fill(self):
        from .spells import class_spells
        self.tree.delete(*self.tree.get_children())
        try:
            lvl = int(self.level.get())
        except ValueError:
            lvl = 1
        known = {sp["Number"]: sp for sp in self.s.known_spell_dicts()}
        rows = dict(known)
        if self.show_all or not known:
            w = self.s.world
            cname = (self.s.state.char_class or self.s.settings.char_class or "").lower()
            cls = next((k for k, v in w.classes.items() if v.get("Name", "").lower() == cname), 0)
            for sp in class_spells(w, cls, lvl) if cls else []:
                rows.setdefault(sp["Number"], sp)
        refused = self.s.spellbook.refused
        for num, sp in sorted(rows.items(), key=lambda kv: (int(kv[1].get("ReqLevel") or 0), kv[1].get("Name", ""))):
            atk = is_attack_spell(sp)
            dmg = avg = per = ""
            if atk:
                c = spell_calc(sp, lvl)
                dmg, avg = f"{c.min}-{c.max}", str(c.per_cast)
                per = f"{c.per_cast / max(int(sp.get('ManaCost') or 1), 1):.1f}"
            status = "won't cast" if num in refused else ("known" if num in known else "can learn")
            self.tree.insert("", "end", tags=("off" if num not in known else "attack" if atk else "",), values=(
                sp.get("Short", ""), sp.get("Name", ""), sp.get("ReqLevel", ""), sp.get("ManaCost", ""),
                spell_kind(sp) or ("" if not atk else "attack"),
                ELEMENTS.get(int(sp.get("AttType") or -1), "") if atk else "", dmg, avg, per, status))
        missing = self.s.unknown_spells()
        self.note.configure(text=(f"{len(known)} spells read from the game's spell list. " if known else
                                  "The game's spell list hasn't been read yet — showing what your class can learn. ")
                            + "Gold = attack spells the auto-picker can use."
                            + (f"  Not in MME data: {', '.join(missing)}." if missing else ""))


# ----------------------------------------------------------------- CP / exp calculator
class ExpCalcPane(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=10)
        self.app, self.s = app, app.s
        w = self.s.world
        st = self.s.state
        self.classes = [c.get("Name") for _k, c in sorted(w.classes.items())]
        self.races = [r.get("Name") for _k, r in sorted(w.races.items())]
        self.cls = tk.StringVar(value=st.char_class or self.s.settings.char_class or (self.classes[0] if self.classes else ""))
        self.race = tk.StringVar(value=st.race or (self.races[0] if self.races else ""))
        self.level = tk.StringVar(value=str(st.level or self.s.settings.char_level or 1))
        self.gmud = tk.BooleanVar(value=self.s.settings.exp_formula == "greatermud")
        top = ttk.Frame(self)
        top.pack(fill="x")
        for lbl, var, vals in (("Class", self.cls, self.classes), ("Race", self.race, self.races)):
            ttk.Label(top, text=lbl).pack(side="left")
            cb = ttk.Combobox(top, textvariable=var, values=vals, width=12, state="readonly")
            cb.pack(side="left", padx=(4, 10))
            cb.bind("<<ComboboxSelected>>", lambda e: self.fill())
        ttk.Label(top, text="Level").pack(side="left")
        ttk.Spinbox(top, from_=1, to=255, width=5, textvariable=self.level, command=self.fill).pack(side="left", padx=4)
        ttk.Checkbutton(top, text="GreaterMUD board", variable=self.gmud, command=self.fill).pack(side="left", padx=10)
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, pady=8)
        ef = ttk.Frame(nb, padding=6)
        nb.add(ef, text="Experience")
        self.summary = ttk.Label(ef, text="", style="Head.TLabel", justify="left")
        self.summary.pack(anchor="w", pady=(0, 6))
        tf, self.tree = _tree(ef, ("Level", "Total exp", "This level", "From now"), (60, 150, 150, 150), height=14)
        tf.pack(fill="both", expand=True)
        self.tree.tag_configure("now", foreground="#5cff7a")
        cf = ttk.Frame(nb, padding=8)
        nb.add(cf, text="Character points")
        self.stat_vars = {}
        grid = ttk.Frame(cf)
        grid.pack(anchor="w")
        for j, h in enumerate(("Stat", "Want", "Race min", "Race max", "CP cost")):
            ttk.Label(grid, text=h, style="Muted.TLabel").grid(row=0, column=j, padx=6, sticky="w")
        self.cost_lbls = {}
        for i, (name, k) in enumerate(X.STATS, start=1):
            ttk.Label(grid, text=name).grid(row=i, column=0, sticky="w", padx=6)
            v = tk.StringVar(value="")
            self.stat_vars[k] = v
            ttk.Spinbox(grid, from_=0, to=255, width=5, textvariable=v, command=self.fill_cp).grid(row=i, column=1, padx=6)
            v.trace_add("write", lambda *a: self.fill_cp())
            self.cost_lbls[k] = [ttk.Label(grid, text=""), ttk.Label(grid, text=""), ttk.Label(grid, text="")]
            for j, l in enumerate(self.cost_lbls[k]):
                l.grid(row=i, column=2 + j, padx=6, sticky="w")
        self.cp_sum = ttk.Label(cf, text="", style="Head.TLabel", justify="left")
        self.cp_sum.pack(anchor="w", pady=10)
        pr = ttk.Frame(cf)
        pr.pack(anchor="w", pady=(0, 8))
        ttk.Button(pr, text="Save as CP plan row for this level", command=self.save_plan_row).pack(side="left")
        self.plan_lbl = ttk.Label(pr, text="", style="Muted.TLabel", wraplength=520, justify="left")
        self.plan_lbl.pack(side="left", padx=8)
        self._show_plan()
        ttk.Label(cf, text="Raising a stat costs 1 CP per point for the first 10 over the race minimum, 2 for the next 10, "
                           "and so on. You start with the race's base CP and gain 10 per level (+5 more every 10 levels).",
                  style="Muted.TLabel", wraplength=640, justify="left").pack(anchor="w")
        if st.strength:
            self.stat_vars["STR"].set(str(st.strength))
        if getattr(st, "agility", 0):
            self.stat_vars["AGL"].set(str(st.agility))
        self.fill()

    def _lvl(self):
        try:
            return max(1, int(self.level.get()))
        except ValueError:
            return 1

    def save_plan_row(self):
        """0.8.200: the Want column becomes the auto-train CP plan's row for this level (Loot tab → Training: 'After
        training, spend CP by my CP plan'). A row is the target for that level; a later row wins."""
        from .training import parse_plan, format_plan
        stats = {}
        for k, v in self.stat_vars.items():
            try:
                if int(v.get()) > 0:
                    stats[k] = int(v.get())
            except ValueError:
                pass
        if not stats:
            self.plan_lbl.configure(text="Fill in the Want column first.")
            return
        rows = [r for r in parse_plan(self.s.settings.train_stats_plan) if r[0] != self._lvl()]
        rows.append((self._lvl(), stats))
        self.s.settings.train_stats_plan = format_plan(sorted(rows, key=lambda r: r[0]))
        v = (getattr(self.app, "_vars", None) or {}).get("train_stats_plan")
        if v is not None:
            v.set(self.s.settings.train_stats_plan)     # (the Loot tab's box shows it too)
        self.s.settings.save()
        self._show_plan()

    def _show_plan(self):
        plan = (self.s.settings.train_stats_plan or "").strip()
        self.plan_lbl.configure(text=f"CP plan: {plan}" if plan else "No CP plan yet (Loot tab → Training uses it).")

    def fill(self):
        self.s.settings.exp_formula = "greatermud" if self.gmud.get() else "stock"
        self.tree.delete(*self.tree.get_children())
        lvl = self._lvl()
        rows = X.exp_table(self.s.world, self.cls.get(), self.race.get(), upto=max(lvl + 25, 75), greatermud=self.gmud.get())
        if not rows:
            self.summary.configure(text="Pick a class and race (needs this board's MME data).")
            return
        cur_total = next((t for l, t, _ in rows if l == lvl), 0)
        st = self.s.state
        exp_now = st.exp_total if st.exp_total and st.level == lvl else cur_total
        for l, tot, this in rows:
            if l < max(1, lvl - 3):
                continue
            self.tree.insert("", "end", tags=("now",) if l == lvl else (), values=(
                l, f"{tot:,}", f"{this:,}", f"{max(tot - exp_now, 0):,}" if l > lvl else ""))
        nxt = next((t for l, t, _ in rows if l == lvl + 1), None)
        chart = X.chart_for(self.s.world, self.cls.get(), self.race.get())
        rate = self.s.stats.exp_rate()
        txt = f"Exp chart {chart}%   ·   level {lvl + 1} at {nxt:,} total" if nxt else f"Exp chart {chart}%"
        if nxt and exp_now:
            need = max(nxt - exp_now, 0)
            txt += f"\nNeeded for level {lvl + 1}: {need:,}"
            if rate:
                txt += f"  (about {need / rate:.1f} h at your current {int(rate):,} exp/h)"
        self.summary.configure(text=txt)
        self.fill_cp()

    def fill_cp(self):
        if not hasattr(self, "cp_sum"):
            return
        stats = {}
        for k, v in self.stat_vars.items():
            try:
                stats[k] = int(v.get())
            except ValueError:
                pass
        plan = X.cp_plan(self.s.world, self.race.get(), stats, self._lvl(), self.gmud.get())
        if not plan:
            self.cp_sum.configure(text="Pick a race.")
            return
        for k, info in plan["stats"].items():
            a, b, c = self.cost_lbls[k]
            a.configure(text=str(info["min"]))
            b.configure(text=str(info["max"]))
            c.configure(text=f"{info['cost']}" + ("  over race max!" if info["over"] else ""))
        left = plan["left"]
        self.cp_sum.configure(text=f"CP used: {plan['total']}   ·   CP at level {self._lvl()}: {plan['available']}"
                                   f"   ·   {'left over' if left >= 0 else 'short'}: {abs(left)}\n"
                                   f"Level needed for these stats: {plan['level_needed']}")
