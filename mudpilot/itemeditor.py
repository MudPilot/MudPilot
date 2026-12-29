"""Game Data → Items → Add item… / Edit item…: one item's details (itemedits.py keeps them for the board)."""
from __future__ import annotations

import re
import tkinter as tk
from tkinter import ttk, messagebox

from . import gearcalc as G
from . import itemedits as E

# (label, MME field, kind) — kind: int / tenth (shown as the Gear window shows AC/DR: 10 → 1.0)
NUMBERS = (
    ("Armour class (AC)", "ArmourClass", "tenth"), ("Damage resist (DR)", "DamageResist", "tenth"),
    ("Min damage", "Min", "int"), ("Max damage", "Max", "int"),
    ("Accuracy", "Accy", "int"), ("Speed", "Speed", "int"),
    ("Strength needed", "StrReq", "int"), ("Weight (encumbrance)", "Encum", "int"),
    ("Game limit (0 = none)", "Limit", "int"), ("Uses (-1 = unlimited)", "UseCount", "int"),
)
CHECKS = (("Can be picked up", "Gettable"), ("Not droppable (quest / cursed)", "Not Droppable"),
          ("In the game", "In Game"), ("Destroyed when you die", "Destroy On Death"))
WORN = {0: "(not worn)", **{k: v for k, v in G.WORN_SLOT.items() if k != 1}}
WEAPON_WORN = 1                                   # every MME weapon is Worn 1


def _abil_label(a: int) -> str:
    nm = G.ABIL_NAMES.get(a, f"abil {a}")
    return f"{G.PRETTY.get(nm, nm)} ({a})"


def _names(table: dict) -> dict:
    return {int(k): (v.get("Name") or f"#{k}") for k, v in (table or {}).items()}


