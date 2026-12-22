"""Equipment window (Dan, 12-21): every worn slot in a row — what's in it, or Empty so missing slots stand out — with a
drop-down per slot to try other pieces (another corselet: see what your AC would be). Totals (AC, DR, MR, regen,
resists, encumbrance) follow what's picked, against what you wear now. Current / Best / My picks: Best fills the best piece per slot
for AC / DR / MR / regen / a resist that your class, race, level and strength can use (gearcalc: the Inventory
calculator's maths and MME's usability rules); Current is what you wear."""
from __future__ import annotations

import re
import tkinter as tk
from tkinter import ttk

from . import gearcalc as G
from .windows import BG, PANEL, TEXT, MUTED, ACCENT, AMBER, GRID

STATS = [
    ("ac", "AC", G.ac),
    ("dr", "DR", G.dr),
    ("mr", "MR", lambda g: g["abils"].get(36, 0)),
    ("hpr", "HP rgn", lambda g: g["abils"].get(123, 0)),
    ("mar", "MA rgn", lambda g: g["abils"].get(145, 0)),
    ("rfir", "rFir", lambda g: g["abils"].get(5, 0)),
    ("rcol", "rCol", lambda g: g["abils"].get(3, 0)),
    ("rlit", "rLit", lambda g: g["abils"].get(66, 0)),
    ("enc", "Enc", lambda g: int(g.get("Encum") or 0)),
]
STAT_FN = {k: f for k, _l, f in STATS}

BEST_FOR = ["Armour class (AC)", "Damage resist (DR)", "AC + DR", "Magic resist (36)", "HP regen (123)",
            "Mana regen (145)", "Resist fire (5)", "Resist cold (3)", "Resist lightning (66)"]
BEST_FOR += [k for k in G.GOALS if k not in BEST_FOR]
BEST_LABEL = {"Magic resist (36)": "Magic resist (MR)", "HP regen (123)": "HP regen (+rest)",
              "Mana regen (145)": "Mana regen", "Resist fire (5)": "Resist fire", "Resist cold (3)": "Resist cold",
              "Resist lightning (66)": "Resist lightning"}
LABEL_GOAL = {BEST_LABEL.get(k, k): k for k in BEST_FOR}

SLOTS = ["Weapon", "Off-Hand", "Head", "Ears", "Eyes", "Face", "Neck", "Back", "Torso", "Arms", "Wrist 1",
         "Wrist 2", "Hands", "Finger 1", "Finger 2", "Waist", "Legs", "Feet"]
EMPTY = "Empty"
TWO_HANDED = "— two-handed weapon"
MAX_CHOICES = 60

# the game's own word for where a piece is worn → our slot (MME's data is sometimes off: the skull mask is "Ears" there)
GAME_SLOT = {"head": "Head", "ears": "Ears", "eyes": "Eyes", "face": "Face", "neck": "Neck", "back": "Back",
             "torso": "Torso", "arms": "Arms", "wrist": "Wrist", "hands": "Hands", "finger": "Finger",
             "waist": "Waist", "legs": "Legs", "feet": "Feet", "off-hand": "Off-Hand", "offhand": "Off-Hand",
             "shield": "Off-Hand", "weapon hand": "Weapon", "two handed": "Weapon", "wielded": "Weapon",
             "weapon": "Weapon"}


def enc_word(pct: float) -> str:
    """MajorMUD: up to 33% None, up to 66% Medium, then Heavy."""
    return "None" if pct <= 33 else "Medium" if pct <= 66 else "Heavy"


def two_handed(g) -> bool:
    return bool(g) and int(g.get("ItemType") or 0) == 1 and int(g.get("WeaponType") or 0) in (1, 3)


def slot_base(slot: str) -> str:
    return slot.split(" ")[0]


def item_slot(g) -> str:
    return "Weapon" if int(g.get("ItemType") or 0) == 1 else G.WORN_SLOT.get(int(g.get("Worn") or 0), "")


def worn_by_slot(world, carrying: str) -> dict:
    """{slot: gear} from 'i', by the game's slot word (MME's worn code only when the game's word is unknown)."""
    from .gamestate import worn_list
    names = getattr(world, "_eq_names", None)
    if names is None:
        names = world._eq_names = {g["name"].lower(): g for g in world.gear.values()}
    out = {}
    for item, where in worn_list(carrying or ""):
        g = names.get(item.lower())
        if not g:
            continue
        base = GAME_SLOT.get(where.lower()) or item_slot(g)
        if base in ("Finger", "Wrist"):
            base = f"{base} 1" if f"{base} 1" not in out else f"{base} 2"
        if base in SLOTS and base not in out:
            out[base] = g
    return out


