"""Attack last by area (Dan, 12-24: "miserable's wearing all the +rcol gear so he's tanking in whites, most often if
they aren't in whites i want dimebag to tank (attack last)").

Attack last stays one box; `attack_last_where` says where it counts: everywhere (as before), only in the areas listed
in `attack_last_areas`, or everywhere except them. An area matches a room when its words are in the room's name
("White Forest, Landing") or in the folder your paths / Rooms.md put that room in ("Cracked Plains")."""
from __future__ import annotations

import re

WHERE = ("everywhere", "only", "except")
WHERE_TEXT = {"everywhere": "everywhere", "only": "only in these areas", "except": "everywhere except these areas"}


def areas(text) -> list:
    return [a.strip().lower() for a in re.split(r"[;,\n]", text or "") if a.strip()]


def room_labels(session, key) -> list:
    """What a room is called, lowercase: its name, and its path / Rooms.md folder (cached per room)."""
    if not key:
        return []
    key = tuple(key)
    cache = session.__dict__.setdefault("_tank_area_cache", {})
    if key in cache:
        return cache[key]
    out = []
    try:
        r = session.world.room(key)
        if r and r.name:
            out.append(r.name.lower())
    except Exception:
        pass
    try:
        import time
        from . import areafolder
        ix = session.__dict__.get("_tank_area_index")
        if not ix or time.time() - ix[0] > 600:
            ix = session.__dict__["_tank_area_index"] = (time.time(), areafolder._index(session))
        c = ix[1].get(key)
        if c:
            out += [g.lower() for g, _n in c.most_common(3)]
    except Exception:
        pass
    if len(cache) > 3000:
        cache.clear()
    cache[key] = out
    return out


def in_areas(session, key, listed) -> bool:
    labels = room_labels(session, key)
    return any(a in lab for a in listed for lab in labels)


def attack_last_here(session, key=None) -> bool:
    """Is attack last on in this room (the current one when key is None)? Room not known → the last answer."""
    cfg = session.settings
    if not getattr(cfg, "attack_last", False):
        return False
    where = (getattr(cfg, "attack_last_where", "everywhere") or "everywhere").lower()
    listed = areas(getattr(cfg, "attack_last_areas", ""))
    if where not in ("only", "except") or not listed:
        return True if where != "only" or listed else False
    if key is None:
        key = getattr(session.state, "room", None)
    if not key:
        return bool(session.__dict__.get("_tank_here_last", where == "except"))
    inside = in_areas(session, key, listed)
    on = inside if where == "only" else not inside
    last = session.__dict__.get("_tank_here_last")
    session.__dict__["_tank_here_last"] = on
    if last is not None and last != on:
        try:
            r = session.world.room(tuple(key))
            nm = r.name if r else f"{key[0]}/{key[1]}"
            session.log(f"Attack last {'on' if on else 'off'} here ({nm}) — "
                        f"{'in' if inside else 'out of'} your tank areas")
        except Exception:
            pass
    return on
