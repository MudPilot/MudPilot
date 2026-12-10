"""BBS list shared by every MudPilot on this PC (Dan, 2026-12-10: "set up a BBS in the settings … a BBS list and
selecting omni and entering userid and password").

One file beside the data folders (bbs-list.json, like phone-pair.json), so a BBS set up once is there for every
character. An entry holds what the board itself needs — address, port, its login prompts, its menu answers and the
realm prompt. User-ID and password stay per character (the password in Credential Manager, as always).

The first time it's read, the list fills itself from the characters already on this PC (every data*\\profiles\\*.json
with a host), so nothing needs typing. Picking a BBS adds its menu answers to a character's logon steps without
removing that character's own (realm / character picks differ between characters).
"""
from __future__ import annotations

import glob
import json
import os
import re
from collections import Counter

from . import config

FIELDS = ("host", "port", "user_prompt", "pass_prompt", "enter_realm_prompt", "enter_realm_cmd", "answer_pagers")
_PER_CHAR = re.compile(r"realm|character|\bchar\b", re.I)    # (same as Session.LEARN_PER_CHAR)
KNOWN = {"paramud.mudinfo.net": "Paradigm", "omniversebbs.com": "Omniverse"}


def path() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(config.DATA_DIR)), "bbs-list.json")


def name_for_host(host: str) -> str:
    """A readable name for a host: one already in the list, a known board, or the host's main word."""
    h = (host or "").strip().lower()
    if not h:
        return ""
    for e in load():
        if (e.get("host") or "").strip().lower() == h:
            return e.get("name") or ""
    return _guess_name(h)


def _guess_name(h: str) -> str:
    if h in KNOWN:
        return KNOWN[h]
    if re.fullmatch(r"[\d.]+|[0-9a-f:]+", h):
        return h
    parts = [p for p in h.split(".") if p not in ("www", "bbs", "telnet", "mud", "com", "net", "org")]
    return (parts[0] if parts else h).capitalize()


def load() -> list:
    try:
        with open(path(), encoding="utf-8") as f:
            d = json.load(f)
        lst = d.get("bbs") if isinstance(d, dict) else None
        if isinstance(lst, list):
            return [e for e in lst if isinstance(e, dict) and e.get("name") and e.get("host")]
    except (OSError, ValueError):
        pass
    lst = seed()
    if lst:
        save(lst)
    return lst


def save(lst: list) -> bool:
    p = path()
    try:
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"bbs": lst}, f, indent=1)
        os.replace(p + ".tmp", p)
        return True
    except OSError:
        return False


def _profiles():
    root = os.path.dirname(os.path.abspath(config.DATA_DIR))
    out = []
    for f in glob.glob(os.path.join(root, "data*", "profiles", "*.json")):
        try:
            with open(f, encoding="utf-8") as fh:
                d = json.load(fh)
            if isinstance(d, dict) and (d.get("host") or "").strip():
                out.append((os.path.getmtime(f), d))
        except (OSError, ValueError):
            continue
    out.sort(key=lambda x: x[0], reverse=True)          # newest first
    return [d for _t, d in out]


def _steps_key(s):
    send = re.sub(r"(\^M)+$", "", (s.get("send") or "").strip()).lower()      # 'm^M' and 'm' are the same answer
    return ((s.get("match") or "").strip().lower(), send)


def seed() -> list:
    """One entry per host found in this PC's characters. Menu answers every character of that board shares; if they
    share none, the most recently saved character's."""
    by_host: dict = {}
    for d in _profiles():
        by_host.setdefault(d["host"].strip().lower(), []).append(d)
    out = []
    for h, profs in by_host.items():
        e = {"name": _guess_name(h)}
        for k in FIELDS:
            vals = [json.dumps(p.get(k)) for p in profs if p.get(k) not in (None, "")]
            if vals:
                v, n = Counter(vals).most_common(1)[0]
                if k in ("host", "port") or n * 2 > len(profs):     # a prompt only one character uses stays its own
                    e[k] = json.loads(v)
        e["host"] = profs[0]["host"].strip()
        with_steps = [p.get("logon_steps") or [] for p in profs if p.get("logon_steps")]
        if with_steps:
            # the menu answers most of this board's characters use (Omniverse here: two answer 'Please make your
            # selection:' with M, one a later menu line) — else the newest character's
            seen = Counter(k for s in with_steps for k in {_steps_key(x) for x in s})
            pick, done = [], set()
            for s in with_steps:
                for x in s:
                    k = _steps_key(x)
                    if k not in done and seen[k] * 2 > len(with_steps) and not _PER_CHAR.search(k[0]):
                        done.add(k)
                        pick.append({"match": x.get("match", "").strip(), "send": re.sub(r"(\^M)+$", "", x.get("send", "").strip()),
                                     "every": True})
            e["logon_steps"] = pick or [dict(x) for x in with_steps[0] if not _PER_CHAR.search(x.get("match") or "")]
        out.append(e)
    out.sort(key=lambda e: e["name"].lower())
    return out


def find(name: str):
    n = (name or "").strip().lower()
    return next((e for e in load() if e["name"].lower() == n), None)


def apply(cfg, e: dict) -> list:
    """Set this character up for BBS e: address, port, prompts, and its menu answers added to the character's own
    logon steps (a step already there for the same prompt is kept). Returns what changed, for the log."""
    changed = []
    for k in FIELDS:
        if k in e and getattr(cfg, k, None) != e[k]:
            setattr(cfg, k, int(e[k]) if k == "port" else e[k])
            changed.append(k)
    own = list(getattr(cfg, "logon_steps", None) or [])
    have = {(s.get("match") or "").strip().lower() for s in own}
    if (getattr(cfg, "host", "") or "").strip().lower() != (e.get("host") or "").strip().lower():
        have = set()
    added = [dict(s) for s in e.get("logon_steps") or [] if (s.get("match") or "").strip().lower() not in have]
    if added:
        cfg.logon_steps = own + added
        changed.append("logon_steps")
    return changed


def entry_from(cfg, name: str) -> dict:
    """A BBS entry from this character's own settings (Settings → BBS → Save to the BBS list)."""
    e = {"name": name.strip()}
    for k in FIELDS:
        v = getattr(cfg, k, None)
        if v not in (None, ""):
            e[k] = v
    e["logon_steps"] = [dict(s) for s in (getattr(cfg, "logon_steps", None) or [])]
    return e


def put(e: dict) -> bool:
    """Add or replace (same name) an entry."""
    lst = [x for x in load() if x["name"].lower() != e["name"].lower()]
    lst.append(e)
    lst.sort(key=lambda x: x["name"].lower())
    return save(lst)


def remove(name: str) -> bool:
    lst = [x for x in load() if x["name"].lower() != (name or "").strip().lower()]
    return save(lst)
