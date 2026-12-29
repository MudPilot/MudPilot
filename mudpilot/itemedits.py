"""Your own item details on top of the map data (Dan, 12-29: "let's build full item editor").

Game Data → Items → Add item… / Edit item… The MME map has 2,748 Paradigm items; a board adds new ones (a 'lootbox
of rage') and changes old ones. What you set here is kept in

    <data root>\\shared\\boards\\<board>\\item_edits.json

— for every character playing that board, and a re-import of the map never touches it. On loading the map (and
whenever the file changes: another character saved an edit) the edits go onto world.gear / world.items /
world.item_names, so gear picks, the encumbrance check, selling, chests and item rules all use your numbers.

File: {"version": 1, "items": {"<num>": {field: value, …}}}. An edit to a map item keeps only the fields you
changed. An item you added has "added": true, a number from ADDED_BASE up, and every field. If a later map gets an
item of the same name, the map's wins and yours is set aside (kept in the file, not loaded)."""
from __future__ import annotations

import json
import os
import time

from . import config

ADDED_BASE = 900000
FILE = "item_edits.json"
RECHECK = 5.0               # seconds between looks at the file (another character may have saved an edit)

ITEM_TYPES = {0: "Armour", 1: "Weapon", 2: "Projectile", 3: "Sign", 4: "Food", 5: "Drink", 6: "Light", 7: "Key",
              8: "Container", 9: "Scroll", 10: "Special"}
CURRENCIES = {0: "copper", 1: "silver", 2: "gold", 3: "platinum", 4: "runic"}

# gear fields an edit may set (MME's names), with their default for a new item
GEAR_FIELDS = {"ItemType": 10, "Worn": 0, "ArmourType": 0, "WeaponType": 0, "ArmourClass": 0, "DamageResist": 0,
               "StrReq": 0, "Encum": 0, "Limit": 0, "Price": 0, "Currency": 0, "Gettable": 1, "In Game": 1,
               "Min": 0, "Max": 0, "Accy": 0, "Speed": 0, "UseCount": -1, "Not Droppable": 0,
               "Destroy On Death": 0, "Retain After Uses": 0}
LIST_FIELDS = {"classes": [], "races": [], "abils": {}}
ALL_FIELDS = ("name",) + tuple(GEAR_FIELDS) + tuple(LIST_FIELDS)
# world.items mirrors a few of them
ITEM_MIRROR = {"name": "name", "Price": "price", "Currency": "currency", "Encum": "encum", "Gettable": "gettable"}


def board_of(cfg) -> str:
    return getattr(cfg, "board", "") or config.DEFAULT_BOARD


def path(board: str) -> str:
    return os.path.join(config.shared_board_dir(board), FILE)


def load(board: str) -> dict:
    """{num: {field: value}} — empty when there's no file or it's damaged (never stops MudPilot opening)."""
    try:
        with open(path(board), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    items = d.get("items") if isinstance(d, dict) else None
    out = {}
    for k, v in (items or {}).items() if isinstance(items, dict) else ():
        try:
            num = int(k)
        except (TypeError, ValueError):
            continue
        if isinstance(v, dict):
            out[num] = v
    return out


def _write(board: str, edits: dict) -> None:
    p = path(board)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"version": 1, "items": {str(k): edits[k] for k in sorted(edits)}}, f, indent=1)
    os.replace(tmp, p)


def _norm(field, v):
    """One value the way the map keeps it: ints, abils {int: int}, class/race number lists."""
    if field == "name":
        return str(v or "").strip()
    if field == "abils":
        out = {}
        for a, n in (v or {}).items():
            try:
                if int(n):
                    out[int(a)] = int(n)
            except (TypeError, ValueError):
                continue
        return out
    if field in ("classes", "races"):
        return sorted({int(x) for x in (v or ()) if str(x).strip().lstrip("-").isdigit() and int(x)})
    try:
        return int(v)
    except (TypeError, ValueError):
        return GEAR_FIELDS.get(field, 0)


def _plain(field, v):
    """…and as JSON keeps it (abil numbers as text keys)."""
    v = _norm(field, v)
    return {str(a): n for a, n in v.items()} if field == "abils" else v


# ------------------------------------------------------------------------------------------- the world side
def _orig(world) -> dict:
    o = world.__dict__.get("_item_orig")
    if o is None:
        o = world.__dict__["_item_orig"] = {}
    return o


def _field(world, num, field):
    g = world.gear.get(num) or {}
    if field == "name":
        return (world.items.get(num) or {}).get("name") or g.get("name") or ""
    if field in LIST_FIELDS:
        v = g.get(field)
        return dict(v) if field == "abils" else list(v or [])
    return g.get(field, GEAR_FIELDS.get(field, 0))


def _set(world, num, field, value):
    g = world.gear.setdefault(num, {"num": num, "abils": {}, "classes": [], "races": [], "obtained": ""})
    it = world.items.setdefault(num, {"num": num, "name": "", "price": 0, "currency": 0, "encum": 0, "gettable": 1})
    if field == "name":
        g["name"] = it["name"] = value
        return
    g[field] = value
    if field in ITEM_MIRROR:
        it[ITEM_MIRROR[field]] = value


def map_value(world, num, field):
    """What the map itself says (before your edit)."""
    o = _orig(world).get(num) or {}
    return o[field] if field in o else _field(world, num, field)


