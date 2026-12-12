"""Bring a party member back in by BBS page (Dan, 2026-12-07): "if a party goes to kill something with an afk friend
and their character hangs up low HP... now the monster is dead and it's safe to enter... people with @'s should be
able to remotely have them relog and enter again". Before, that was a Discord message someone might see at lunch.

The hung-up character can't hear telepaths: it isn't in the realm. But a BBS page reaches anyone connected to the
board, menus included ("revolution5219 is paging you from Paradigm: …"). So:
  - after a low-HP hang-up in a party, a MudPilot that lets someone @relog it (Remote tab: 'hangup') doesn't drop off
    for good — it reconnects and waits at the MajorMUD menu, up to page_wait_mins;
  - party sync shares each MudPilot's BBS user ID and realm (only one that lets someone @relog it shares them);
  - a party member types '@bringback Buddy' (or right-clicks Buddy in Party): their MudPilot pages Buddy's user ID
    with '@mpsync enter Buddy <realm> <sender> <code>';
  - Buddy's MudPilot goes in only if: it's that character, in that realm (one BBS account may have the same name in
    the PVE and the PVP realm), it's waiting after a low-HP hang-up, the page came from the user ID that sender's
    MudPilot shared, that sender may @relog it, and the code is new. Then the usual check: monsters still in the room
    = straight back out.
Both the page command and the page line are settings (Settings → Remote), for boards that word them differently."""
from __future__ import annotations

import re
import secrets
import time

DEFAULT_CMD = "/p {userid} {message}"
DEFAULT_RECV = "{userid} is paging you from {where}: {message}"


def realm_key(settings) -> str:
    """Which realm this character plays: the answer to the BBS's 'select a realm' logon step ('2'), else ''."""
    for r in getattr(settings, "logon_steps", None) or []:
        if "realm" in (r.get("match") or "").lower() and (r.get("send") or "").strip():
            return re.sub(r"\W", "", r["send"].strip())[:8].lower()
    return ""


def recv_regex(template: str):
    """'{userid} is paging you from {where}: {message}' → a regex with named groups."""
    t = (template or DEFAULT_RECV).strip()
    parts = re.split(r"(\{userid\}|\{where\}|\{message\})", t)
    rx = ""
    for p in parts:
        if p == "{userid}":
            rx += r"(?P<userid>\S+)"
        elif p == "{where}":
            rx += r"(?P<where>.+?)"
        elif p == "{message}":
            rx += r"(?P<message>.*)"
        else:
            rx += re.escape(p)
    try:
        return re.compile(r"^\s*" + rx + r"\s*$", re.I)
    except re.error:
        return None