def _kind(name: str) -> str:
    return (name or "").lower().split()[-1] if name else ""


def board_slots(world, worn: dict) -> dict:
    """{item kind → slot} learned from your own gear where the game's slot isn't MME's (Dan, 12-21: "some boards make
    ears a separate slot… 100% stock masks were worn on the ears" — on Omni the skull mask says (Face)): every
    '… mask' is then a Face item on this board."""
    out = {}
    for sl, g in worn.items():
        if g and sl != "Weapon":
            base = slot_base(sl)
            if item_slot(g) != base:
                out[_kind(g["name"])] = base
    return out


def slot_of(g, remap=None) -> str:
    if remap and int(g.get("ItemType") or 0) != 1:
        k = _kind(g["name"])
        if k in remap:
            return remap[k]
    return item_slot(g)


def char_for(state, settings, world) -> G.Char:
    cls = next((k for k, v in world.classes.items() if v["Name"].lower() == (state.char_class or "").lower()), 0)
    race = next((k for k, v in world.races.items() if v["Name"].lower() == (state.race or "").lower()), 0)
    return G.Char(cls=cls, race=race, level=int(state.level or getattr(settings, "char_level", 0) or 0),
                  strength=int(state.strength or 0))


def choices(world, slot: str, ch: G.Char, goal, worn=None, limited=True, skip=(), remap=None) -> list:
    """Items you could wear in a slot: usable by you, best first for the goal (then AC), at most MAX_CHOICES — and
    what you wear there now, whatever it is."""
    base = slot_base(slot)
    ch = G.Char(**{**ch.__dict__, "include_limited": limited})
    out = []
    for g in world.gear.values():
        if slot_of(g, remap) != base:
            continue
        if base != "Weapon" and int(g.get("Worn") or 0) <= 0:
            continue
        if not G.usable(world, g, ch)[0]:
            continue
        if g["num"] in skip:
            continue
        if base == "Weapon" and ch.cls and not G.class_can_wield(world, g, ch.cls)[0]:
            continue
        out.append(g)
    out.sort(key=lambda g: (-G.score(g, goal), -G.ac(g), -G.dr(g), g["name"]))
    out = out[:MAX_CHOICES]
    if worn is not None and all(g["num"] != worn["num"] for g in out):
        out.insert(0, worn)
    return out


def totals(picks: dict) -> dict:
    return {k: sum(f(g) for g in picks.values() if g) for k, f in STAT_FN.items()}


def best_picks(world, ch: G.Char, goal_key: str, worn: dict, limited=True) -> dict:
    """Best piece per slot for the goal, from the same lists the drop-downs show; a slot where nothing beats what you
    wear keeps it. The second ring / wrist gets the next best, or the same again when it isn't a limited item."""
    goal = G.GOALS[goal_key]
    remap = board_slots(world, worn)
    out = dict(worn)
    for slot in SLOTS:
        if slot == "Weapon":
            continue
        skip = {g["num"] for sl, g in worn.items() if g and sl != slot}
        lst = choices(world, slot, ch, goal, None, limited, skip, remap)
        if slot.endswith(" 2"):
            first = out.get(slot[:-1] + "1")
            if first is not None and int(first.get("Limit") or 0):
                lst = [g for g in lst if g["num"] != first["num"]]
        cur = worn.get(slot)
        if lst and G.score(lst[0], goal) > (G.score(cur, goal) if cur else 0) + 1e-9:
            out[slot] = lst[0]
    if two_handed(out.get("Weapon")):
        out.pop("Off-Hand", None)
    return out


def _f(v) -> str:
    if not v:
        return ""
    return G.fmt(round(v, 1)) if isinstance(v, float) else str(v)


def short(g) -> str:
    bits = [f"{lbl} {_f(f(g))}" for k, lbl, f in STATS if k != "enc" and f(g)]
    return g["name"] + (f"   ({', '.join(bits[:3])})" if bits else "")


