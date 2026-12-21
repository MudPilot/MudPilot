"""@ command permissions shared by all your characters (Dan, 12-20: "if i give someone @'s i'd like it to be for all
my characters across the board with the option to select just this character also").

Two levels, like the Game Data rules (gamerules.py):
  mine — every character of yours on this BBS: <data root>\\shared\\boards\\<board>\\remote_players.json, kept per
         BBS address inside it (a name on one BBS is someone else on another one)
  char — this character only: its settings' remote_players, as before

This character's own entry wins, even an empty one (= "no @ commands here", taking away a shared grant for just this
character). Nobody listed at either level gets nothing: remote control stays default-deny.

Several characters run from one install, so the shared file is only ever written under a lock file, read fresh,
changed, and swapped in atomically (jsonfile.save)."""
from __future__ import annotations

import os
import time

from . import config, jsonfile

FILE = "remote_players.json"
RECHECK = 2.0
_cache: dict = {}            # path -> [checked_at, mtime, data]


def _board(cfg) -> str:
    return getattr(cfg, "board", "") or config.DEFAULT_BOARD


def _host(cfg) -> str:
    return (getattr(cfg, "host", "") or "").strip().lower()


def path(cfg) -> str:
    return os.path.join(config.shared_board_dir(_board(cfg)), FILE)


def _read(p: str) -> dict:
    now = time.time()
    c = _cache.get(p)
    if c and now - c[0] < RECHECK:
        return c[2]
    try:
        mt = os.path.getmtime(p)
    except OSError:
        _cache[p] = [now, None, {}]
        return {}
    if c and c[1] == mt:
        c[0] = now
        return c[2]
    d = jsonfile.load(p)
    _cache[p] = [now, mt, d]
    return d


def _clean(perms) -> list:
    return [str(x) for x in (perms or []) if isinstance(x, str)]


def shared(cfg) -> dict:
    """Everyone's @ commands for all my characters on this character's BBS: {name: [categories]} (a copy)."""
    h = _host(cfg)
    if not h:
        return {}
    hosts = _read(path(cfg)).get("hosts")
    got = hosts.get(h) if isinstance(hosts, dict) else None
    if not isinstance(got, dict):
        return {}
    return {str(k): _clean(v) for k, v in got.items() if isinstance(v, list)}


def own(cfg) -> dict:
    return {str(k): list(v or []) for k, v in (getattr(cfg, "remote_players", None) or {}).items()}


def _find(d: dict, name: str):
    low = (name or "").strip().lower()
    return next((k for k in d if k.lower() == low), None)


def eff(cfg) -> dict:
    """What this character goes by: the shared list, then this character's own entries on top (own wins, even [])."""
    out = shared(cfg)
    for k, v in own(cfg).items():
        old = _find(out, k)
        if old is not None:
            out.pop(old)
        out[k] = list(v)
    return out


def perms(cfg, name: str) -> list:
    d = eff(cfg)
    k = _find(d, name)
    return list(d.get(k) or []) if k is not None else []


def source(cfg, name: str) -> str:
    """'char' (this character's own entry), 'mine' (all my characters) or ''."""
    if _find(own(cfg), name) is not None:
        return "char"
    return "mine" if _find(shared(cfg), name) is not None else ""


class _Lock:
    def __init__(self, p):
        self.p = p + ".lock"
        self.got = False

    def __enter__(self):
        t_end = time.time() + 5
        while time.time() < t_end:
            try:
                os.close(os.open(self.p, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                self.got = True
                return self
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(self.p) > 15:      # left behind by a crash
                        os.remove(self.p)
                        continue
                except OSError:
                    pass
                time.sleep(0.05)
            except OSError:
                break
        return self                       # couldn't lock: still write (atomic swap; worst case one edit is lost)

    def __exit__(self, *a):
        if self.got:
            try:
                os.remove(self.p)
            except OSError:
                pass


def set_shared(cfg, name: str, value) -> bool:
    """Give `name` these @ categories for all my characters on this BBS (value falsy = take them away there)."""
    h = _host(cfg)
    name = (name or "").strip()
    if not h or not name:
        return False
    p = path(cfg)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with _Lock(p):
        d = jsonfile.load(p)                                 # fresh: another character may have just changed it
        hosts = d.get("hosts") if isinstance(d.get("hosts"), dict) else {}
        cur = dict(hosts.get(h) or {})
        old = _find(cur, name)
        if old is not None:
            cur.pop(old)
        if value:
            cur[name] = _clean(value)
        hosts[h] = cur
        d["hosts"] = hosts
        try:
            jsonfile.save(p, d, backup=True, indent=1)
        except OSError:
            return False
    _cache.pop(p, None)
    return True


def set_own(cfg, name: str, value) -> None:
    """This character only: value = a list (even [] = none here), None = drop this character's own entry."""
    rp = dict(getattr(cfg, "remote_players", None) or {})
    old = _find(rp, name)
    if old is not None:
        rp.pop(old)
    if value is not None:
        rp[(name or "").strip()] = _clean(value)
    cfg.remote_players = rp


def grant(cfg, name: str, value, this_only: bool) -> None:
    """The Players / Talk tab: give (or, value empty, take away) @ commands.
    this_only=False → for all my characters on this BBS; this character's own entry for the name is dropped so the
    shared one counts here too. this_only=True → only here (an empty list here still blocks a shared grant)."""
    value = _clean(value)
    if this_only:
        if not value and _find(shared(cfg), name) is None:
            set_own(cfg, name, None)
        else:
            set_own(cfg, name, value)
    elif set_shared(cfg, name, value):
        set_own(cfg, name, None)
    else:
        # (ui2 hunt 12-20) no BBS address yet (a new character), or the shared file couldn't be written: keep it for
        # this character — it used to save nothing and drop this character's own entry too
        set_own(cfg, name, value if (value or _find(shared(cfg), name) is not None) else None)
    try:
        cfg.save()
    except Exception:
        pass


def share_own(cfg) -> list:
    """Move this character's own grants to all my characters (Talk tab button). Empty 'blocked here' entries stay
    this character's. Returns the names moved."""
    moved = []
    for k, v in own(cfg).items():
        if v and set_shared(cfg, k, v):
            set_own(cfg, k, None)
            moved.append(k)
    if moved:
        try:
            cfg.save()
        except Exception:
            pass
    return moved