class ItemEditor(tk.Toplevel):
    def __init__(self, master, app, num=None, on_saved=None, name=""):
        super().__init__(master)
        self.app, self.s, self.num, self.on_saved = app, app.s, num, on_saved
        self.world = self.s.world
        self.board = E.board_of(self.s.settings)
        new = num is None
        self.title("Add item" if new else f"Edit item #{num}")
        self.transient(master.winfo_toplevel())
        self.resizable(True, True)
        v = E.details(self.world, num) if not new else \
            {"name": name, **E.GEAR_FIELDS, "classes": [], "races": [], "abils": {}}
        self.vars = {}
        f = ttk.Frame(self, padding=10)
        f.pack(fill="both", expand=True)

        top = ttk.Frame(f)
        top.pack(fill="x")
        ttk.Label(top, text="Name").grid(row=0, column=0, sticky="w")
        self.vars["name"] = tk.StringVar(value=v["name"])
        ttk.Entry(top, textvariable=self.vars["name"], width=34).grid(row=0, column=1, sticky="we", padx=6)
        ttk.Label(top, text="Type").grid(row=0, column=2, sticky="w", padx=(10, 0))
        self.type_v = tk.StringVar(value=E.ITEM_TYPES.get(int(v["ItemType"]), "Special"))
        tcb = ttk.Combobox(top, textvariable=self.type_v, values=list(E.ITEM_TYPES.values()), state="readonly", width=12)
        tcb.grid(row=0, column=3, sticky="w", padx=6)
        tcb.bind("<<ComboboxSelected>>", lambda e: self._type_changed())

        ttk.Label(top, text="Worn on").grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.worn_v = tk.StringVar(value=WORN.get(int(v["Worn"]), "(not worn)"))
        self.worn_cb = ttk.Combobox(top, textvariable=self.worn_v, values=list(WORN.values()), state="readonly",
                                    width=14)
        self.worn_cb.grid(row=1, column=1, sticky="w", padx=6, pady=(6, 0))
        ttk.Label(top, text="Armour").grid(row=1, column=2, sticky="w", padx=(10, 0), pady=(6, 0))
        arm = sorted(set(G.ARMOUR_TYPES.values()), key=list(G.ARMOUR_TYPES.values()).index)
        self.arm_v = tk.StringVar(value=G.ARMOUR_TYPES.get(int(v["ArmourType"]), "Natural"))
        self.arm_cb = ttk.Combobox(top, textvariable=self.arm_v, values=arm, state="readonly", width=12)
        self.arm_cb.grid(row=1, column=3, sticky="w", padx=6, pady=(6, 0))
        ttk.Label(top, text="Weapon").grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.wep_v = tk.StringVar(value=G.WEAPON_TYPES.get(int(v["WeaponType"]), "1H blunt"))
        self.wep_cb = ttk.Combobox(top, textvariable=self.wep_v, values=list(G.WEAPON_TYPES.values()),
                                   state="readonly", width=14)
        self.wep_cb.grid(row=2, column=1, sticky="w", padx=6, pady=(6, 0))
        self._arm_raw = int(v["ArmourType"])
        top.columnconfigure(1, weight=1)

        nums = ttk.LabelFrame(f, text="Numbers", padding=6)
        nums.pack(fill="x", pady=(8, 0))
        for i, (lab, fld, kind) in enumerate(NUMBERS):
            r, c = divmod(i, 2)
            ttk.Label(nums, text=lab).grid(row=r, column=c * 2, sticky="w", padx=(0 if c == 0 else 14, 4), pady=1)
            val = int(v.get(fld) or 0)
            sv = tk.StringVar(value=(f"{val / 10:g}" if kind == "tenth" else str(val)))
            self.vars[fld] = sv
            ttk.Entry(nums, textvariable=sv, width=9).grid(row=r, column=c * 2 + 1, sticky="w", pady=1)
        r = len(NUMBERS) // 2 + 1
        ttk.Label(nums, text="Price").grid(row=r, column=0, sticky="w", pady=1)
        pf = ttk.Frame(nums)
        pf.grid(row=r, column=1, columnspan=3, sticky="w")
        self.vars["Price"] = tk.StringVar(value=str(int(v.get("Price") or 0)))
        ttk.Entry(pf, textvariable=self.vars["Price"], width=9).pack(side="left")
        self.cur_v = tk.StringVar(value=E.CURRENCIES.get(int(v.get("Currency") or 0), "copper"))
        ttk.Combobox(pf, textvariable=self.cur_v, values=list(E.CURRENCIES.values()), state="readonly",
                     width=9).pack(side="left", padx=4)

        ck = ttk.Frame(f)
        ck.pack(fill="x", pady=(6, 0))
        self.checks = {}
        for i, (lab, fld) in enumerate(CHECKS):
            bv = tk.BooleanVar(value=bool(int(v.get(fld) or 0)))
            self.checks[fld] = bv
            ttk.Checkbutton(ck, text=lab, variable=bv).grid(row=i // 2, column=i % 2, sticky="w", padx=(0, 16))

        ab = ttk.LabelFrame(f, text="Abilities (what the item gives: Max HP, mana regen, crits…)", padding=6)
        ab.pack(fill="both", expand=True, pady=(8, 0))
        self.abils = {int(a): int(n) for a, n in (v.get("abils") or {}).items()}
        self.ab_list = tk.Listbox(ab, height=5, background="#0f1318", foreground="#e0e6ef", borderwidth=0,
                                 highlightthickness=0, activestyle="none", exportselection=False)
        self.ab_list.pack(side="left", fill="both", expand=True)
        abr = ttk.Frame(ab)
        abr.pack(side="left", fill="y", padx=(6, 0))
        self._ab_by_label = {_abil_label(a): a for a in G.ABIL_NAMES if a}
        self.ab_pick = tk.StringVar()
        ttk.Combobox(abr, textvariable=self.ab_pick, values=sorted(self._ab_by_label, key=str.lower),
                     width=26).pack(anchor="w")
        vr = ttk.Frame(abr)
        vr.pack(anchor="w", pady=4)
        ttk.Label(vr, text="Value").pack(side="left")
        self.ab_val = tk.StringVar(value="1")
        ttk.Entry(vr, textvariable=self.ab_val, width=7).pack(side="left", padx=4)
        ttk.Button(abr, text="Add / change", command=self._ab_add).pack(anchor="w")
        ttk.Button(abr, text="Remove", command=self._ab_del).pack(anchor="w", pady=(4, 0))
        self.ab_list.bind("<<ListboxSelect>>", lambda e: self._ab_pick_sel())
        self._ab_fill()

        rest = ttk.LabelFrame(f, text="Only for (blank = anyone; names, comma between)", padding=6)
        rest.pack(fill="x", pady=(8, 0))
        self.cls_names, self.race_names = _names(self.world.classes), _names(self.world.races)
        ttk.Label(rest, text="Classes").grid(row=0, column=0, sticky="w")
        self.vars["classes"] = tk.StringVar(value=", ".join(self.cls_names.get(int(c), f"#{c}") for c in v["classes"]))
        ttk.Entry(rest, textvariable=self.vars["classes"], width=50).grid(row=0, column=1, sticky="we", padx=6)
        ttk.Label(rest, text="Races").grid(row=1, column=0, sticky="w", pady=(4, 0))
        self.vars["races"] = tk.StringVar(value=", ".join(self.race_names.get(int(c), f"#{c}") for c in v["races"]))
        ttk.Entry(rest, textvariable=self.vars["races"], width=50).grid(row=1, column=1, sticky="we", padx=6,
                                                                        pady=(4, 0))
        rest.columnconfigure(1, weight=1)

        note = ("Saved for every character on " + self.board + " — a map re-import keeps it.")
        if not new and E.is_edited(self.world, num):
            note += "  Changed from the map: " + ", ".join(self._changed()) + "."
        elif not new and E.is_added(self.world, num):
            note += "  You added this item."
        ttk.Label(f, text=note, style="Muted.TLabel", wraplength=560, justify="left").pack(anchor="w", pady=(8, 0))
        bb = ttk.Frame(f)
        bb.pack(fill="x", pady=(8, 0))
        ttk.Button(bb, text="Save", command=self._save).pack(side="right")
        ttk.Button(bb, text="Cancel", command=self.destroy).pack(side="right", padx=6)
        if not new and E.is_added(self.world, num):
            ttk.Button(bb, text="Delete item", command=self._remove).pack(side="left")
        elif not new and E.is_edited(self.world, num):
            ttk.Button(bb, text="Put back to the map's details", command=self._remove).pack(side="left")
        self._type_changed()
        self.bind("<Escape>", lambda e: self.destroy())

    # ------------------------------------------------------------------ pieces
    def _type(self) -> int:
        return next((k for k, t in E.ITEM_TYPES.items() if t == self.type_v.get()), 10)

    def _type_changed(self):
        t = self._type()
        self.worn_cb.configure(state="readonly" if t == 0 else "disabled")
        self.arm_cb.configure(state="readonly" if t == 0 else "disabled")
        self.wep_cb.configure(state="readonly" if t == 1 else "disabled")

    def _ab_fill(self):
        self.ab_list.delete(0, "end")
        self._ab_rows = sorted(self.abils, key=lambda a: _abil_label(a).lower())
        for a in self._ab_rows:
            self.ab_list.insert("end", f"{_abil_label(a)}: {self.abils[a]:+d}")

    def _ab_pick_sel(self):
        sel = self.ab_list.curselection()
        if sel:
            a = self._ab_rows[sel[0]]
            self.ab_pick.set(_abil_label(a))
            self.ab_val.set(str(self.abils[a]))

    def _ab_id(self, text):
        if text in self._ab_by_label:
            return self._ab_by_label[text]
        m = re.search(r"\((\d+)\)\s*$", text) or re.match(r"^\s*(\d+)\s*$", text)
        if m:
            return int(m.group(1))
        low = text.strip().lower()
        hit = [a for lab, a in self._ab_by_label.items() if lab.lower().startswith(low)] if low else []
        return hit[0] if len(hit) == 1 else None

    def _ab_add(self):
        a = self._ab_id(self.ab_pick.get())
        try:
            n = int(self.ab_val.get())
        except ValueError:
            messagebox.showerror("Item", "The ability's value has to be a whole number.", parent=self)
            return
        if a is None:
            messagebox.showerror("Item", "Pick an ability from the list (or type its number).", parent=self)
            return
        if n:
            self.abils[a] = n
        else:
            self.abils.pop(a, None)
        self._ab_fill()

    def _ab_del(self):
        sel = self.ab_list.curselection()
        if sel:
            self.abils.pop(self._ab_rows[sel[0]], None)
            self._ab_fill()

    def _ids(self, text, table, what):
        out = []
        by = {n.lower(): k for k, n in table.items()}
        for p in [x.strip() for x in re.split(r"[,;]", text or "") if x.strip()]:
            k = by.get(p.lower())
            if k is None and p.lstrip("#").isdigit():
                k = int(p.lstrip("#"))
            if k is None:
                raise ValueError(f"No {what} called '{p}' on this board.")
            out.append(k)
        return out

    def values(self) -> dict:
        """What's in the window, as itemedits wants it (raises ValueError with a message for a bad entry)."""
        out = {"name": self.vars["name"].get().strip(), "ItemType": self._type()}
        t = out["ItemType"]
        old = E.details(self.world, self.num) if self.num is not None else None
        out["Worn"] = WEAPON_WORN if t == 1 else \
            (next((k for k, s in WORN.items() if s == self.worn_v.get()), 0) if t == 0 else
             (int(old["Worn"]) if old and int(old["ItemType"]) not in (0, 1) else 0))
        if t == 0:
            cur = G.ARMOUR_TYPES.get(self._arm_raw)
            out["ArmourType"] = self._arm_raw if cur == self.arm_v.get() else \
                next((k for k, s in G.ARMOUR_TYPES.items() if s == self.arm_v.get()), 0)
        else:
            out["ArmourType"] = 0 if self.num is None else self._arm_raw
        out["WeaponType"] = next((k for k, s in G.WEAPON_TYPES.items() if s == self.wep_v.get()), 0) \
            if t == 1 else (int(old["WeaponType"]) if old else 0)
        for lab, fld, kind in NUMBERS + (("Price", "Price", "int"),):
            txt = self.vars[fld].get().strip() or "0"
            try:
                out[fld] = int(round(float(txt) * 10)) if kind == "tenth" else int(float(txt))
            except ValueError:
                raise ValueError(f"{lab}: '{txt}' isn't a number.")
        out["Currency"] = next((k for k, s in E.CURRENCIES.items() if s == self.cur_v.get()), 0)
        for fld, bv in self.checks.items():
            out[fld] = 1 if bv.get() else 0
        out["abils"] = dict(self.abils)
        out["classes"] = self._ids(self.vars["classes"].get(), self.cls_names, "class")
        out["races"] = self._ids(self.vars["races"].get(), self.race_names, "race")
        return out

    def _changed(self):
        labels = {"name": "name", "ItemType": "type", "Worn": "slot", "ArmourType": "armour type",
                  "WeaponType": "weapon type", "Currency": "price", "abils": "abilities", "classes": "classes",
                  "races": "races", **{f: lab.split(" (")[0].lower() for lab, f, _k in NUMBERS},
                  **{f: lab.split(" (")[0].lower() for lab, f in CHECKS}, "Price": "price"}
        out = []
        for f in E.ALL_FIELDS:
            if E._norm(f, E._field(self.world, self.num, f)) != E._norm(f, E.map_value(self.world, self.num, f)):
                if labels.get(f, f) not in out:
                    out.append(labels.get(f, f))
        return out or ["nothing"]

    # ------------------------------------------------------------------ buttons
    def _save(self):
        try:
            vals = self.values()
            num = E.save(self.world, self.board, self.num, vals)
        except ValueError as ex:
            messagebox.showerror("Item", str(ex), parent=self)
            return
        except OSError as ex:
            messagebox.showerror("Item", f"Couldn't save the item: {ex}", parent=self)
            return
        try:
            self.s.log(f"Item editor: {'added' if self.num is None else 'saved'} {vals['name']} (#{num}) "
                       f"for everyone on {self.board}")
        except Exception:
            pass
        self.destroy()
        if self.on_saved:
            self.on_saved(num)

    def _remove(self):
        added = E.is_added(self.world, self.num)
        nm = E.details(self.world, self.num)["name"]
        q = (f"Delete '{nm}'? It's only in your item list, so it goes for every character on {self.board}."
             if added else f"Put '{nm}' back to what the map says? Your changes to it are thrown away.")
        if not messagebox.askyesno("Item", q, parent=self):
            return
        try:
            E.remove(self.world, self.board, self.num)
        except OSError as ex:
            messagebox.showerror("Item", f"Couldn't save: {ex}", parent=self)
            return
        try:
            self.s.log(f"Item editor: {'deleted' if added else 'put back to the map'}: {nm}")
        except Exception:
            pass
        self.destroy()
        if self.on_saved:
            self.on_saved(None if added else self.num)