def is_added(world, num) -> bool:
    return num in (world.__dict__.get("_item_added") or ())


def is_edited(world, num) -> bool:
    return num in (world.__dict__.get("_item_orig") or {}) and not is_added(world, num)


def _undo(world) -> None:
    """Back to the map data exactly as it loaded."""
    for num, fields in list(_orig(world).items()):
        if num not in world.gear:
            continue
        for f, v in fields.items():
            _set(world, num, f, v)
    for num in list(world.__dict__.get("_item_added") or ()):
        world.gear.pop(num, None)
        world.items.pop(num, None)
    world.__dict__["_item_orig"] = {}
    world.__dict__["_item_added"] = set()


def _after(world) -> None:
    """Names and the caches built from item data."""
    names = world.item_names
    names.clear()
    names.update({i["name"].lower(): i for i in world.items.values() if i.get("name")})
    for k in ("_limited", "_kit_items", "_scenery_names", "_carry_items", "_places"):
        world.__dict__.pop(k, None)


def apply(world, board: str, edits: dict | None = None) -> tuple[int, list]:
    """Put the board's item edits onto a loaded map (again from scratch: safe to call any number of times).
    Returns (how many items it changed or added, names set aside because the map now has them)."""
    if not getattr(world, "gear", None) and not getattr(world, "items", None):
        return 0, []
    if not hasattr(world, "items") or not hasattr(world, "item_names"):
        return 0, []
    _undo(world)
    edits = load(board) if edits is None else edits
    orig, added = _orig(world), world.__dict__["_item_added"]
    n, aside = 0, []
    map_names = {(i.get("name") or "").lower() for i in world.items.values()}
    for num, e in sorted(edits.items()):
        if e.get("added"):
            nm = _norm("name", e.get("name"))
            if not nm or num in world.gear:
                continue
            if nm.lower() in map_names:
                aside.append(nm)                   # the map has it now: its details win
                continue
            added.add(num)
            _set(world, num, "name", nm)
            for f, d in GEAR_FIELDS.items():
                _set(world, num, f, _norm(f, e.get(f, d)))
            for f, d in LIST_FIELDS.items():
                _set(world, num, f, _norm(f, e.get(f, d)))
            world.gear[num]["obtained"] = "Added by you"
            map_names.add(nm.lower())
            n += 1
            continue
        if num not in world.gear:
            continue                               # (a map item that's gone from a newer map)
        keep = {}
        for f in ALL_FIELDS:
            if f in e:
                keep[f] = _field(world, num, f)
                v = _norm(f, e[f])
                if f == "name" and not v:
                    continue
                _set(world, num, f, v)
        if keep:
            orig[num] = keep
            n += 1
    _after(world)
    world.__dict__["_item_edits_mt"] = _mtime(board)
    return n, aside


def _mtime(board):
    try:
        return os.path.getmtime(path(board))
    except OSError:
        return None


def refresh(world, board: str) -> bool:
    """Another character saved an edit: put the file on again. Cheap — looks at the file every RECHECK s."""
    now = time.time()
    if now - world.__dict__.get("_item_edits_at", 0) < RECHECK:
        return False
    world.__dict__["_item_edits_at"] = now
    mt = _mtime(board)
    if mt == world.__dict__.get("_item_edits_mt"):
        return False
    apply(world, board)
    return True


# ------------------------------------------------------------------------------------------- saving
def details(world, num) -> dict:
    """Every field of an item as it is now (your edit on top of the map)."""
    return {f: _field(world, num, f) for f in ALL_FIELDS}


def save(world, board: str, num: int | None, values: dict) -> int:
    """Save an item from the editor. num None = a new item. Keeps only what differs from the map for a map item.
    Puts it on the loaded map at once and returns its number. Raises ValueError for a missing / taken name."""
    nm = _norm("name", values.get("name"))
    if not nm:
        raise ValueError("The item needs a name.")
    edits = load(board)
    for other, i in world.items.items():
        if other != num and (i.get("name") or "").lower() == nm.lower():
            raise ValueError(f"There's already an item called '{i.get('name')}' (#{other}).")
    if num is None or is_added(world, num) or num >= ADDED_BASE:
        if num is None:
            used = set(edits) | set(world.gear) | set(world.items)
            num = max([ADDED_BASE - 1] + [k for k in used if k >= ADDED_BASE]) + 1
        e = {"added": True, "name": nm}
        for f, d in list(GEAR_FIELDS.items()) + list(LIST_FIELDS.items()):
            e[f] = _plain(f, values.get(f, d))
        e["saved"] = time.strftime("%Y-%m-%d %H:%M")
        edits[num] = e
    else:
        e = {}
        for f in ALL_FIELDS:
            if f in values and _norm(f, values[f]) != _norm(f, map_value(world, num, f)):
                e[f] = _plain(f, values[f])
        if e:
            e["saved"] = time.strftime("%Y-%m-%d %H:%M")
            edits[num] = e
        else:
            edits.pop(num, None)                   # back to exactly what the map says
    _write(board, edits)
    apply(world, board, edits)
    return num


def remove(world, board: str, num: int) -> bool:
    """Put a map item back to the map's details, or delete an item you added."""
    edits = load(board)
    if num not in edits:
        return False
    edits.pop(num)
    _write(board, edits)
    apply(world, board, edits)
    return True
