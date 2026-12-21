"""BBS list shared by every MudPilot on this PC (Dan, 2026-12-10: "set up a BBS in the settings … a BBS list and
selecting omni and entering userid and password").

One file beside the data folders (bbs-list.json, like phone-pair.json), so a BBS set up once is there for every
character. An entry holds what the board itself needs — address, port, its login prompts, its menu answers and the
realm prompt. User-ID and password stay per character (the password in Credential Manager, as always).

The first time it's read, the list fills itself from the characters already on this PC (every data*\\profiles\\*.json
with a host), so nothing needs typing. Picking a BBS adds its menu answers to a character's logon steps without
removing that character's own (realm / character picks differ between characters).

(Dan, 12-20: "when i make a new character and select the bbs it should have the omniverse bbs login details … have 1
bbs saved for omniverse instead of 3 or 4, the game data/players should match up".) An entry also says which board
(MME data: Game Data rules, Players, paths) the BBS plays, so picking it points the character there too. A character
can follow a saved BBS (Settings.bbs_name): then its address, port, prompts and menu answers come from the list every
time it starts or connects — change the BBS once and every character on it follows. Only its own realm / character
picks stay in its settings. Characters made before this keep their own copy until you pick "Use the saved BBS".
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
    from . import jsonfile                 # (a damaged list: kept aside, last good copy — like every shared file)
    p = path()
    if os.path.exists(p):
        d = jsonfile.load(p)
        lst = d.get("bbs") if isinstance(d, dict) else None
        if isinstance(lst, list):
            return [e for e in lst if isinstance(e, dict) and e.get("name") and e.get("host")]
    lst = seed()
    if lst:
        save(lst)
    return lst


def save(lst: list) -> bool:
    """Atomic (several characters share this file; 12-20: a fixed '.tmp' name let two saves trip over each other)."""
    from . import jsonfile
    try:
        jsonfile.save(path(), {"bbs": lst}, backup=True, indent=1)
        return True
    except OSError:
        return False


def _locked():
    from .remoteperms import _Lock
    return _Lock(path())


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
        b = _common_board(profs)
        if b:
            e["board"] = b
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


def _common_board(profs) -> str:
    """The board most of these characters play (Omniverse here: three on Stock)."""
    boards = Counter((p.get("board") or "").strip() for p in profs if (p.get("board") or "").strip())
    return boards.most_common(1)[0][0] if boards else ""


def board_for(e: dict) -> str:
    """Which board (MME data, Game Data rules, Players) this BBS plays: the entry's own, else what this PC's
    characters on that address use."""
    if not e:
        return ""
    if (e.get("board") or "").strip():
        return e["board"].strip()
    h = (e.get("host") or "").strip().lower()
    return _common_board([p for p in _profiles() if (p.get("host") or "").strip().lower() == h]) if h else ""


def find(name: str):
    n = (name or "").strip().lower()
    return next((e for e in load() if e["name"].lower() == n), None)


def apply(cfg, e: dict, link: bool = False, board: bool = True) -> list:
    """Set this character up for BBS e: address, port, prompts, and its menu answers added to the character's own
    logon steps (a step already there for the same prompt is kept). Returns what changed, for the log.
    board: also point it at the BBS's board ("board" in the result: the caller loads that board's data).
    link: from now on follow this saved BBS (its menu answers replace the character's, bar realm/character picks)."""
    if link:
        return _link(cfg, e, board)
    changed = _board_to(cfg, e) if board else []
    old_host = (getattr(cfg, "host", "") or "").strip().lower()
    for k in FIELDS:
        if k in e and getattr(cfg, k, None) != e[k]:
            setattr(cfg, k, int(e[k]) if k == "port" else e[k])
            changed.append(k)
    own = list(getattr(cfg, "logon_steps", None) or [])
    wiped = False
    if own and old_host and old_host != (e.get("host") or "").strip().lower():
        # another BBS: the old one's menu answers mean nothing here (12-20: the host was compared after it had
        # already been set, so switching BBS kept every old step and added the new ones after them)
        own, wiped = [], True
    have = {(s.get("match") or "").strip().lower() for s in own}
    added = [dict(s) for s in e.get("logon_steps") or [] if (s.get("match") or "").strip().lower() not in have]
    if added or wiped:
        cfg.logon_steps = own + added
        changed.append("logon_steps")
    return changed


def _board_to(cfg, e) -> list:
    from . import config
    b = board_for(e)
    if b and b != getattr(cfg, "board", "") and os.path.exists(config.world_path(b)):
        cfg.board = b
        return ["board"]
    return []


def own_steps(cfg) -> list:
    """The logon steps that are this character's own: its realm / character picks."""
    return [dict(s) for s in (getattr(cfg, "logon_steps", None) or []) if _PER_CHAR.search(s.get("match") or "")]


def merged_steps(e: dict, cfg) -> list:
    """A following character's logon steps: the BBS's menu answers, then its own realm / character picks."""
    shared = [dict(s) for s in (e.get("logon_steps") or []) if not _PER_CHAR.search(s.get("match") or "")]
    have = {(s.get("match") or "").strip().lower() for s in shared}
    return shared + [s for s in own_steps(cfg) if (s.get("match") or "").strip().lower() not in have]


def _link(cfg, e, board=True) -> list:
    changed = _board_to(cfg, e) if board else []
    old_host = (getattr(cfg, "host", "") or "").strip().lower()
    if old_host and old_host != (e.get("host") or "").strip().lower():
        cfg.logon_steps = []                       # another BBS's realm / character picks don't belong here
    for k in FIELDS:
        if k in e and getattr(cfg, k, None) != e[k]:
            setattr(cfg, k, int(e[k]) if k == "port" else e[k])
            changed.append(k)
    steps = merged_steps(e, cfg)
    if steps != list(getattr(cfg, "logon_steps", None) or []):
        cfg.logon_steps = steps
        changed.append("logon_steps")
    if getattr(cfg, "bbs_name", "") != e["name"]:
        cfg.bbs_name = e["name"]
        changed.append("bbs_name")
    return changed


def linked(cfg):
    """The saved BBS this character follows, or None."""
    n = (getattr(cfg, "bbs_name", "") or "").strip()
    return find(n) if n else None


def sync(cfg, board: bool = False) -> list:
    """A following character picks up its saved BBS as it is now (start-up, switching character, connecting).
    Nothing for a character that keeps its own copy. Returns what changed."""
    try:
        e = linked(cfg)
    except Exception:
        return []
    return _link(cfg, e, board) if e else []


def unlink(cfg) -> None:
    """Keep this character's own copy from now on (what it has now stays)."""
    cfg.bbs_name = ""


def save_from(cfg, name: str) -> dict | None:
    """Settings → BBS edits on a following character: the BBS entry (for every character on it) takes this
    character's address, port, prompts and menu answers (not its realm / character picks)."""
    if not (getattr(cfg, "host", "") or "").strip() or not (name or "").strip():
        return None
    e = entry_from(cfg, name)
    e["logon_steps"] = [s for s in e["logon_steps"] if not _PER_CHAR.search(s.get("match") or "")]
    old = find(name)
    b = (old or {}).get("board", "") or (getattr(cfg, "board", "") or "").strip()     # (the BBS's board stays put)
    if b:
        e["board"] = b
    return e if put(e) else None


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
    """Add or replace (same name) an entry. Its board is kept when the new one doesn't say."""
    with _locked():
        cur = load()
        old = next((x for x in cur if x["name"].lower() == e["name"].lower()), None)
        if old and old.get("board") and not e.get("board"):
            e = dict(e, board=old["board"])
        lst = [x for x in cur if x["name"].lower() != e["name"].lower()]
        lst.append(e)
        lst.sort(key=lambda x: x["name"].lower())
        return save(lst)


def remove(name: str) -> bool:
    with _locked():
        lst = [x for x in load() if x["name"].lower() != (name or "").strip().lower()]
        return save(lst)
