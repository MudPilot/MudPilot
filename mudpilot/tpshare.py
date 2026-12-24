"""Telepaths from your other characters on the same realm, in this character's convo box.

Dan, 12-24: "how about having everybody on the same realm's telepaths (personal, not @'s) show up in everybody's
convo box. I wouldn't mind on Miserable's box seeing something like tp to Dimebag from Basilio blah blah blah."

Every running MudPilot already writes its conversations to its own data*\\chat\\<day>.log and a status file
(data*\\control\\status.json, control.py) every 10 s. This reads, never writes, the sibling data folders of this
install: a character whose status is fresh and on the same realm (same server, same realm-menu answer — Paradigm's
PvP and PVE realms are one host) has its new personal telepaths copied in here as "tp-other" lines:
"Basilio → Dimebag" for one it got, "Dimebag → Basilio" for one it sent. Bot traffic (@… / {…}) never; nor a
telepath between two of your own characters (each of them shows it already); nor anything older than when we started
reading. The copies are written to this character's chat log as [tp-other], which no sibling reads back, so nothing
goes round in a loop. Settings → Talk → "Show my other characters' telepaths" turns it off.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import re
import time

from . import config

TICK = 3.0                 # read the siblings' chat logs this often
STALE = 90                 # a status older than this: that character isn't running
SCAN = 30                  # look for siblings this often
LINE_RE = re.compile(r"^(\d\d):(\d\d):(\d\d) \[([\w-]+)\] (.*?): (.*)$")


def realm_key(host, port, steps) -> str:
    """Which realm: the server plus the answer to a 'select a realm' menu, hashed (status.json is read by the All
    characters window too: no logon answers in plain text)."""
    pick = ""
    for s in steps or ():
        if isinstance(s, dict) and "realm" in (s.get("match") or "").lower():
            pick = re.sub(r"(\^M)+$", "", (s.get("send") or "").strip()).lower()
    raw = f"{(host or '').strip().lower()}:{int(port or 0)}:{pick}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def my_realm(cfg) -> str:
    return realm_key(getattr(cfg, "host", ""), getattr(cfg, "port", 0), getattr(cfg, "logon_steps", None))


def _bot_text(msg) -> bool:
    m = (msg or "").strip().strip('"').lstrip(".")
    return m.startswith(("@", "{")) or bool(re.match(r"^\(to you\)\s*[\"']?\{", m))


class TpShare:
    def __init__(self, session, root: str | None = None):
        self.s = session
        self.root = root or os.path.dirname(os.path.abspath(config.DATA_DIR))
        self.me_dir = os.path.normcase(os.path.abspath(config.DATA_DIR))
        self.sibs: dict = {}        # data folder → {"name", "path", "pos"}
        self._next = 0.0
        self._scan_at = 0.0

    # ------------------------------------------------------------ who
    def _scan(self, now):
        cfg = self.s.settings
        mine = my_realm(cfg)
        me = (cfg.my_name or "").strip().lower()
        seen = {}
        for st_f in glob.glob(os.path.join(self.root, "data*", "control", "status.json")):
            d = os.path.dirname(os.path.dirname(st_f))
            if os.path.normcase(os.path.abspath(d)) == self.me_dir:
                continue
            try:
                with open(st_f, encoding="utf-8") as f:
                    j = json.load(f)
            except (OSError, ValueError):
                continue
            name = (j.get("name") or "").strip()
            if (not name or name.lower() == me or now - float(j.get("t") or 0) > STALE or not j.get("in_game")
                    or j.get("realm") != mine):
                continue
            seen[d] = name
        for d in list(self.sibs):
            if d not in seen:
                del self.sibs[d]
        for d, name in seen.items():
            if d not in self.sibs:
                self.sibs[d] = {"name": name, "path": None, "pos": 0}
            self.sibs[d]["name"] = name

    def names(self) -> set:
        return {v["name"].lower() for v in self.sibs.values()}

    # ------------------------------------------------------------ read
    def tick(self, now=None) -> int:
        cfg = self.s.settings
        if not getattr(cfg, "share_telepaths", True):
            self.sibs.clear()
            return 0
        now = now or time.time()
        if now < self._next:
            return 0
        self._next = now + TICK
        if now >= self._scan_at:
            self._scan_at = now + SCAN
            try:
                self._scan(now)
            except Exception:
                pass
        n = 0
        mine = {(cfg.my_name or "").strip().lower()} | self.names()
        day = time.strftime("%Y-%m-%d", time.localtime(now))
        for d, sb in self.sibs.items():
            path = os.path.join(d, "chat", day + ".log")
            if sb["path"] != path:
                first = sb["path"] is None
                sb["path"] = path
                try:
                    sb["pos"] = os.path.getsize(path) if first else 0    # (new day: the new file from its start)
                except OSError:
                    sb["pos"] = 0
                continue
            try:
                size = os.path.getsize(path)
            except OSError:
                continue
            if size < sb["pos"]:
                sb["pos"] = 0
            if size == sb["pos"]:
                continue
            try:
                with open(path, "rb") as f:
                    f.seek(sb["pos"])
                    data = f.read(256 * 1024)
            except OSError:
                continue
            end = data.rfind(b"\n")
            if end < 0:
                continue                          # (half a line: the rest next time)
            sb["pos"] += end + 1
            for ln in data[:end].decode("utf-8", "replace").splitlines():
                n += self._line(sb["name"], ln.rstrip("\r"), mine)
        return n

    def _line(self, owner, ln, mine) -> int:
        m = LINE_RE.match(ln)
        if not m or m.group(4) != "telepath" or _bot_text(m.group(6)):
            return 0
        who, msg = m.group(5).strip(), m.group(6)
        if who.startswith("You → "):
            other = who[len("You → "):].strip()
            frm, to = owner, other
        else:
            other = who.split(" (")[0].strip()
            frm, to = other, owner
        if other.lower() in mine or any(other.lower().startswith(x) for x in mine if len(other) >= 3):
            return 0                              # (between two of your own characters: each shows it already)
        self.s.chat._add("tp-other", f"{frm} → {to}", msg)
        return 1
