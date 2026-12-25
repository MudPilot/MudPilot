"""MegaMUD-style Goto and Loop pickers: one window, area folders, searchable.

Goto lists the rooms MegaMUD knows (your Rooms.md, imported with your paths), one per room number,
plus rooms you add (Add this room; right-click to rename / remove), grouped by area. Typing searches them — and every MME room by name
or map/room number, so you can go anywhere. Loop lists only the loops, grouped the same way.
"""
from __future__ import annotations

import json
import os
import re
import tkinter as tk
from tkinter import ttk

RECENT_N = 5


def _recent_path(s):
    from . import config
    return os.path.join(config.board_dir(s.settings.board), "recent_goto.json")


def recent_load(s) -> list:
    """Where you've gone and what you've looped lately, newest first: [["room", [m, r]] | ["loop", title], …]."""
    try:
        with open(_recent_path(s), encoding="utf-8") as f:
            data = json.load(f)
        return [x for x in data if isinstance(x, list) and len(x) == 2][:RECENT_N]
    except (OSError, ValueError, TypeError):     # (null / a number in the file: bug hunt 12-20)
        return []


def recent_add(s, kind, val):
    """A Go to or a loop you started: to the top of the Goto list (Dan, 2026-11-02: "the last 5 spots at the top
    that we've gone too or looped")."""
    ent = [kind, list(val) if kind == "room" else str(val)]
    items = [ent] + [x for x in recent_load(s) if x != ent]
    try:
        from . import jsonfile                  # (atomic; the file was left open — 12-20)
        jsonfile.save(_recent_path(s), items[:RECENT_N])
    except OSError:
        pass


def loop_entries(s):
    """Every loop as (area folder, label, ("loop", mp) | ("routine", name)). Both the toolbar's Run a loop… and
    the Paths tab's Loops list come from here, so they list the same things the same way (Dan, 2026-11-04)."""
    for mp in s.paths:
        if mp.is_loop:
            yield mp.start_group or "Loops", mp.title or mp.start_label or "loop", ("loop", mp)
    # not a recorded loop: MudPilot's own routine (peruse.py) — Dan searched 'book' and found nothing
    yield "Golden Spire", "Peruse books (Secret Library, 12/2248)", ("routine", "peruse")


def flat_name(s) -> str:
    """A name without its punctuation, for searching: 'alba river confluence' finds 'Alba River, Confluence',
    'tree house aldreth' 'Tree House (Aldreth)' (bug hunt 12-20)."""
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]+", " ", (s or "").lower())).strip()


def loop_matches(q, grp, label, item) -> bool:
    if not q:
        return True
    mp = item[1] if item[0] == "loop" else None
    return q in label.lower() or q in grp.lower() or bool(mp and q in os.path.basename(mp.filename or "").lower())


