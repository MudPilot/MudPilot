"""Game Data rules at three levels (Dan, 12-13: "change monsters / loot for the entire bbs, or as default for all
mudpilot instances, or for character only — Dimebag only collects diamonds, but every character attacks nanati
sorceress first").

  all   — every character in this install:      <data root>\\shared\\gamedata.json
  board — every character playing this board:   <data root>\\shared\\boards\\<board>\\gamedata.json
  char  — this character only:                  its settings (as before)

The character's own rule wins, then the board's, then the all-characters one. A character can put a shared rule back
to normal for itself with "normal" (an item rule 'diamond: normal', an order / attitude of "normal").

Covers Game Data → Monsters (attitude, attack order, per-monster spell) and Game Data → Items (the item rules)."""
from __future__ import annotations

import json
import os
import time

from . import config

FIELDS = ("monster_attitude", "monster_order", "monster_spells", "item_rules")
SCOPES = ("char", "board", "all")
NORMAL = "normal"
_cache: dict = {}            # path -> [checked_at, mtime, data]
RECHECK = 2.0                # seconds between looks at a shared file (other characters may change it)


def scope_label(scope: str, board: str = "") -> str:
    return {"char": "this character", "board": f"everyone on {board or 'this board'}",
            "all": "every character"}.get(scope, scope)


def _board(cfg) -> str:
    return getattr(cfg, "board", "") or config.DEFAULT_BOARD


def _path(scope: str, board: str) -> str:
    if scope == "all":
        return os.path.join(config.SHARED_DIR, "gamedata.json")
    return os.path.join(config.shared_board_dir(board), "gamedata.json")


def _load(path: str) -> dict:
    now = time.time()
    c = _cache.get(path)
    if c and now - c[0] < RECHECK:
        return c[2]
    try:
        mt = os.path.getmtime(path)
    except OSError:
        _cache[path] = [now, None, {}]
        return {}
    if c and c[1] == mt:
        c[0] = now
        return c[2]
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            d = {}
    except (OSError, ValueError):
        d = (c[2] if c else {})
    _cache[path] = [now, mt, d]
    return d


def _empty(field):
    return [] if field == "item_rules" else {}


def layer(cfg, scope: str, field: str):
    """One level's own value (a copy)."""
    if scope == "char":
        v = getattr(cfg, field, None)
    else:
        v = _load(_path(scope, _board(cfg))).get(field)
    if field == "item_rules":
        return list(v or [])
    return dict(v or {})


def set_layer(cfg, scope: str, field: str, value) -> None:
    if scope == "char":
        setattr(cfg, field, value)
        cfg.save()
        return
    path = _path(scope, _board(cfg))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            d = {}
    except (OSError, ValueError):
        d = {}
    d[field] = value
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1)
    os.replace(tmp, path)
    _cache.pop(path, None)


def _rule_key(ln) -> str:
    return str(ln).split(":", 1)[0].strip().lower() if ":" in str(ln) else ""


def _rule_spec(ln) -> str:
    return str(ln).split(":", 1)[1].strip().lower() if ":" in str(ln) else ""


# Monsters MudPilot runs from unless you set them otherwise (Dan 12-14) — the lowest level: any rule of yours wins
# (Dan, 12-23: "all the ganghouse guards need to be set to friends by default" — the ten gem / metal guardians in the
#  gang houses: 1 exp, 350 HP; Friend = never start a fight with one, still fought back if it attacks)
GANG_GUARDS = ("ruby", "topaz", "amber", "emerald", "sapphire", "amethyst", "onyx", "silver", "gold", "diamond")
SHIPPED = {"monster_attitude": {"gigantic black ooze": "run", **{f"{g} guardian": "friend" for g in GANG_GUARDS}},
           # (Dan, 12-14: "attack small gibbering horrors above regular ones so we dont end up with 6 monsters in
           #  the room") — your own Game Data → Monsters order for it still wins ('normal' takes this away)
           "monster_order": {"small gibbering horror": "first"}}


# Item rules every character starts with — the lowest level: a rule of yours for the same item wins ("normal" takes
# it away). (Dan, 12-24: "auto pickup black star key default max 2 for everybody" — the key the Mithril Mine / Black
# House ways need; hunting dark cultists for one sent a party round the slums)
SHIPPED_ITEM_RULES = ("black star key: get, max 2",)


def eff(cfg, field: str):
    """What this character goes by: shipped < all < board < character, "normal" taking a rule away."""
    if field == "item_rules":
        mine = list(_eff(cfg, field) or [])
        have = {_rule_key(ln) for ln in mine}
        gone = set()
        for src in [_load(_path(s, _board(cfg))).get(field) for s in ("all", "board")] + [getattr(cfg, field, None)]:
            gone |= {_rule_key(ln) for ln in (src or []) if _rule_spec(ln) == NORMAL}
        return [ln for ln in SHIPPED_ITEM_RULES if _rule_key(ln) not in have | gone] + mine
    base = SHIPPED.get(field)
    if base:
        out = dict(base)
        out.update(_eff(cfg, field) or {})
        own = getattr(cfg, field, None) or {}
        for k, v in own.items():
            if v == NORMAL:
                out.pop(k, None)
        return out
    return _eff(cfg, field)


def _eff(cfg, field: str):
    own = getattr(cfg, field, None)
    shared = [_load(_path(s, _board(cfg))).get(field) for s in ("all", "board")]
    if not any(shared):
        if field == "item_rules":
            return [ln for ln in (own or []) if _rule_spec(ln) != NORMAL] if own else (own or [])
        return {k: v for k, v in own.items() if v != NORMAL} if own and NORMAL in own.values() else (own or {})
    if field == "item_rules":
        out = {}
        for src in shared + [own]:
            for ln in src or []:
                k = _rule_key(ln)
                if k:
                    out[k] = ln
        return [ln for ln in out.values() if _rule_spec(ln) != NORMAL]
    out = {}
    for src in shared + [own]:
        out.update(src or {})
    return {k: v for k, v in out.items() if v != NORMAL}


def source(cfg, field: str, key: str) -> str:
    """Which level the rule for this monster / item comes from: "char", "board", "all" or ""."""
    key = (key or "").lower()
    for s in ("char", "board", "all"):
        v = layer(cfg, s, field)
        if field == "item_rules":
            if any(_rule_key(ln) == key for ln in v):
                return s
        elif key in v:
            return s
    return ""