class PageBack:
    def __init__(self, session):
        self.s = session
        self.waiting = None          # {"t", "until", "why"} — at the menu after a low-HP hang-up, waiting for a page
        self._codes = set()
        self._rx = (None, None)

    # ------------------------------------------------------------ who may
    def allowed_any(self) -> bool:
        """Someone may @relog this character (Remote tab 'hangup' tick) and it's switched on."""
        cfg = self.s.settings
        if not getattr(cfg, "page_back", True):
            return False
        return any("hangup" in [str(x).lower() for x in (v or [])] for v in (cfg.remote_players or {}).values())

    def my_bits(self) -> list:
        """For party sync's 'me' line: uid=<BBS user ID> rk=<realm> — only when someone may bring us back."""
        cfg = self.s.settings
        if not self.allowed_any() or not (cfg.username or "").strip():
            return []
        out = [f"uid={cfg.username.strip()}"]
        rk = realm_key(cfg)
        if rk:
            out.append(f"rk={rk}")
        return out

    # ------------------------------------------------------------ receiver
    def wait(self, why: str) -> bool:
        """Low-HP hang-up in a party: reconnect and wait at the menu for a page, instead of staying offline. False =
        not set up for it (nobody may @relog us)."""
        if not self.allowed_any():
            return False
        s, cfg = self.s, self.s.settings
        mins = max(5, int(getattr(cfg, "page_wait_mins", 60) or 60))
        now = time.time()
        self.waiting = {"t": now, "until": now + mins * 60, "why": why}
        s.hold_realm = True
        s._want_connected = True
        s.safety.hung_up_until = now
        s._closed_at = now
        s._closed_at_kept_until = now + 10
        s.log(f"Low-HP hang-up — waiting at the BBS menu for up to {mins} min: a party member you allow to @relog you "
              "can bring you back in with '@bringback' once the room's safe")
        return True

    def tick(self):
        w = self.waiting
        if not w:
            return
        s = self.s
        if getattr(s, "_entered", False):
            self.waiting = None                 # you (or a page) went in
            return
        if time.time() > w["until"]:
            self.waiting = None
            s._want_connected = False
            s.hold_realm = True
            try:
                s.telnet.close()
            except Exception:
                pass
            s.log("Nobody paged me back in — logging off until you come back yourself")

    def on_line(self, text: str) -> bool:
        cfg = self.s.settings
        tmpl = getattr(cfg, "page_recv", "") or DEFAULT_RECV
        if self._rx[0] != tmpl:
            self._rx = (tmpl, recv_regex(tmpl))
        rx = self._rx[1]
        m = rx.match(text or "") if rx else None
        if not m:
            return False
        msg = (m.group("message") or "").strip()
        mm = re.match(r"^@mpsync\s+enter\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)", msg, re.I)
        if not mm:
            return False
        self._enter(m.group("userid"), *mm.groups())
        return True

    def _enter(self, uid, target, rk, sender, code):
        s, cfg = self.s, self.s.settings
        me = (cfg.my_name or "").lower()
        mine = realm_key(cfg) or "-"
        if target.lower() != me:
            s.log(f"Page to bring back {target} — I'm {cfg.my_name}, ignoring")
            return
        if rk.lower() != mine:
            s.log(f"Page to bring back {target} (realm {rk}) — I'm in realm {mine}, ignoring")
            return
        # 12-12 (Dan, Omni: hung up by hand with Alt+H, connected again and sat at the MajorMUD menu — Dimebag's
        # '@bringback' was ignored, "not waiting after a hang-up"). Sitting at the menu after any hang-up counts: the
        # page still has to come from someone you let @relog you, from their user ID, with a new code
        at_menu = bool(getattr(s, "hold_realm", False) and s.telnet.connected and getattr(s, "_menu_seen", False))
        if not (self.waiting or at_menu) or getattr(s, "_entered", False):
            s.log(f"{sender} paged me back in — but I'm not waiting after a hang-up, ignoring")
            return
        if code in self._codes:
            return
        peer = next((v for k, v in (s.partysync.peers or {}).items() if k.lower() == sender.lower()), None)
        known = ((peer or {}).get("me") or {}).get("uid") or (peer or {}).get("uid")
        if not known or str(known).lower() != uid.lower():
            s.log(f"Page to come back in 'from {sender}' came from BBS user {uid}, not {sender}'s — ignoring")
            return
        if not s.remote.allowed(sender, "hangup"):
            s.log(f"{sender} paged me back in — they're not allowed to @relog me (Remote tab), ignoring")
            return
        self._codes.add(code)
        self.waiting = None
        s.hold_realm = False
        s.log(f"{sender} paged me back in — entering the realm (monsters still in the room = straight back out)")
        try:
            s.safety._party_relog = {"n": s.safety.PARTY_RELOG_TRIES, "t": time.time(), "looked": False}
        except Exception:
            pass
        cmd = (cfg.enter_realm_cmd or "").strip()
        if cmd and s.telnet.connected:
            s.telnet.send_line(cmd)
            s.recorder.tx(cmd, True)
            s._enter_sent_at = time.time()

    # ------------------------------------------------------------ sender
    def bring_back(self, name: str) -> str:
        """'@bringback Buddy': page Buddy's BBS user ID to come back in. Returns what happened, for the log."""
        s, cfg = self.s, self.s.settings
        peer_k = next((k for k in (s.partysync.peers or {}) if k.lower() == (name or "").lower()), None)
        p = (s.partysync.peers or {}).get(peer_k) or {}
        me_ = p.get("me") or {}
        uid, rk = me_.get("uid") or p.get("uid"), me_.get("rk") or p.get("rk") or realm_key(cfg) or "-"
        if not uid:
            return (f"Can't bring {name} back by page: their MudPilot hasn't shared a BBS user ID (it only does when "
                    "it lets someone @relog it, and it was in your party with MudPilot 0.8.227.45+)")
        code = secrets.token_hex(3)
        tmpl = getattr(cfg, "page_cmd", "") or DEFAULT_CMD
        msg = f"@mpsync enter {peer_k or name} {rk} {cfg.my_name} {code}"
        line = tmpl.replace("{userid}", str(uid)).replace("{message}", msg)
        s.send(line)                       # (yours: typed, so Hands off doesn't hold it)
        return f"Paged {peer_k or name} ({uid}) to come back in"