class EquipmentPane(tk.Frame):
    COLS = [k for k, _l, _f in STATS]

    def __init__(self, master, app):
        super().__init__(master, bg=BG, padx=12, pady=10)
        self.app = app
        w = app.s.world
        if not getattr(w, "gear", None):
            tk.Label(self, text="The Equipment window needs item data from MME.\nRe-import this board's MME file "
                                "(File → Import MME database) and reopen this window.",
                     bg=BG, fg=MUTED, justify="left").pack(anchor="w", pady=20)
            return
        self.goal = tk.StringVar(value=BEST_LABEL.get(BEST_FOR[0], BEST_FOR[0]))
        self.show = tk.StringVar(value="All")
        self.limited = tk.BooleanVar(value=True)
        self.worn, self.picks, self.opts, self.rows = {}, {}, {}, {}
        self._seq = None

        top = tk.Frame(self, bg=BG)
        top.pack(fill="x")
        tk.Label(top, text="Equipment", bg=BG, fg=TEXT, font=("Segoe UI Semibold", 14)).pack(side="left")
        self.who = tk.Label(top, text="", bg=BG, fg=MUTED, font=("Segoe UI", 9))
        self.who.pack(side="left", padx=12, pady=(4, 0))
        ttk.Button(top, text="Read my inventory", command=self.read_inv).pack(side="right")

        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x", pady=(8, 0))
        # (Dan, 12-21: "I'd like to see what best is… maybe a best/current button")
        self.mode = tk.StringVar(value="Current")
        seg = tk.Frame(bar, bg=GRID, padx=1, pady=1)
        seg.pack(side="left")
        self.seg = {}
        for v in ("Current", "Best", "My picks"):
            b = tk.Radiobutton(seg, text=v, value=v, variable=self.mode, indicatoron=False, command=self._mode,
                               bg=PANEL, fg=TEXT, selectcolor=ACCENT, activebackground=GRID, activeforeground=TEXT,
                               relief="flat", bd=0, padx=14, pady=4, font=("Segoe UI", 10))
            b.pack(side="left", padx=(0 if v == "Current" else 1, 0))
            self.seg[v] = b
        tk.Label(bar, text="Best for", bg=BG, fg=TEXT).pack(side="left", padx=(14, 0))
        gc = ttk.Combobox(bar, textvariable=self.goal, values=[BEST_LABEL.get(k, k) for k in BEST_FOR], width=20,
                          state="readonly")
        gc.pack(side="left", padx=6)
        gc.bind("<<ComboboxSelected>>", lambda e: self._goal_changed())
        ttk.Checkbutton(bar, text="Include limited items", variable=self.limited,
                        command=self._rebuild_choices).pack(side="left", padx=(10, 0))
        sh = tk.Frame(bar, bg=BG)
        sh.pack(side="right")
        tk.Label(sh, text="Show", bg=BG, fg=MUTED).pack(side="left", padx=(0, 4))
        for v in ("All", "Empty", "Changed"):
            ttk.Radiobutton(sh, text=v, value=v, variable=self.show, command=self._layout).pack(side="left", padx=3)

        # totals: three cards
        cards = tk.Frame(self, bg=BG)
        cards.pack(fill="x", pady=(10, 8))
        self.card_now = self._card(cards, "Wearing now")
        self.card_pick = self._card(cards, "With these picks")
        self.card_empty = self._card(cards, "Empty slots")

        # the slot grid
        self.grid_fr = tk.Frame(self, bg=PANEL, highlightthickness=1, highlightbackground=GRID)
        self.grid_fr.pack(fill="both", expand=True)
        heads = ["Slot", "Item"] + [lbl for _k, lbl, _f2 in STATS] + [""]
        for c, h in enumerate(heads):
            tk.Label(self.grid_fr, text=h, bg=PANEL, fg=MUTED, font=("Segoe UI Semibold", 9),
                     anchor="w" if c < 2 else "e").grid(row=0, column=c, sticky="ew", padx=6, pady=(6, 4))
        self.grid_fr.grid_columnconfigure(1, weight=1)
        for slot in SLOTS:
            self._make_row(slot)
        self.note = tk.Label(self, text="Pick another piece in any slot to see what it does to your totals. "
                                        "Double-click a slot name for the picked item's full stats and where to get it.",
                             bg=BG, fg=MUTED, font=("Segoe UI", 9), wraplength=1000, justify="left")
        self.note.pack(anchor="w", pady=(6, 0))
        self.reset()
        self._poll()

    # ---- layout pieces
    def _card(self, parent, title):
        f = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=GRID, padx=12, pady=8)
        f.pack(side="left", fill="both", expand=True, padx=(0, 8))
        tk.Label(f, text=title.upper(), bg=PANEL, fg=MUTED, font=("Segoe UI Semibold", 8)).pack(anchor="w")
        body = tk.Label(f, text="", bg=PANEL, fg=TEXT, font=("Segoe UI", 10), justify="left", anchor="w")
        body.pack(anchor="w", fill="x", pady=(2, 0))
        return body

    def _make_row(self, slot):
        lab = tk.Label(self.grid_fr, text=slot, bg=PANEL, fg=TEXT, font=("Segoe UI", 10), anchor="w", cursor="hand2")
        var = tk.StringVar()
        cb = ttk.Combobox(self.grid_fr, textvariable=var, state="readonly", width=48)
        cb.bind("<<ComboboxSelected>>", lambda e, s=slot: self._picked(s))
        lab.bind("<Double-1>", lambda e, s=slot: self._details(s))
        cells = {k: tk.Label(self.grid_fr, text="", bg=PANEL, fg=TEXT, font=("Segoe UI", 10), anchor="e", width=6)
                 for k in self.COLS}
        mark = tk.Label(self.grid_fr, text="", bg=PANEL, fg=MUTED, font=("Segoe UI", 9), anchor="w", width=10)
        self.rows[slot] = {"lab": lab, "var": var, "cb": cb, "cells": cells, "mark": mark}

    def _layout(self):
        show = self.show.get()
        r = 1
        for slot in SLOTS:
            row = self.rows[slot]
            widgets = [row["lab"], row["cb"]] + [row["cells"][k] for k in self.COLS] + [row["mark"]]
            pick, cur = self.picks.get(slot), self.worn.get(slot)
            visible = show == "All" or (show == "Empty" and cur is None and not self._blocked(slot)) or \
                (show == "Changed" and (pick or {}).get("num") != (cur or {}).get("num"))
            for c, wdg in enumerate(widgets):
                if visible:
                    wdg.grid(row=r, column=c, sticky="ew", padx=6, pady=2)
                else:
                    wdg.grid_remove()
            r += 1 if visible else 0

    # ---- data
    def _char(self):
        s = self.app.s
        return char_for(s.state, s.settings, s.world)

    def _goal(self):
        return G.GOALS[LABEL_GOAL.get(self.goal.get(), BEST_FOR[0])]

    def _blocked(self, slot):
        return slot == "Off-Hand" and two_handed(self.picks.get("Weapon"))

    def _rebuild_choices(self):
        w, ch, goal = self.app.s.world, self._char(), self._goal()
        for slot in SLOTS:
            skip = {g["num"] for sl, g in self.worn.items() if g and sl != slot}
            opts = choices(w, slot, ch, goal, self.worn.get(slot), self.limited.get(), skip,
                           board_slots(w, self.worn))
            pick = self.picks.get(slot)
            if pick is not None and all(g["num"] != pick["num"] for g in opts):
                opts.insert(0, pick)
            self.opts[slot] = opts
            cur = self.worn.get(slot)
            vals = [EMPTY] + [("★ " if cur and g["num"] == cur["num"] else "") + short(g) for g in opts]
            self.rows[slot]["cb"].configure(values=vals)
        self._show()

    def _mode(self):
        m = self.mode.get()
        if m == "Current":
            self.reset()
        elif m == "Best":
            self.fill_best()
        else:
            self.picks = dict(getattr(self, "_mine", None) or self.picks)
            self._rebuild_choices()

    def _goal_changed(self):
        if self.mode.get() == "Best":
            self.fill_best()
        else:
            self._rebuild_choices()           # (the drop-downs re-sort for the new goal)

    def _picked(self, slot):
        i = self.rows[slot]["cb"].current()
        self.picks[slot] = None if i <= 0 else self.opts[slot][i - 1]
        if slot == "Weapon" and two_handed(self.picks[slot]):
            self.picks["Off-Hand"] = None
        self._mine = dict(self.picks)
        self.mode.set("My picks")
        self._show()

    def _details(self, slot):
        g = self.picks.get(slot) or self.worn.get(slot)
        if g:
            from .windows import item_window
            item_window(self.app, g)

    def reset(self):
        s = self.app.s
        self._seq = getattr(s.state, "inv_seq", None)
        self.worn = worn_by_slot(s.world, s.state.carrying)
        self.picks = dict(self.worn)
        self.mode.set("Current")
        ch = self._char()
        w = s.world
        cls = w.classes.get(ch.cls, {}).get("Name") if ch.cls else "any class"
        race = w.races.get(ch.race, {}).get("Name") if ch.race else "any race"
        self.who.configure(text=f"{cls} · {race} · level {ch.level or '?'} · str {ch.strength or '?'}")
        self._rebuild_choices()

    def fill_best(self):
        self.mode.set("Best")
        self.picks = best_picks(self.app.s.world, self._char(), LABEL_GOAL.get(self.goal.get(), BEST_FOR[0]),
                                self.worn, self.limited.get())
        self._rebuild_choices()

    def read_inv(self):
        if self.app.s.telnet.connected:
            self.app.s.send("i")

    def _poll(self):
        """A fresh 'i' (you changed gear) → start again from what you wear."""
        try:
            if getattr(self.app.s.state, "inv_seq", None) != self._seq:
                best = self.mode.get() == "Best"
                self.reset()
                if best:
                    self.mode.set("Best")
                    self.fill_best()
            self.after(2000, self._poll)
        except tk.TclError:
            pass

    # ---- drawing
    def _enc(self, tot):
        enc = getattr(self.app.s.state, "enc", None)
        if not enc or not enc[1]:
            return None
        now = totals(self.worn)["enc"]
        cur = enc[0] - now + tot["enc"]
        return cur, enc[1], 100 * cur / enc[1]

    def _sum(self, tot, ref=None):
        def one(k, lbl):
            v = tot[k]
            d = v - ref[k] if ref else 0
            s = f"{lbl} {_f(v) or 0}"
            if ref and abs(d) > 1e-9:
                s += f" ({'+' if d > 0 else ''}{_f(d)})"
            return s
        line1 = "   ".join(one(k, l) for k, l in (("ac", "AC"), ("dr", "DR"), ("mr", "MR")))
        extra = [one(k, l) for k, l in (("hpr", "HP rgn"), ("mar", "MA rgn"), ("rfir", "rFir"), ("rcol", "rCol"),
                                         ("rlit", "rLit")) if tot[k] or (ref and ref[k])]
        e = self._enc(tot)
        enc = (f"Enc {e[0]:,} / {e[1]:,}  ({e[2]:.0f}%, {enc_word(e[2])})" if e else "Enc — read your inventory")
        return line1 + ("\n" + "   ".join(extra) if extra else "") + "\n" + enc

    def _show(self):
        now, pick = totals(self.worn), totals(self.picks)
        self.card_now.configure(text=self._sum(now) if self.worn else "Nothing worn found yet —\n"
                                                                      "click Read my inventory (or type i).")
        changed = any((self.picks.get(s) or {}).get("num") != (self.worn.get(s) or {}).get("num") for s in SLOTS)
        self.card_pick.configure(text=self._sum(pick, now) if changed else "Same as now — click Best, or pick other\n"
                                 "pieces in the slots below.", fg=TEXT)
        e = self._enc(pick)
        if changed and e and enc_word(e[2]) != enc_word(self._enc(now)[2] if self._enc(now) else 0):
            self.card_pick.configure(fg=AMBER)
        empty = [s for s in SLOTS if s != "Weapon" and self.worn.get(s) is None and not
                 (s == "Off-Hand" and two_handed(self.worn.get("Weapon")))]
        self.card_empty.configure(text=", ".join(empty) if empty else "None — every slot is filled",
                                  fg=AMBER if empty else ACCENT)
        for slot in SLOTS:
            row = self.rows[slot]
            g, cur = self.picks.get(slot), self.worn.get(slot)
            blocked = self._blocked(slot)
            if blocked:
                row["var"].set(TWO_HANDED)
                row["cb"].configure(state="disabled")
            else:
                row["cb"].configure(state="readonly")
                if g is None:
                    row["var"].set(EMPTY)
                else:
                    i = next((n for n, o in enumerate(self.opts.get(slot, [])) if o["num"] == g["num"]), None)
                    row["var"].set(row["cb"]["values"][i + 1] if i is not None else g["name"])
            diff = (g or {}).get("num") != (cur or {}).get("num")
            empty_now = g is None and not blocked and slot != "Weapon"
            row["lab"].configure(fg=AMBER if empty_now else (ACCENT if diff else TEXT))
            for k in self.COLS:
                v = STAT_FN[k](g) if g else 0
                d = v - (STAT_FN[k](cur) if cur else 0)
                fg = TEXT if not diff or abs(d) < 1e-9 else ("#5cff7a" if (d > 0) != (k == "enc") else "#ff6b6b")
                row["cells"][k].configure(text=_f(v), fg=fg)
            row["mark"].configure(text="changed" if diff else ("empty" if empty_now else ""),
                                  fg=ACCENT if diff else AMBER)
        self._layout()