class Picker(tk.Toplevel):
    def __init__(self, app, mode="goto", adding=False):
        super().__init__(app.root)
        # opened from the Multi Go to list ('Add rooms from Goto…'): picking a room adds it there, never walks
        # (12-13 live: a double-click there started a 67-step Go to while the list was being built)
        self.adding = bool(adding)
        # 'run' (Dan, 2026-12-07, MegaMUD's Run): the Goto list, but picking a room runs there — Combat set to Run
        # (walk past everything) for the trip, back to what it was on arrival
        self.run = mode if mode in ("run", "sneak") else False      # (the Sneak button: same, Combat on Sneak by)
        if mode == "goto" and not self.run:
            # (Dan 12-14: "the goto run and sneak button should just be goto with an option to walk, run, or sneakby"
            #  — one Goto button; the picker remembers how you went last time)
            self.run = getattr(app, "_goto_how", False) or False
        mode = "goto" if self.run else mode
        self.app, self.s, self.mode = app, app.s, mode
        self.title("Goto location…" if mode == "goto" else "Run a loop…")
        if mode != "goto":
            try:
                self.s.pick_up_new_paths()           # (loop files dropped in the paths folder since the last look)
            except Exception:
                pass
        self._how = tk.StringVar(value=self.run or "walk")
        if self.adding:
            self.title("Add stops to Multi Go to…")
        self.geometry("560x560")
        self.configure(background="#151a21")
        self.transient(app.root)
        self.q = tk.StringVar()
        e = ttk.Entry(self, textvariable=self.q)
        e.pack(fill="x", padx=8, pady=(8, 4))
        e.focus_set()
        e.bind("<Return>", lambda ev: self.go(run=self._how_now()))
        e.bind("<Down>", lambda ev: (self.tree.focus_set(), self._first()))
        self.q.trace_add("write", lambda *a: self._schedule())
        fr = ttk.Frame(self)
        fr.pack(fill="both", expand=True, padx=8)
        # (extended: Ctrl-click a few rooms, then Distances compares just those — qzyphus 12-07)
        self.tree = ttk.Treeview(fr, show="tree", selectmode="extended" if mode == "goto" else "browse")
        sb = ttk.Scrollbar(fr, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda ev: self.go(run=self._how_now()))
        self.tree.bind("<Return>", lambda ev: self.go(run=self._how_now()))
        self.tree.bind("<KeyPress>", self._type_jump)
        self._typed = ("", 0.0)
        b = ttk.Frame(self)
        b.pack(fill="x", padx=8, pady=8)
        if mode == "goto":
            ttk.Button(b, text="Go", style="Accent.TButton",
                       command=lambda: self.go(run=self._how_now())).pack(side="left")
            hw = ttk.Frame(self)
            hw.pack(fill="x", padx=8, pady=(0, 2), before=b)
            ttk.Label(hw, text="How:").pack(side="left")
            tips = {"walk": "Walk there with your usual Combat setting",
                    "run": "Run: go there with Combat on Run (walking past everything), then back to your usual "
                           "Combat setting",
                    "sneak": "Sneak by: go there with Combat on Sneak by, then back to your usual Combat setting"}
            for v, lbl in (("walk", "Walk"), ("run", "Run"), ("sneak", "Sneak by")):
                rb = ttk.Radiobutton(hw, text=lbl, value=v, variable=self._how)
                rb.pack(side="left", padx=(6, 0))
                try:
                    from .app import Tip
                    Tip(rb, tips[v])
                except Exception:
                    pass
        else:
            ttk.Button(b, text="Run", style="Accent.TButton", command=self.go).pack(side="left")
        if mode == "goto":
            ttk.Button(b, text="Preview route…", command=self.preview).pack(side="left", padx=(6, 0))
            db = ttk.Button(b, text="Distances", command=self.distances)
            db.pack(side="left", padx=(6, 0))
            try:
                from .app import Tip
                Tip(db, f"How many steps each room in the list is from here, nearest first (the first "
                        f"{self.DIST_MAX} shown). Ctrl-click a few rooms first to compare just those.")
            except Exception:
                pass
        ttk.Button(b, text="Cancel", command=self.destroy).pack(side="left", padx=6)
        if mode == "goto":
            ttk.Button(b, text="Add a room…", command=self.add_here).pack(side="left", padx=(0, 6))
            self.tree.bind("<Button-3>", self._menu)
            # Multi Go to (12-13): the rooms you've picked (Ctrl-click several) go on the list; the list's own window
            # puts them in order and gives each one commands
            b2 = ttk.Frame(self)
            b2.pack(fill="x", padx=8, pady=(0, 8), before=b)
            mb = ttk.Button(b2, text="+ Multi Go to", command=self.add_multi)
            mb.pack(side="left")
            ttk.Button(b2, text="Multi Go to list…", command=self.open_multi).pack(side="left", padx=(6, 0))
            self.multi_note = ttk.Label(b2, text="", style="Muted.TLabel")
            self.multi_note.pack(side="left", padx=8)
            try:
                from .app import Tip
                Tip(mb, "Add the selected rooms (Ctrl-click several) to the Multi Go to list: walked one after "
                        "another, with commands to type at each")
            except Exception:
                pass
        self.note = ttk.Label(b, text="", style="Muted.TLabel")
        self.note.pack(side="left", padx=8)
        self.bind("<Escape>", lambda ev: self.destroy())
        self._items = {}
        self._after = None
        self.fill()

    # ---- your list: add the room you're in, rename or remove an entry (right-click)
    ROOM_RE = re.compile(r"^\s*(\d+)\s*[/\s,.-]\s*(\d+)\s*$")

    def add_here(self, key=None):
        """Add a room to your Goto list: the room you're in by default, or any map/room you type ('2 873' — Dan,
        2026-11-22: his gear stash, from wherever he is). Name defaults to the room's MME name until you type one."""
        w = self.s.world
        k = tuple(key) if key else self.s.state.room
        d = tk.Toplevel(self)
        d.title("Add a room")
        d.transient(self)
        fr = ttk.Frame(d, padding=12)
        fr.pack(fill="both", expand=True)
        room_v = tk.StringVar(value=f"{k[0]}/{k[1]}" if k else "")
        r0 = w.room(k) if k else None
        name_v = tk.StringVar(value=r0.name if r0 else "")
        grp_v = tk.StringVar(value="My places")
        ttk.Label(fr, text="Room (map/room)").grid(row=0, column=0, sticky="w", pady=3)
        re_ = ttk.Entry(fr, textvariable=room_v, width=12)
        re_.grid(row=0, column=1, sticky="w", padx=6)
        info = ttk.Label(fr, text="", style="Muted.TLabel")
        info.grid(row=0, column=2, sticky="w")
        ttk.Label(fr, text="Name").grid(row=1, column=0, sticky="w", pady=3)
        ne = ttk.Entry(fr, textvariable=name_v, width=34)
        ne.grid(row=1, column=1, columnspan=2, sticky="w", padx=6)
        ttk.Label(fr, text="Folder (area)").grid(row=2, column=0, sticky="w", pady=3)
        ttk.Entry(fr, textvariable=grp_v, width=20).grid(row=2, column=1, columnspan=2, sticky="w", padx=6)
        st = {"auto": name_v.get(), "key": k}

        def parse():
            m = self.ROOM_RE.match(room_v.get())
            key_ = (int(m.group(1)), int(m.group(2))) if m else None
            return key_ if key_ and w.room(key_) else None

        def changed(*_a):
            key_ = parse()
            r = w.room(key_) if key_ else None
            here = key_ is not None and key_ == self.s.state.room
            info.configure(text=(f"{r.name}" + (" (you're here)" if here else "")) if r else
                           ("type map/room, e.g. 2 873" if room_v.get().strip() else "you're somewhere unknown — type one"))
            if r and name_v.get() == st["auto"]:      # not typed over yet: follow the room
                st["auto"] = r.name
                name_v.set(r.name)
            st["key"] = key_
            ok_b.state(["!disabled"] if key_ else ["disabled"])

        def ok(*_a):
            key_ = parse()
            nm = name_v.get().strip()
            if not key_ or not nm:
                return
            self.s.place_add(key_, nm, grp_v.get().strip() or "My places")
            self.note.configure(text=f"Added {nm} ({key_[0]}/{key_[1]})")
            d.destroy()
            self.fill()
        b = ttk.Frame(fr)
        b.grid(row=3, column=0, columnspan=3, sticky="e", pady=(10, 0))
        ok_b = ttk.Button(b, text="Add", style="Accent.TButton", command=ok)
        ok_b.pack(side="right", padx=(6, 0))
        ttk.Button(b, text="Cancel", command=d.destroy).pack(side="right")
        room_v.trace_add("write", changed)
        changed()
        d.bind("<Return>", ok)
        d.bind("<Escape>", lambda ev: d.destroy())
        (ne if k else re_).focus_set()
        (ne if k else re_).select_range(0, "end")
        self._add_dlg = d
        return d

    def add_multi(self, iids=None):
        """The selected room / 'outside' rows → the Multi Go to list."""
        mg = self.s.multigoto
        mg.load()
        added = []
        for iid in iids or self.tree.selection():
            it = self._items.get(iid)
            if not it or it[0] not in ("room", "outside"):
                continue
            room = tuple(it[1])
            label = re.sub(r"^\W+", "", self.tree.item(iid, "text")).strip()
            label = re.sub(r"^outside\s+", "", label, flags=re.I) if it[0] == "outside" else label
            if not label:
                r = self.s.world.room(room)
                label = r.name if r else f"{room[0]}/{room[1]}"
            mg.add(room, label, outside=it[0] == "outside")
            added.append(label)
        if added:
            try:
                from . import uilog
                uilog.you(f"added to Multi Go to: {', '.join(added)}")
            except Exception:
                pass
        try:
            self.multi_note.configure(text=(f"Added {', '.join(added)} — {len(mg.stops)} stop(s) on the list"
                                            if added else "Pick a room first (Ctrl-click for several)"))
        except (tk.TclError, AttributeError):
            pass
        return added

    def open_multi(self):
        from .multigotodlg import open_window
        open_window(self.app)

    def _menu(self, ev):
        iid = self.tree.identify_row(ev.y)
        item = self._items.get(iid)
        if item and item[0] == "outside":
            self._select(iid)
            m = tk.Menu(self, tearoff=0)
            m.add_command(label="Go", command=self.go)
            m.add_command(label="Add to Multi Go to", command=lambda: self.add_multi([iid]))
            m.add_command(label="Show on map", command=lambda k=tuple(item[1]): self.app.show_on_map(k))
            m.tk_popup(ev.x_root, ev.y_root)
            return
        if not item or item[0] != "room":
            return
        if iid not in self.tree.selection():
            self._select(iid)
        key = item[1]
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="Go", command=self.go)
        m.add_command(label="Add to Multi Go to", command=self.add_multi)
        # (Dan 12-13: "right click it and open it on map to see the area")
        m.add_command(label="Show on map", command=lambda: self.app.show_on_map(key))
        m.add_command(label="Add to my list as…", command=lambda: self.add_here(key))
        m.add_command(label="Rename…", command=lambda: self._rename(iid, key))
        m.add_command(label="Remove from the list", command=lambda: (self.s.place_remove(key), self.fill()))
        m.tk_popup(ev.x_root, ev.y_root)

    def _rename(self, iid, key):
        from tkinter import simpledialog
        cur = self.tree.item(iid, "text").strip()
        # (bug hunt 12-20: a Distances row offered '12 steps · Bank-1 297', a Room number row '1/297  Bank')
        cur = re.sub(r"^(?:\d+ steps|no way) · ", "", cur)
        cur = re.sub(rf"^{key[0]}/{key[1]}\s+", "", cur)
        cur = cur.rsplit(f"-{key[0]} {key[1]}", 1)[0]
        nm = simpledialog.askstring("Rename", f"Name for {key[0]}/{key[1]}:", initialvalue=cur, parent=self)
        if nm and nm.strip():
            self.s.place_rename(key, nm.strip())
            self.fill()

    def _schedule(self):
        if self._after:
            self.after_cancel(self._after)
        self._after = self.after(200, self.fill)

    def _first(self):
        for g in self.tree.get_children():
            if g == getattr(self, "_dist_gid", None):
                continue                                 # (the measured list: Enter still goes to what you searched)
            kids = self.tree.get_children(g)
            if kids:
                self.tree.selection_set(kids[0])
                self.tree.focus(kids[0])
                self.tree.see(kids[0])
                return

    def _entries(self):
        if self.mode == "goto":
            mine = set()
            for grp, name, key in self.s.known_rooms():
                mine.add(tuple(key))
                yield grp, f"{name}-{key[0]} {key[1]}", ("room", key)
            # built in from MME (Dan, 2026-10-30): every shop and NPC, without MegaMUD's Rooms.md
            if self.s.world.loaded:
                # (bug hunt 2026-12-06: right-click → Remove / Rename on these did nothing — they're yours to edit too)
                pl = self.s.places()
                rm, rn = set(pl["removed"]), pl["renamed"]
                for grp, name, key in self.s.world.places():
                    ks = f"{key[0]}/{key[1]}"
                    if key not in mine and ks not in rm:
                        yield f"MME {grp.lower()}", f"{rn.get(ks, name)}-{key[0]} {key[1]}", ("room", key)
        else:
            yield from loop_entries(self.s)

    def fill(self):
        q = self.q.get().strip().lower()
        self.tree.delete(*self.tree.get_children())
        self._items = {}
        groups = {}
        n = 0
        fq = flat_name(q)
        for grp, label, item in sorted(self._entries(), key=lambda x: (x[0].lower(), x[1].lower())):
            if self.mode == "goto" and q and q not in label.lower() and q not in grp.lower() and \
                    not (fq and fq in flat_name(label)) or \
                    self.mode != "goto" and not loop_matches(q, grp, label, item):
                continue
            gid = groups.get(grp)
            if gid is None:
                gid = groups[grp] = self.tree.insert("", "end", text=f"📁 {grp}", open=bool(q))
            iid = self.tree.insert(gid, "end", text=f"   {label}")
            self._items[iid] = item
            n += 1
        # a room number typed ('12/2002', '12 2002', 'map 12 room 2002', or just '2002' = on this map): first
        # in the list, so Enter goes straight there
        if self.mode == "goto" and q and len(q) >= 3:
            me = (self.s.settings.my_name or "").lower()
            mates = [n for n in self.s.state.party if n.lower() != me and n.lower().startswith(q)]
            if mates:
                gid = self.tree.insert("", 0, text="🧭 Walk to a party member (asks them @where)", open=True)
                for n in mates:
                    iid = self.tree.insert(gid, "end", text=f"   {n}")
                    self._items[iid] = ("player", n)
                self._select(self.tree.get_children(gid)[0])
                self.note.configure(text=f"Enter = find {mates[0]} and walk there")
                return
        if self.mode == "goto" and self.s.world.loaded:
            keys = self._typed_rooms(q)
            if keys:
                gid = self.tree.insert("", 0, text="📍 Room number", open=True)
                first = None
                for k in keys:
                    r = self.s.world.room(k)
                    iid = self.tree.insert(gid, "end", text=f"   {k[0]}/{k[1]}  {r.name if r else ''}")
                    self._items[iid] = ("room", k)
                    first = first or iid
                self.note.configure(text=f"Enter = go to {keys[0][0]}/{keys[0][1]}")
                self._select(first)
                return
        # Goto: a monster's name finds where it lives (Dan, 2026-10-30: 'sleazy shopkeeper')
        if self.mode == "goto" and len(q) >= 3 and self.s.world.loaded:
            w = self.s.world
            rows = [(m, k, how) for m in w.search_monsters(q, limit=15) for k, how in w.monster_rooms(m["num"])]
            if rows:
                gid = self.tree.insert("", "end", text="👹 Monsters matching", open=True)
                for m, k, how in rows[:60]:
                    r = w.room(k)
                    iid = self.tree.insert(gid, "end", text=f"   {m['name']} — {r.name if r else ''}-{k[0]} {k[1]}"
                                                            + ("" if how == "stands here" else f"  ({how})"))
                    self._items[iid] = ("room", k)
                    n += 1
                    if m.get("boss") or how == "spawns here":
                        # (Dan, 12-10: "the room outside of that room listed every time — nice to bless the group
                        #  before we go in swinging") the room next door on the way in, worked out when picked
                        iid = self.tree.insert(gid, "end", text=f"      ↳ outside {m['name']}'s room (stop next door)")
                        self._items[iid] = ("outside", k)
                        # (Dan, 12-22: "i dont see find for master assassin" — @find was typed-only) search the
                        # rooms round its home, look before each step, stop outside the room it's in
                        iid = self.tree.insert(gid, "end", text=f"      ↳ find {m['name']} (search round here, "
                                                                f"stop outside it)")
                        self._items[iid] = ("find", (m["name"], k, m.get("num")))
        # Goto: searching also finds any MME room, even ones MegaMUD never named
        extra = 0
        if self.mode == "goto" and len(q) >= 3 and self.s.world.loaded:
            listed = {it[1] for it in self._items.values() if it[0] == "room"}
            hits = [r for r in self.s.world.search_rooms(q, limit=150) if r.key not in listed]
            extra = len(hits)
            if hits:
                gid = self.tree.insert("", "end", text="🔎 All MME rooms matching", open=True)
                for r in hits:
                    iid = self.tree.insert(gid, "end", text=f"   {r.name}-{r.key[0]} {r.key[1]}")
                    self._items[iid] = ("room", r.key)
        if self.mode == "goto" and not q:
            self._recent()
        if self.mode == "goto" and not n and not q:
            self.note.configure(text="No MegaMUD rooms yet — import your paths folder (Rooms.md comes with it), or type to search.")
        else:
            self.note.configure(text=f"{n} {'rooms' if self.mode == 'goto' else 'loops'}" + (" match" if q else "")
                                + (f" · {extra} more in MME" if extra else ""))
        if getattr(self, "_dist_res", None):
            self._show_distances([])
        if q:
            self._first()
        else:
            self._point_here()

    def _recent(self):
        """The last 5 places you went and loops you ran, at the top."""
        rows = []
        for kind, val in recent_load(self.s):
            if kind == "room":
                k = tuple(val)
                r = self.s.world.room(k)
                rows.append((f"{r.name if r else 'room'}-{k[0]} {k[1]}", ("room", k)))
            else:
                mp = next((p for p in self.s.paths if p.is_loop and (p.title or p.start_label) == val), None)
                if mp is not None:
                    rows.append((f"⟳ {val}  (loop)", ("loop", mp)))
        if not rows:
            return
        gid = self.tree.insert("", 0, text="🕘 Recent", open=True)
        for label, item in rows:
            iid = self.tree.insert(gid, "end", text=f"   {label}")
            self._items[iid] = item

    def _typed_rooms(self, q):
        import re
        w = self.s.world
        m = re.fullmatch(r"(?:map\s*)?(\d{1,3})\s*(?:/|,|-|\s|\s*room\s*)\s*(\d{1,5})", q.strip(), re.I)
        if m:
            k = (int(m.group(1)), int(m.group(2)))
            return [k] if k in w.rooms else []
        m = re.fullmatch(r"(?:room\s*)?#?(\d{1,5})", q.strip(), re.I)
        if not m:
            return []
        n = int(m.group(1))
        here = self.s.state.room
        keys = [k for k in w.rooms if k[1] == n]
        keys.sort(key=lambda k: (k[0] != (here[0] if here else -1), k[0]))   # this map first
        return keys[:12]

    def _point_here(self):
        """No search typed: open on where you're standing — the known room you're in (Goto),
        or loops that start here, then loops that pass through here (Loop)."""
        here = self.s.state.room
        if not here:
            return
        if self.mode == "goto":
            for iid, item in self._items.items():
                if item == ("room", here):
                    parent = self.tree.parent(iid)
                    self.tree.item(parent, open=True)
                    self._select(iid)
                    self.note.configure(text=self.note.cget("text") + " · you're here")
                    return
            return
        starts = [mp for mp in self.s.paths if mp.is_loop and mp.steps and mp.steps[0].room == here]
        through = [mp for mp in self.s.paths if mp.is_loop and mp not in starts and any(st.room == here for st in mp.steps)]
        if not starts and not through:
            return
        gid = self.tree.insert("", 0, text="📍 Loops from where you're standing", open=True)
        first = None
        for mp in starts + through:
            iid = self.tree.insert(gid, "end", text=f"   {mp.title}" + ("" if mp in starts else "  (passes through here)"))
            self._items[iid] = ("loop", mp)
            first = first or iid
        self._select(first)

    @staticmethod
    def _folder_name(text: str) -> str:
        return re.sub(r"^\W+", "", text or "").strip().lower()

    def _type_jump(self, ev):
        """Click in the list and type a letter: jump to the first folder starting with it — R for Rugged Plateau —
        instead of scrolling and scrolling (Dan, 2026-11-20). Type more letters quickly to narrow it ('ru'); the
        same letter again goes on to the next folder starting with it."""
        ch = ev.char or ""
        if len(ch) != 1 or not (ch.isalnum() or ch in " '-") or (ev.state & 0x4):
            return None
        import time as _t
        now = _t.time()
        buf, at = self._typed
        buf = (buf + ch.lower()) if now - at < 1.0 else ch.lower()
        self._typed = (buf, now)
        folders = list(self.tree.get_children(""))
        if not folders:
            return "break"
        sel = self.tree.focus()
        cur = sel if sel in folders else (self.tree.parent(sel) if sel else "")
        start = folders.index(cur) if cur in folders else -1
        if len(set(buf)) == 1 and len(buf) > 1:
            buf = buf[0]                                 # 'rrr' = the third folder starting with r
        order = folders[start + 1:] + folders[:start + 1] if len(buf) == 1 else folders
        hit = next((f for f in order if self._folder_name(self.tree.item(f, "text")).startswith(buf)), None)
        if hit:
            self.tree.see(folders[-1])                  # (then back up: the folder lands at the top of the list)
            self._select(hit)
        return "break"

    def _select(self, iid):
        self.tree.selection_set(iid)
        self.tree.focus(iid)
        self.tree.see(iid)

    def _how_now(self):
        """Walk / Run / Sneak by, as picked (remembered for the next Goto)."""
        h = self._how.get() if hasattr(self, "_how") else "walk"
        h = h if h in ("run", "sneak") else False
        try:
            self.app._goto_how = h
        except Exception:
            pass
        return h

    def go(self, run=False):
        if getattr(self, "adding", False):
            return self.add_multi()
        sel = self.tree.selection()
        if not sel or sel[0] not in self._items:
            self._first()
            sel = self.tree.selection()
            if not sel or sel[0] not in self._items:
                return
        kind, val = self._items[sel[0]]
        bot = self.s.bot
        try:
            from . import uilog
            label = self.tree.item(sel[0], "text").strip()
            uilog.you(f"picked '{label}' in {({'sneak': 'Sneak'}.get(run, 'Run') if run else 'Goto') if self.mode == 'goto' else 'Loop'}"
                      + (f" (searched '{self.q.get().strip()}')" if self.q.get().strip() else ""))
        except Exception:
            pass
        if kind == "find":
            name, k, num = val
            self.s.log("Find: " + self.s.monfind.start(f"{name} at {k[0]}/{k[1]}", by="you (Goto)", num=num))
        elif kind == "outside":
            r = self.s.world.room(tuple(val))
            self.app.add_log(f"Go to the room outside {val[0]}/{val[1]} {r.name if r else ''}")
            self.app.plan_route(lambda ask: bot.goto_outside(tuple(val), ask=ask),
                                f"outside {r.name if r else 'there'}")
        elif kind == "room":
            if run:
                self.app.run_to_room(val, "sneak" if run == "sneak" else "run")
            else:
                self.app.goto_room(val)
        elif kind == "routine":
            self.s.log(bot.peruse.start())
        elif kind == "player":
            cb = self.s.comeback
            cb._ask_where(val)
            cb.fetch["no_invite"] = True
            self.s.log(f"Goto: asking {val} where they are, then walking there")
        else:
            recent_add(self.s, "loop", val.title or val.start_label)
            bot.user_walk()
            here = self.s.state.room
            if here and val.resolved and val.steps and val.steps[0].room and not any(st.room == here for st in val.steps):
                self.app.plan_route(lambda ask: bot.goto(val.steps[0].room, then=val, ask=ask), "to the loop's start")
            else:
                bot.start_path(val, loop=True)
        self.destroy()

    DIST_MAX = 25

    def _loop_start(self, mp):
        """The map room a loop starts in: its resolved first step, else the one MME room with its start code."""
        if getattr(mp, "resolved", False) and mp.steps and mp.steps[0].room:
            return tuple(mp.steps[0].room)
        w = self.s.world
        for h in (mp.steps[0].hash if mp.steps else None, getattr(mp, "start_hash", None)):
            rooms = list((getattr(w, "by_hash", None) or {}).get(h or "", []))
            if len(rooms) == 1:
                return tuple(rooms[0])
        return None

    def _shown_rooms(self):
        """(iid, key, label) of every room row in the list, top to bottom, each room once."""
        out, seen = [], set()

        def walk(parent):
            for iid in self.tree.get_children(parent):
                if iid == getattr(self, "_dist_gid", None):
                    continue                             # (already measured)
                it = self._items.get(iid)
                if it and it[0] == "room" and tuple(it[1]) not in seen:
                    seen.add(tuple(it[1]))
                    out.append((iid, tuple(it[1]), self.tree.item(iid, "text").strip()))
                walk(iid)
        walk("")
        return out

    def distances(self):
        """qzyphus 12-07 ('multiple path preview'): the steps from here to each room the search shows — or to the
        rooms you Ctrl-clicked — nearest first, in a group at the top. Capped at DIST_MAX so a bare list of every
        room can't hang it. Same planner as Go (doors, items, danger), off the window's thread."""
        here = self.s.state.room
        if not here:
            self.note.configure(text="Not sure which room you're in yet — look around and try again.")
            return
        rows = self._shown_rooms()
        picked = [r for r in rows if r[0] in set(self.tree.selection())]
        if len(picked) >= 2:
            rows, how = picked, f"the {len(picked)} you picked"
        elif not rows:
            self.note.configure(text="Search for something first (e.g. general store), then Distances.")
            return
        else:
            how = (f"the first {self.DIST_MAX} of {len(rows)} — search narrower for the rest"
                   if len(rows) > self.DIST_MAX else f"{len(rows)} rooms")
        rows = rows[:self.DIST_MAX]
        bot = self.s.bot
        self.note.configure(text=f"Measuring {len(rows)} routes…")

        def fn(_ask):
            old = getattr(bot, "_quiet_plan", False)
            bot._quiet_plan = True                       # no 'careful — dangerous lair' line for each one
            out = []
            try:
                for iid, key, label in rows:
                    try:
                        r = bot.plan_route(here, key, None)
                    except Exception:
                        r = None
                    out.append((key, label, None if r is None else len(r)))
            finally:
                bot._quiet_plan = old
            return out

        def done(res, err):
            try:
                if not self.winfo_exists():
                    return
            except tk.TclError:
                return
            if err is not None or not res:
                self.note.configure(text=f"Couldn't measure: {err}" if err else "Nothing to measure")
                return
            self._show_distances(res, how)
        from . import bgplan
        bgplan.plan(self.s, fn, done=done, after=self.app.root.after)

    def _show_distances(self, res, how=None):
        """Measured rooms stay at the top while you search for something else and measure again — so a few general
        stores and a few smithies end up in one nearest-first list (qzyphus: 'add a few destinations to compare')."""
        keep = self.__dict__.setdefault("_dist_res", {})
        for key, label, n in res:
            keep[key] = (key, label, n)
        old = getattr(self, "_dist_gid", None)
        if old and self.tree.exists(old):
            self.tree.delete(old)
        res = sorted(keep.values(), key=lambda x: (x[2] is None, x[2] or 0))
        if how is None:                                  # (re-shown after a new search: leave the selection be)
            gid = self._dist_gid = self.tree.insert("", 0, text="📏 Nearest first — steps from here", open=True)
            for key, label, n in res:
                iid = self.tree.insert(gid, "end", text=f"   {n:>4} steps · {label}" if n is not None
                                       else f"   no way · {label}")
                self._items[iid] = ("room", key)
            return
        gid = self._dist_gid = self.tree.insert("", 0, text="📏 Nearest first — steps from here", open=True)
        first = None
        for key, label, n in res:
            iid = self.tree.insert(gid, "end", text=f"   {n:>4} steps · {label}" if n is not None
                                   else f"   no way · {label}")
            self._items[iid] = ("room", key)
            first = first or iid
        self.tree.see(gid)
        self._select(first)
        ok = sum(1 for r in res if r[2] is not None)
        self.note.configure(text=f"Measured {how}: {ok} reachable. Preview route… shows the way, Go walks it.")

    def preview(self):
        """'Preview route…' (0.8.208, Dan): the way it would take, with rooms to strike off before going."""
        sel = self.tree.selection()
        if not sel or sel[0] not in self._items:
            self._first()
            sel = self.tree.selection()
        item = self._items.get(sel[0]) if sel else None
        if item and item[0] == "loop":
            # a loop: the way to its first room (a player's report, 12-13: the button did nothing on an imported
            # MegaMUD loop — say why when its start isn't a room on the map)
            key = self._loop_start(item[1])
            if not key:
                from tkinter import messagebox
                messagebox.showinfo(
                    "Preview route",
                    f"'{item[1].title or item[1].start_label}' starts in a room MudPilot can't find on the map "
                    "(the MegaMUD loop's room codes don't match any MME room), so there's no room number to show "
                    "a route to, and Go can only start it while you're standing on it.\n\nTo get there: walk your "
                    "MegaMUD path that ends at the loop's start (pick it in Paths), then Go the loop. To give the loop "
                    "room numbers, walk it once with the Map window's Record Loop: the copy it saves uses MME's "
                    "rooms, so Preview route and Go to work from anywhere.", parent=self)
                return
            item = ("room", key)
        if not item or item[0] not in ("room", "outside"):
            self.note.configure(text="Pick a room to preview the way there")
            return
        from .routepreview import open_preview
        label = self.tree.item(sel[0], "text").strip().lstrip("↳ ").strip()
        # '↳ outside <boss>'s room' rows preview the way to the room next door (a player's report, 12-13: the
        # button did nothing on them — only plain room rows were taken)
        open_preview(self.app, tuple(item[1]), label, outside=item[0] == "outside")
        self.destroy()
