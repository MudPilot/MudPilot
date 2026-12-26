"""Phone page: watch MudPilot from your phone's browser over Headscale / Tailscale.

MudPilot keeps running on this PC; the phone only looks. Settings → Phone alerts → "Phone page".

Security (default deny, like the Remote tab):
  * off unless you tick it;
  * it only listens on this PC's Headscale/Tailscale address (100.64.0.0/10), never on every address —
    so only devices on your own tailnet can even reach it (an address typed in Settings may be loopback or a
    private LAN address, never 0.0.0.0);
  * every data request needs the phone key. A phone gets it once by typing a 6-digit pairing code that
    MudPilot shows for 5 minutes; wrong codes burn the code after 5 tries, and an address that keeps
    failing is shut out for 10 minutes;
  * the key lives in Windows Credential Manager (shared by every MudPilot on this PC, so one pairing covers
    all of them), never in a file; "Forget all phones" makes a new one;
  * watch-only unless you also tick "Let paired phones control this MudPilot" (web_control, off by default, per
    character). Then the page's buttons do what the window's do — Stop / Rego, Go to / Run / Sneak to a room, start
    a loop, Combat mode and a few toolbar toggles, Connect / Hang up, and type a command — and nothing else: no
    settings, no passwords, no files. Control only works when the page is on the tailnet address or this PC's
    own loopback (never a plain LAN address, where the key would cross the network unencrypted). Every action
    is logged ("Phone: …"), at most a few a second;
  * the screen it shows is the same masked text as the window (the recover password stays hidden).
"""
from __future__ import annotations

import glob
import hashlib
import hmac
import ipaddress
import json
import os
import secrets
import socket
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import __version__, config

SECRET_USER = "web-remote-key"
PORT_BASE = 8770
PORT_SPAN = 20
HUB_PORT = 80                            # plain http://<name>/: one MudPilot on the PC also answers here
HUB_RETRY = 30
HUB_LOOPBACK = False
TAILNET = ipaddress.ip_network("100.64.0.0/10")
SCREEN_LINES = 400
CODE_SECS = 300
CODE_TRIES = 5
FAIL_MAX, FAIL_WINDOW, BLOCK_SECS = 20, 600, 600
FRESH_SECS = 90
VER_EVERY = 3600                         # s: how often the page's "update available" badge asks GitHub
ACT_GAP = 0.3                            # at most ~3 phone actions a second
MAIN_WAIT = 8.0                          # how long the page waits for the window to carry an action out
TYPE_MAX = 200
# toolbar toggles the phone may flip (Combat has its own three-way control)
PHONE_TOGGLES = ("no_wait", "hands_off", "no_hang", "auto_rest", "auto_nuke", "auto_loot", "loot_cash",
                 "eco_travel", "auto_sneak", "auto_bless", "auto_heal")


# ---------------------------------------------------------------- key / addresses
def get_key(create=False) -> str:
    k = config.get_password(SECRET_USER) or ""
    if not k and create:
        k = secrets.token_urlsafe(24)
        if not config.set_password(SECRET_USER, k):
            return ""
    return k


def new_key() -> str:
    k = secrets.token_urlsafe(24)
    return k if config.set_password(SECRET_USER, k) else ""


def tailnet_ips() -> list[str]:
    """This PC's Headscale/Tailscale IPv4 address(es)."""
    ips = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    try:                                 # the tailnet's own DNS address: the route to it says which address is ours
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
            u.connect(("100.100.100.100", 53))
            ips.add(u.getsockname()[0])
    except OSError:
        pass
    out = []
    for ip in ips:
        try:
            if ipaddress.ip_address(ip) in TAILNET:
                out.append(ip)
        except ValueError:
            pass
    return sorted(out)


def bind_ok(addr: str) -> bool:
    """An address typed in Settings: loopback, tailnet or a private LAN address — never 'every address'."""
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return False
    return not ip.is_unspecified and (ip.is_loopback or ip in TAILNET or ip.is_private)


def _segs(segs) -> list:
    out = []
    for seg in segs or []:
        try:
            text, st = seg[0], seg[1]
            fg = st[0] if st else None
            bold = bool(st[1]) if st else False
        except (TypeError, IndexError):
            text, fg, bold = str(seg), None, False
        if text:
            out.append([text, fg, bold])
    return out


class _Server(ThreadingHTTPServer):
    """(Dan, 2026-12-07: "Pair a phone isn't working") Windows let two MudPilots both listen on 8770 — Python's
    servers ask for SO_REUSEADDR, which on Windows means 'share the port' — so the phone reached Buddy's page with
    the code Miserable showed. One port per MudPilot: exclusive on Windows, plain bind elsewhere."""
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def _pair_file() -> str:
    """The pairing code waiting to be typed, shared by every MudPilot on this PC (sibling data folders), so a code
    shown in one works on any of their pages. Only a salted hash is kept, for 5 minutes."""
    return os.path.join(os.path.dirname(os.path.abspath(config.DATA_DIR)), "phone-pair.json")


def _code_hash(code: str, salt: str) -> str:
    return hashlib.sha256((salt + ":" + (code or "").strip()).encode()).hexdigest()


# ---------------------------------------------------------------- the part the main thread owns
class WebRemote:
    def __init__(self, session):
        self.s = session
        self.lock = threading.Lock()
        self.lines: deque = deque(maxlen=SCREEN_LINES)
        self.seq = 0
        self.snap: dict = {}
        self.partial = ""
        self.server = None
        self.thread = None
        self.hub = None                  # the same page on port 80, if this MudPilot got it first
        self._hub_next = 0.0
        self._hub_said = False
        self.addr = ""
        self.port = 0
        self.state = "off"
        self._next_try = 0.0
        self._snap_at = 0.0
        self.code = None                 # {"code", "until", "tries"}
        self.fails: dict = {}            # ip -> [times]
        self.blocked: dict = {}          # ip -> until
        self._last_act = 0.0

    # -- called by the session
    def add_line(self, segs):
        if not self.server:
            return
        with self.lock:
            self.seq += 1
            self.lines.append((self.seq, _segs(segs)))

    def clear(self):
        with self.lock:
            self.seq += 1
            self.lines.clear()

    def tick(self):
        cfg = self.s.settings
        now = time.time()
        want = bool(getattr(cfg, "web_on", False))
        b0 = (getattr(cfg, "web_bind", "") or "").strip()
        if want and not self.server and b0 != getattr(self, "_tried_bind", b0):
            self._next_try = 0                        # (a report, 12-09: an address typed after a failed start sat on
            #  "no Headscale/Tailscale address" for up to 30 s - till Settings was closed and opened again)
        if want and not self.server and now >= self._next_try:
            self._tried_bind = b0
            self._start()
        elif not want and self.server:
            self._stop("off")
        elif want and self.server:
            b = (getattr(cfg, "web_bind", "") or "").strip()
            if b and b != self.addr:                  # address changed in Settings: listen there instead
                self._stop("moving to " + b)
                self._next_try = 0
        if self.server and not self.hub and now >= self._hub_next:
            self._start_hub(now)
        if self.server and now >= getattr(self, "_ver_at", 0):
            self._ver_at = now + VER_EVERY
            self._check_version()
        if self.server and now - self._snap_at >= 1.0:
            self._snap_at = now
            try:
                snap = self.snapshot()
            except Exception as ex:            # never let the phone page bother the game
                snap = {"error": str(ex)[:120], "t": now}
            with self.lock:
                self.snap = snap
                try:
                    self.partial = self.s.ansi.partial_text()[-200:]
                except Exception:
                    self.partial = ""

    def _check_version(self):
        """Ask GitHub (on a thread) what the newest MudPilot is, for the page's 'update available' badge — only when
        'Check for a new MudPilot' is ticked, and not if anything here asked in the last hour."""
        from . import updater
        if not getattr(self.s.settings, "update_check", True) or time.time() - updater.LATEST.get("t", 0) < VER_EVERY:
            return

        def work():
            try:
                updater.check()
            except Exception:
                pass
        threading.Thread(target=work, daemon=True, name="web-version").start()

    @property
    def url(self) -> str:
        return f"http://{self.addr}:{self.port}/" if self.server else ""

    # -- pairing (main thread: Settings buttons)
    def pair_code(self) -> str:
        c = f"{secrets.randbelow(1000000):06d}"
        self.code = {"code": c, "until": time.time() + CODE_SECS, "tries": 0}
        get_key(create=True)
        salt = secrets.token_hex(8)
        self.code["shared"] = self._write_pair({"h": _code_hash(c, salt), "salt": salt, "until": self.code["until"],
                                                "tries": 0})
        self.s.log("Phone page: pairing code shown (good for 5 minutes)")
        return c

    def code_live(self, c: str) -> bool:
        """The code shown in Settings is still waiting (not used, burnt or expired — here or on another MudPilot)."""
        d = self._read_pair()
        if d and time.time() < float(d.get("until") or 0) and d.get("h") == _code_hash(c, d.get("salt", "")):
            return True
        own = self.code                       # (the shared file couldn't be written: this MudPilot still knows it)
        return bool(own) and not own.get("shared") and own.get("code") == c and time.time() < own["until"]

    def _read_pair(self):
        return _read_json(_pair_file())

    def _write_pair(self, d) -> bool:
        p = _pair_file()
        try:
            if d is None:
                if os.path.exists(p):
                    os.remove(p)
                return True
            with open(p + ".tmp", "w", encoding="utf-8") as f:
                json.dump(d, f)
            os.replace(p + ".tmp", p)
            return True
        except OSError as e:
            if d is not None:
                self.s.log(f"Phone page: couldn't share the pairing code with the other MudPilots here ({e}) — type "
                           "it on this MudPilot's own page")
            return False

    def forget_phones(self) -> bool:
        ok = bool(new_key())
        self.code = None
        self._write_pair(None)
        self.s.log("Phone page: every paired phone forgotten — pair again to watch" if ok
                   else "Phone page: couldn't make a new key (Credential Manager)")
        return ok

    # -- server start / stop
    def _start(self):
        cfg = self.s.settings
        want = (getattr(cfg, "web_bind", "") or "").strip()
        if want:
            if not bind_ok(want):
                self.state = f"won't listen on {want} (use your Headscale/Tailscale address, or leave it blank)"
                self._next_try = time.time() + 30
                return
            addr = want
        else:
            ips = tailnet_ips()
            if not ips:
                self.state = "waiting — no Headscale/Tailscale address on this PC yet"
                self._next_try = time.time() + 30
                return
            addr = ips[0]
        if not get_key(create=True):
            self.state = "can't keep the phone key in Credential Manager"
            self._next_try = time.time() + 60
            return
        ports = []
        fixed = int(getattr(cfg, "web_port", 0) or 0)
        if fixed:
            ports = [fixed]
        else:
            last = self._last_port()
            ports = ([last] if last else []) + [p for p in range(PORT_BASE, PORT_BASE + PORT_SPAN) if p != last]
        for p in ports:
            try:
                srv = _Server((addr, p), _Handler)
            except OSError:
                continue
            srv.daemon_threads = True
            srv.remote = self
            self.server, self.addr, self.port = srv, addr, p
            self.thread = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.5}, daemon=True)
            self.thread.start()
            self.state = f"on — {self.url}"
            self._write_web({"port": p, "addr": addr, "t": time.time()})
            self.s.log(f"Phone page: on at {self.url} (pair your phone from Settings → Phone alerts)")
            return
        self.state = "no free port" + (f" ({fixed})" if fixed else f" ({PORT_BASE}-{PORT_BASE + PORT_SPAN - 1})")
        self._next_try = time.time() + 30

    def _start_hub(self, now):
        """(Dan, 2026-12-10: "make http://mudpilot take me to the browser controls") The page on port 80 as well, so a
        bare name works — a Headscale DNS record for the PC (mudpilot.<suffix>) and http://mudpilot/ opens it. Only one
        MudPilot on the PC can hold port 80 (exclusive bind); the others try again every 30 s and take over when it
        closes. The page there switches between every character on the PC like the numbered one does. Quiet if the
        port is taken (another MudPilot, or another program)."""
        if HUB_PORT == self.port or (not HUB_LOOPBACK and _loopback(self.addr)):
            return                        # (tests and loopback-only setups leave port 80 alone)
        self._hub_next = now + HUB_RETRY
        try:
            srv = _Server((self.addr, HUB_PORT), _Handler)
        except OSError:
            return
        srv.daemon_threads = True
        srv.remote = self
        self.hub = srv
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.5}, daemon=True,
                         name="web-hub").start()
        if not self._hub_said:
            self._hub_said = True
            self.s.log(f"Phone page: also at http://{self.addr}/ (port 80 — every MudPilot on this PC from one address)")

    def _stop(self, state="off"):
        hub, self.hub = self.hub, None
        if hub:
            threading.Thread(target=lambda: (hub.shutdown(), hub.server_close()), daemon=True).start()
        self._hub_next = 0.0
        srv, self.server = self.server, None
        self.state = state
        self._write_web(None)
        if srv:
            threading.Thread(target=lambda: (srv.shutdown(), srv.server_close()), daemon=True).start()
            self.s.log("Phone page: off")

    def close(self):
        if self.server:
            self._stop("off")

    def _ctl(self) -> str:
        return os.path.join(config.DATA_DIR, "control")

    def _last_port(self) -> int:
        try:
            with open(os.path.join(self._ctl(), "web.json"), encoding="utf-8") as f:
                return int(json.load(f).get("port") or 0)
        except (OSError, ValueError, TypeError, AttributeError):
            return 0

    def _write_web(self, d):
        p = os.path.join(self._ctl(), "web.json")
        try:
            os.makedirs(self._ctl(), exist_ok=True)
            if d is None:
                d = {"port": self.port or self._last_port(), "off": True, "t": time.time()}
            with open(p + ".tmp", "w", encoding="utf-8") as f:
                json.dump(d, f)
            os.replace(p + ".tmp", p)
        except OSError:
            pass

    # -- what the page shows (built on the main thread, read by the server thread)
    def snapshot(self) -> dict:
        s = self.s
        st, b = s.state, s.bot
        r = s.world.room(st.room) if st.room else None
        try:
            rate, rate30 = s.stats.exp_rate(), s.stats.exp_rate(1800)
            secs = s.stats.elapsed()
        except Exception:
            rate = rate30 = secs = 0
        try:
            leader = s.control._leader()
        except Exception:
            leader = None
        party = []
        for n, p in list((st.party or {}).items()):
            party.append({"name": n.split()[0] if n else n, "class": p.get("class", ""),
                          "hp": p.get("hp"), "ma": p.get("ma"), "rank": p.get("rank", "")})
        return {
            "t": time.time(), "version": __version__, "name": s.settings.my_name or "",
            "connected": bool(s.telnet.connected), "in_game": bool(getattr(s, "_entered", False)),
            "status": str(getattr(b, "status", ""))[:200], "walking": bool(b.walking),
            "path": b.path.title if b.path else None, "loop": bool(getattr(b, "loop", False)),
            "laps": int(getattr(b, "laps", 0) or 0),
            "room": list(st.room) if st.room else None, "room_name": r.name if r else "",
            "hp": st.hp, "max_hp": st.max_hp, "ma": st.ma, "max_ma": st.max_ma,
            "in_combat": bool(st.in_combat), "level": st.level,
            "exp_hr": round(rate), "exp_hr_30": round(rate30), "exp_session": int(st.exp_gained or 0),
            "session_secs": round(secs), "exp_needed": int(getattr(st, "exp_needed", 0) or 0),
            "party": party, "leader": leader,
            "hands_off": bool(getattr(s.settings, "hands_off", False)),
            "control": self.control_on(), "control_why": self.control_why(),
            "combat": _combat_mode(s.settings), "resume": bool(getattr(b, "resume", None)) and not b.walking,
            "planning": bool(getattr(b, "_planning", False)),
            "toggles": {k: bool(getattr(s.settings, k, False)) for k in PHONE_TOGGLES if hasattr(s.settings, k)},
            "can_update": _can_update(), "update": _upd_text(s), "newer": _newer(),
            "lap_stop": bool(getattr(b, "stop_after_lap", "")),
            "acct": _acct(b), "alerts": _alerts(s),
            "auto_reconnect": bool(getattr(s.settings, "auto_reconnect", False)),
        }

    # -- server-thread helpers
    def screen(self, since: int) -> dict:
        with self.lock:
            lines = list(self.lines)
            seq, partial = self.seq, self.partial
        first = lines[0][0] if lines else seq + 1
        reset = since <= 0 or since < first - 1 or since > seq
        out = lines if reset else [ln for ln in lines if ln[0] > since]
        return {"seq": seq, "reset": reset, "lines": [ln[1] for ln in out], "partial": partial}

    CHAT_MAX = 200
    CHAT_HIDE = ("location",)

    def chat(self, since: float = 0) -> dict:
        """The Chat tab's lines for the phone's chat box (newer than `since`; the party's @/{ bot chatter
        left out unless you asked for it, like the Chat tab does)."""
        log = getattr(self.s, "chat", None)
        rows = list(getattr(log, "entries", []) or [])[-1000:]
        out = []
        for e in rows:
            try:
                t, ch, who, msg = e
            except (TypeError, ValueError):
                continue
            if t <= since or ch in self.CHAT_HIDE:
                continue
            if log._bot_text(msg) and not log.you_asked(e):
                continue
            out.append([float(t), str(ch), str(who or ""), str(msg or "")[:500]])
        return {"t": round(time.time(), 3), "lines": out[-self.CHAT_MAX:], "reset": since <= 0}

    MAP_RADIUS = 9

    def map_data(self) -> dict:
        """The rooms around you for the wide page's map (main thread): the same grid the PC's map draws."""
        from types import SimpleNamespace
        from .mapview import MapView, VEC
        s = self.s
        w, st = s.world, s.state
        if not getattr(w, "loaded", False):
            return {"error": "no map data"}
        me = st.room or (st.candidates[0] if st.candidates else None)
        if not me or not w.room(me):
            return {"error": "location unknown"}
        fake = SimpleNamespace(s=s, radius=self.MAP_RADIUS, VERT=MapView.VERT)
        pos = MapView.layout(fake, me)
        path = set()
        try:
            if s.bot.walking and s.bot.path:
                path = {x.room for x in s.bot.path.steps if x.room}
        except Exception:
            pass
        keys = list(pos)
        idx = {k: i for i, k in enumerate(keys)}
        cands = set(st.candidates or [])
        rooms, edges, seen = [], [], set()
        for k in keys:
            r = w.room(k)
            f = ""
            if r.lair:
                f += "L"
            if r.shop:
                f += "S"
            if any(e.kind == "trap" for e in r.exits.values()):
                f += "T"
            f += "".join(d for d in ("U", "D") if d in r.exits)
            if k in path:
                f += "P"
            if k in cands and k != me:
                f += "C"
            x, y = pos[k]
            rooms.append([k[0], k[1], x, y, f, (r.name or "")[:60]])
            for d, ex in r.exits.items():
                if ex.to in idx and d in VEC:
                    x2, y2 = pos[ex.to]
                    pair = frozenset((k, ex.to))
                    if (x2 - x, y2 - y) == VEC[d] and pair not in seen:
                        seen.add(pair)
                        kind = "t" if ex.kind == "trap" else "d" if ex.door else "h" if not ex.visible else "n"
                        edges.append([idx[k], idx[ex.to], kind])
        for a_, b_, kind in getattr(fake, "_vlinks", []):
            if a_ in idx and b_ in idx:
                edges.append([idx[a_], idx[b_], "v"])
        mobs = len(st.view.monsters) if st.view and st.view.monsters else 0
        return {"me": list(me), "name": (w.room(me).name or ""), "rooms": rooms, "edges": edges, "mobs": mobs}

    def me(self) -> dict:
        with self.lock:
            return dict(self.snap)

    def peers(self) -> list:
        """Every MudPilot on this PC (sibling data folders), from their control folders."""
        here = os.path.normcase(os.path.abspath(config.DATA_DIR))
        out = []
        for ctl in sorted(glob.glob(os.path.join(os.path.dirname(here), "data*", "control"))):
            folder = os.path.dirname(ctl)
            st = _read_json(os.path.join(ctl, "status.json")) or {}
            web = _read_json(os.path.join(ctl, "web.json")) or {}
            mine = os.path.normcase(os.path.abspath(folder)) == here
            if mine:
                snap = self.me()
                st = {**st, **snap} if snap else st
            if not st:
                continue
            age = time.time() - float(st.get("t") or 0)
            if age > 7 * 86400:
                continue                                  # an old, unused data folder
            out.append({
                "folder": os.path.basename(folder), "me": mine, "fresh": age < FRESH_SECS, "age": round(age),
                "port": (self.port if mine else (int(web.get("port") or 0) if not web.get("off") else 0)),
                **{k: st.get(k) for k in ("name", "connected", "in_game", "status", "walking", "path", "room",
                                          "room_name", "hp_pct", "ma_pct", "hp", "max_hp", "ma", "max_ma",
                                          "in_combat", "exp_hr", "exp_session", "leader", "party", "level",
                                          "version", "laps", "exp_need", "exp_to", "lvl_secs", "can_train")},
            })
        out.sort(key=lambda p: (not p["me"], not p["fresh"], p["folder"]))
        return out

    def open_to(self, ip: str) -> bool:
        """'No pairing' ticked (Dan, 12-19: "Anybody in my lan wants to play mud IDGAF"): a device on the tailnet, or
        this PC itself, gets in without the key. Never a plain LAN address — only what can reach the tailnet address."""
        if not getattr(self.s.settings, "web_no_pair", False):
            return False
        try:
            a = ipaddress.ip_address(ip)
        except ValueError:
            return False
        return a in TAILNET or a.is_loopback

    def auth_ok(self, ip: str, key: str, header: bool = True) -> bool:
        now = time.time()
        if self.open_to(ip) and header:
            # (security hunt 12-20) only with the page's own X-MudPilot-Key header, even an empty one: another web site
            # open on a tailnet phone can't add that header without the browser asking first (nothing here answers),
            # but it could post a plain form to http://mudpilot/api/do — 'type drop all' with no key at all
            return True
        if self.blocked.get(ip, 0) > now:
            return False
        good = get_key()
        if good and key and hmac.compare_digest(good.encode(), key.encode()):
            return True
        self._fail(ip, now)
        return False

    def _fail(self, ip, now):
        f = [t for t in self.fails.get(ip, []) if now - t < FAIL_WINDOW] + [now]
        self.fails[ip] = f
        if len(f) >= FAIL_MAX:
            self.blocked[ip] = now + BLOCK_SECS
            self.fails[ip] = []
            self.s._bg.put(lambda: self.s.log(f"Phone page: {ip} kept failing — shut out for 10 minutes"))

    _pair_lock = threading.Lock()

    def pair(self, ip: str, code: str) -> str:
        # (security hunt 12-20) one try at a time: the server answers on many threads, and 400 wrong codes sent at once
        # all read 'tries: 0' before any was written back — the code never burnt after 5, so a 6-digit code fell to
        # brute force. Now each try reads the count the last one wrote.
        with self._pair_lock:
            return self._pair(ip, code)

    def _pair(self, ip: str, code: str) -> str:
        now = time.time()
        if self.blocked.get(ip, 0) > now:
            return ""
        d = self._read_pair()
        if (not d or now > float(d.get("until") or 0)) and self.code and now < self.code["until"]                 and not self.code.get("shared"):
            salt = "own"                      # (no shared file: this MudPilot's own code)
            d = {"h": _code_hash(self.code["code"], salt), "salt": salt, "until": self.code["until"],
                 "tries": self.code.get("tries", 0), "own": True}
        if not d or now > float(d.get("until") or 0):
            self._fail(ip, now)
            return ""
        if not hmac.compare_digest(str(d.get("h", "")).encode(), _code_hash(code, d.get("salt", "")).encode()):
            d["tries"] = int(d.get("tries") or 0) + 1
            if d.get("own") and self.code:
                self.code["tries"] = d["tries"]
            if d["tries"] >= CODE_TRIES:
                self._write_pair(None)
                self.code = None
                self.s._bg.put(lambda: self.s.log("Phone page: pairing code used up by wrong tries — make a new one"))
            elif not d.get("own"):
                self._write_pair(d)
            self._fail(ip, now)
            return ""
        self._write_pair(None)
        self.code = None
        self.s._bg.put(lambda: self.s.log(f"Phone page: a phone paired from {ip}"))
        return get_key(create=True)


    # -- control (web_control)
    def control_why(self) -> str:
        """'' when the phone may press buttons here, else why not."""
        if not getattr(self.s.settings, "web_control", False):
            return "watch-only (tick 'Let paired phones control this MudPilot' in Settings → Phone alerts)"
        try:
            ip = ipaddress.ip_address(self.addr)
        except ValueError:
            return "watch-only (not listening yet)"
        if not (ip in TAILNET or ip.is_loopback):
            return "watch-only on a LAN address — control needs the Headscale/Tailscale address"
        return ""

    def control_on(self) -> bool:
        return not self.control_why()

    def act(self, a: str, v: str = "") -> dict:
        """One phone action. Runs on the main (window) thread."""
        why = self.control_why()
        if why:
            return {"ok": False, "msg": why}
        now = time.time()
        if now - self._last_act < ACT_GAP:
            return {"ok": False, "msg": "one at a time"}
        self._last_act = now
        a = (a or "").strip().lower()
        v = "" if v is None else str(v)
        try:
            fn = getattr(self, "_a_" + a, None) if a.isidentifier() else None
            if not fn:
                return {"ok": False, "msg": "unknown action"}
            msg = fn(v)
        except Exception as ex:                       # never let the phone take the window down
            self.s.log(f"Phone: {a} failed ({ex})")
            return {"ok": False, "msg": f"didn't work ({ex.__class__.__name__})"}
        if isinstance(msg, tuple):
            return {"ok": bool(msg[0]), "msg": msg[1]}
        return {"ok": True, "msg": msg or "done"}

    @property
    def app(self):
        return getattr(self.s, "phone_ui", None)

    def _say(self, m):
        self.s.log("Phone: " + m)

    def _a_stop(self, v):
        self._say("Stop")
        if self.app:
            self.app.stop_bot()
        else:
            self.s.bot.stop("Stopped by you (phone)")
            self.s.state.pending.clear()
        return "stopped"

    def _a_rego(self, v):
        b = self.s.bot
        if b.walking:
            return False, "already going"
        if not getattr(b, "resume", None):
            return False, "nothing to Rego"
        self._say("Rego")
        if self.app:
            self.app.stop_or_rego()
        else:
            if getattr(self.s.settings, "hands_off", False):
                self.s.hands_on("Rego from the phone")
            b.rego()
        return "going again"

    def _room(self, v):
        import re
        m = re.match(r"^\s*(\d+)\s*/\s*(\d+)\s*$", v or "")
        if not m:
            return None
        key = (int(m.group(1)), int(m.group(2)))
        return key if self.s.world.room(key) else None

    def _go(self, v, how):
        key = self._room(v)
        if not key:
            return False, "no such room"
        r = self.s.world.room(key)
        word = {"goto": "Go to", "run": "Run to", "sneak": "Sneak to"}[how]
        self._say(f"{word} {key[0]}/{key[1]} {r.name}")
        if self.app:
            if how == "goto":
                self.app.goto_room(key)
            else:
                self.app.run_to_room(key, how)
        else:
            if getattr(self.s.settings, "hands_off", False):
                self.s.hands_on("Go to from the phone")
            self.s.bot.goto(key)
        return f"{word} {r.name}"

    def _a_goto(self, v):
        return self._go(v, "goto")

    def _a_run(self, v):
        return self._go(v, "run")

    def _a_sneak(self, v):
        return self._go(v, "sneak")

    def _a_loop(self, v):
        s, bot = self.s, self.s.bot
        p = next((p for p in s.paths if p.is_loop and (p.title or p.start_label) == v), None)
        if not p:
            return False, "no such loop"
        self._say(f"Loop {p.title or p.start_label}")
        from .gotodlg import recent_add
        recent_add(s, "loop", p.title or p.start_label)
        if getattr(s.settings, "hands_off", False):
            if self.app:
                self.app._var("hands_off").set(False)
            s.hands_on("Loop from the phone")
        bot.user_walk()
        here = s.state.room
        if here and p.resolved and p.steps and p.steps[0].room and not any(st.room == here for st in p.steps):
            if self.app:
                self.app.plan_route(lambda ask: bot.goto(p.steps[0].room, then=p, ask=ask), "to the loop's start")
            else:
                bot.goto(p.steps[0].room, then=p)
        else:
            bot.start_path(p, loop=True)
        return f"looping {p.title or p.start_label}"

    def _boss(self, v):
        try:
            return self.s.world.monsters.get(int(v))
        except (TypeError, ValueError):
            return None

    def _a_hunt(self, v):
        """Tick / untick Hunt on a boss (the Bosses tab's Hunt box)."""
        mon = self._boss(v)
        if not mon:
            return False, "no such monster"
        r = self.s.bosses.rec(mon)
        r["hunt"] = not r.get("hunt")
        self.s.bosses.save()
        self._say(f"Hunt {mon['name']} {'on' if r['hunt'] else 'off'}")
        try:
            if self.app:
                self.app.refresh_bosses()
        except Exception:
            pass
        return f"{mon['name']}: hunt {'on' if r['hunt'] else 'off'}"

    def _a_huntnow(self, v):
        """Go after it now (the Bosses tab's Hunt now), its route planned off the window's thread."""
        mon = self._boss(v)
        if not mon:
            return False, "no such monster"
        s = self.s
        if s.bosshunt.active:
            return False, f"already hunting {s.bosshunt.active['name']}"
        self._say(f"Hunt now: {mon['name']}")
        if getattr(s.settings, "hands_off", False):
            if self.app:
                self.app._var("hands_off").set(False)
            s.hands_on("Hunt now from the phone")
        s.bot.user_walk()
        from . import bgplan
        bgplan.plan(s, lambda _a: s.bosshunt.hunt_now(mon),
                    lambda res, err: s.log("Boss hunt: " + (res if err is None else f"couldn't plan it ({err})")),
                    after=getattr(s, "tk_after", None))
        return f"hunting {mon['name']} — working out the route"

    def _a_combat(self, v):
        v = (v or "").lower()
        if v not in ("fight", "sneak", "run"):
            return False, "fight, sneak or run"
        self._say(f"Combat {v}")
        if self.app:
            self.app.set_combat_mode(v, why="phone")
        else:
            self._setting("auto_combat", v != "run")
            self._setting("sneak_by", v == "sneak")
        return {"fight": "Fight", "sneak": "Sneak by", "run": "Run"}[v]

    def _setting(self, key, val):
        if self.app:
            self.app._var(key).set(val)
        else:
            setattr(self.s.settings, key, val)
            self.s.settings.save()

    def _a_toggle(self, v):
        if v not in PHONE_TOGGLES or not hasattr(self.s.settings, v):
            return False, "not a phone toggle"
        new = not bool(getattr(self.s.settings, v))
        self._say(f"{v} {'on' if new else 'off'}")
        if v == "hands_off" and not new and not self.app:
            self.s.hands_on("Hands off switched off from the phone")
        self._setting(v, new)
        return f"{v} {'on' if new else 'off'}"

    def _a_hangup(self, v):
        if not self.s.telnet.connected:
            return False, "not connected"
        self._say("Hang up")
        self.s.safety.hangup("from your phone", manual=True)
        return "hung up — it stays offline until you Connect"

    def _a_connect(self, v):
        if self.s.telnet.connected:
            return False, "already connected"
        st = self.s.settings
        if not (st.host and st.username and st.save_password and config.get_password(st.username, st.host)):
            return False, "no saved password for this character — connect once on the PC"
        if not self.app:
            return False, "the window isn't open"
        self._say("Connect")
        self.app.connect_toggle()
        return "connecting"

    def _a_update(self, v):
        """Dan, 2026-12-08: update from the phone page. The same as '@update' by telepath: only GitHub's newest official
        release, only if newer; restarts at a safe moment (control.py waits out fights etc.) and logs back in."""
        if not _can_update():
            return False, "this copy can't update itself (runs from source, or wasn't opened from its shortcut)"
        r = self.s.remote
        if getattr(r, "_upd", None):
            return False, "already updating"
        self._say("Update")
        msg = r.start_update("phone", quiet=True)
        return bool(getattr(r, "_upd", None)), msg

    def _a_train(self, v):
        ok, msg = self.s.training.go_now()
        if ok:
            self._say("Train")
        return (msg if ok else (False, msg))

    def _a_lapstop(self, v):
        b = self.s.bot
        if b.stop_after_lap:
            b.stop_after_lap = ""
            self._say("Stop after this lap — off")
            return "won't stop after the lap"
        if not (b.walking and b.loop):
            return False, "not looping"
        b.stop_after_lap = "lap"
        self._say("Stop after this lap")
        return "stops when this lap's done (not in a lair room)"

    def _a_relog(self, v):
        """Log out and straight back in, carrying on the way it does after a dropped line (a stuck or laggy character).
        Not mid-fight: hanging up there leaves the character standing in it."""
        s = self.s
        if not s.telnet.connected:
            return False, "not connected — use Connect"
        if s.state.in_combat:
            return False, "in a fight — wait for it to end (or Hang up)"
        if not getattr(s.settings, "auto_reconnect", False):
            return False, "Auto-reconnect is off for this character — Hang up, then Connect"
        if not getattr(s, "_last_addr", None):
            return False, "don't know where to reconnect — Hang up, then Connect"
        self._say("Relog")
        now = time.time()
        s._want_connected = True
        s._drop_started = now                     # (not a dropped line: no 'line dropped' alert for it)
        s._closed_at = now - s._retry_delay() + 8
        s._closed_at_kept_until = now + 15
        s.log("Relogging from the phone — back in about 10 s, then carrying on")
        s.send_exit_cmd()
        s.telnet.close()
        return "relogging — back in about 10 s"

    def _a_type(self, v):
        text = "".join(ch for ch in (v or "") if ch.isprintable())[:TYPE_MAX].strip()
        if not text:
            return False, "nothing to send"
        if not self.s.telnet.connected:
            return False, "not connected"
        self._say(f"typed '{text}'")
        if self.app:
            from .app import split_commands
            for c in split_commands(text, self.s.settings.command_splitter):
                self.app.send_typed(c)
        else:
            self.s.send(text)
        return "sent"

    def _a_chat(self, v):
        """Say something on a chat channel: v = {"ch": "Gossip", "to": "Name", "msg": "..."} (JSON)."""
        from .chat import SEND
        try:
            d = json.loads(v or "{}")
            if not isinstance(d, dict):
                raise ValueError
        except ValueError:
            return False, "bad chat message"
        ch = str(d.get("ch") or "")
        tmpl = SEND.get(ch)
        if not tmpl:
            return False, "unknown channel"
        msg = "".join(c for c in str(d.get("msg") or "") if c.isprintable()).strip()
        to = str(d.get("to") or "").strip()
        if not msg:
            return False, "nothing to send"
        if "{to}" in tmpl and not (to.isalnum() and len(to) <= 20):
            return False, "who to? (a name)"
        cmd = tmpl.format(to=to, msg=msg)[:TYPE_MAX]
        if not self.s.telnet.connected:
            return False, "not connected"
        self._say(f"{ch.lower()}" + (f" to {to}" if "{to}" in tmpl else "") + f": '{msg[:60]}'")
        self.s.send(cmd)                  # as the Chat tab sends it: no aliases, no ';' splitting
        return "sent"

    def places(self, q: str = "") -> dict:
        """Rooms and loops for the phone's pickers (main thread)."""
        s = self.s
        q = (q or "").strip().lower()
        rooms, seen = [], set()
        try:
            known = s.known_rooms()
        except Exception:
            known = []
        import re as _re
        flat = lambda t: _re.sub(r"\s+", " ", _re.sub(r"[^\w\s]+", " ", (t or "").lower())).strip()
        fq = flat(q)                      # (punctuation doesn't count, as in Goto — bug hunt 12-20)
        for area, name, key in known:
            if not key or tuple(key) in seen:
                continue
            if q and q not in (name or "").lower() and q not in (area or "").lower() and q != f"{key[0]}/{key[1]}" \
                    and not (fq and fq in flat(name)):
                continue
            seen.add(tuple(key))
            rooms.append({"k": f"{key[0]}/{key[1]}", "n": name, "a": area or ""})
        if q:
            import re
            m = re.match(r"^(\d+)\s*/\s*(\d+)$", q)
            extra = []
            if m:
                r = s.world.room((int(m.group(1)), int(m.group(2))))
                extra = [r] if r else []
            elif len(q) >= 3:
                try:
                    extra = s.world.search_rooms(q, limit=40)
                except Exception:
                    extra = []
            for r in extra:
                if tuple(r.key) not in seen:
                    seen.add(tuple(r.key))
                    rooms.append({"k": f"{r.key[0]}/{r.key[1]}", "n": r.name, "a": "map"})
        loops = sorted({(p.title or p.start_label) for p in s.paths if p.is_loop and (p.title or p.start_label)},
                       key=str.lower)
        if q:
            loops = [l for l in loops if q in l.lower()]
        return {"rooms": rooms[:150], "loops": loops[:150], "bosses": self.boss_list(q)}

    def boss_list(self, q: str = "") -> list:
        """The Bosses tab for the phone (Dan 12-25: "hit a hunt button and see the hunt list or modify it"): the
        tracked bosses (Hunt ones first) with their timers; a search also lists monsters to add."""
        b = self.s.bosses
        q = (q or "").strip().lower()
        out, seen = [], set()
        mons = [m for m in b.tracked() if not q or q in m["name"].lower()]
        mons.sort(key=lambda m: (not (b.data.get(str(m["num"])) or {}).get("hunt"), m["name"].lower()))
        if q and len(q) >= 3:
            mons += [m for m in b.search(q, limit=20)]
        for m in mons:
            if m["num"] in seen:
                continue
            seen.add(m["num"])
            r = b.data.get(str(m["num"])) or {}
            try:
                txt = b.status(m["num"])[0]
            except Exception:
                txt = ""
            out.append({"num": m["num"], "n": m["name"], "st": txt, "hunt": bool(r.get("hunt"))})
        return out[:60]

    def on_main(self, fn, timeout=MAIN_WAIT):
        """Run fn on the window's thread (Session.poll drains _bg) and wait for its answer."""
        box, done = {}, threading.Event()

        def job():
            try:
                box["r"] = fn()
            except Exception as ex:
                box["r"] = {"ok": False, "msg": f"didn't work ({ex.__class__.__name__})"}
            done.set()
        self.s._bg.put(job)
        if not done.wait(timeout):
            return {"ok": False, "msg": "MudPilot didn't answer in time — it may still do it"}
        return box.get("r")


def _can_update() -> bool:
    try:
        from . import updater
        return updater.under_launcher() and updater.frozen()
    except Exception:
        return False


def _upd_text(s) -> str:
    """What an update under way is doing ('' when none)."""
    u = getattr(getattr(s, "remote", None), "_upd", None)
    if not u:
        return ""
    ver = u.get("ver")
    return {"checking": "checking for a newer MudPilot",
            "downloading": f"downloading {ver}",
            "ready": f"{ver} downloaded — restarting at a safe moment",
            "restarting": f"restarting into {ver} at a safe moment (back in 2-3 min)"}.get(u.get("state"), "")


def _newer() -> str:
    try:
        from . import updater
        return updater.newer()
    except Exception:
        return ""


def _newest() -> str:
    """The newest MudPilot this copy knows of (its own version if GitHub hasn't been asked)."""
    try:
        from . import updater
        return updater.newer() or __version__
    except Exception:
        return __version__


ACCT_ORDER = ("fighting", "resting", "moving", "in a room, between steps", "waiting on party", "not walking")


def _acct(b) -> dict:
    """Where the time went: the 10 minutes being counted now (once 2 of them are in), else the last 10 logged."""
    a = dict(getattr(b, "acct", None) or {})
    tot = sum(a.values())
    if tot >= 120:
        mins = round(tot / 60)
        return {"label": f"Last {mins} min", "parts": [[k, round(100 * v / tot)] for k, v in
                                                        sorted(a.items(), key=lambda kv: -kv[1]) if v / tot >= 0.01]}
    last = getattr(b, "acct_summary", "") or ""
    parts = []
    for bit in last.split(" · ")[0].split(", "):
        k, _, v = bit.rpartition(" ")
        if k and v.endswith("%"):
            try:
                parts.append([k, int(v[:-1])])
            except ValueError:
                pass
    return {"label": "Last 10 min", "parts": parts} if parts else {}


def _alerts(s, n=12, secs=24 * 3600) -> list:
    now = time.time()
    h = list(getattr(getattr(s, "notify", None), "history", None) or [])
    return [x for x in h if now - x[0] < secs][-n:][::-1]


def _combat_mode(cfg) -> str:
    return "run" if not getattr(cfg, "auto_combat", True) else "sneak" if getattr(cfg, "sneak_by", False) else "fight"


def _peer_target(folder: str):
    """(addr, port) of another MudPilot's phone page on this PC, by its data folder name ('data-Buddy'), or None."""
    if not folder or not folder.startswith("data") or any(c in folder for c in ("/", "\\", ":", ".")):
        return None
    here = os.path.abspath(config.DATA_DIR)
    if folder == os.path.basename(here):
        return None
    web = _read_json(os.path.join(os.path.dirname(here), folder, "control", "web.json")) or {}
    try:
        port = int(web.get("port") or 0)
    except (TypeError, ValueError):
        return None
    addr = str(web.get("addr") or "")
    if web.get("off") or not port or not bind_ok(addr):
        return None
    return addr, port


def _loopback(addr: str) -> bool:
    try:
        return ipaddress.ip_address(addr).is_loopback
    except ValueError:
        return False


def _read_json(p):
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------- HTTP
class _Handler(BaseHTTPRequestHandler):
    server_version = "MudPilot"
    sys_version = ""
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):          # no request log (it would only fill the console)
        pass

    @property
    def remote(self) -> WebRemote:
        return self.server.remote

    COOKIE = "mpk"
    COOKIE_SECS = 400 * 86400                 # (the longest browsers keep a cookie; renewed every time the page asks)

    def _key(self) -> str:
        """The phone key this request carries: the X-MudPilot-Key header, or — when the page sent that header empty
        (its own storage was wiped) — the key cookie set when it paired. (12-19, Dan: "it seems like I need to pair the
        phone every time": phone browsers throw away a page's own storage after a week or so unused — Safari after 7
        days — but keep a cookie the server set.) The cookie only counts alongside the header: another web site
        can't add that header to a request here without the browser asking first, which nothing here answers."""
        if "X-MudPilot-Key" not in self.headers:
            return ""
        k = (self.headers.get("X-MudPilot-Key") or "").strip()
        if k:
            return k
        from http.cookies import SimpleCookie
        try:
            c = SimpleCookie(self.headers.get("Cookie") or "")
            m = c.get(self.COOKIE)
            return m.value if m else ""
        except Exception:
            return ""

    def _send(self, code, body: bytes, ctype="application/json; charset=utf-8", cache=False):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        ck = getattr(self, "_set_key", "")
        if ck:
            self._set_key = ""
            self.send_header("Set-Cookie", f"{self.COOKIE}={ck}; Max-Age={self.COOKIE_SECS}; Path=/; HttpOnly; "
                                           "SameSite=Strict")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "max-age=300" if cache else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                         "connect-src 'self'; manifest-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
                         "form-action 'none'")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, separators=(",", ":")).encode("utf-8"))

    def _relay(self, body=None) -> bool:
        """(Dan, 2026-12-07: "any way to have all MudPilot instances share the same one?") One page for every
        MudPilot on this PC: a request for another character (X-MudPilot-Peer: its data folder) is passed on to that
        MudPilot's own page here on the PC, key and all — so one address, one home-screen icon, every character.
        True = handled (relayed or refused)."""
        peer = (self.headers.get("X-MudPilot-Peer") or "").strip()
        if not peer:
            return False
        tgt = _peer_target(peer)
        if peer == os.path.basename(os.path.abspath(config.DATA_DIR)):
            return False
        if not tgt:
            self._json(503, {"error": "that MudPilot's phone page isn't on", "ok": False,
                             "msg": "that MudPilot's phone page isn't on"})
            return True
        import urllib.request
        import urllib.error
        req = urllib.request.Request(f"http://{tgt[0]}:{tgt[1]}{self.path}", data=body,
                                     method=self.command if self.command != "HEAD" else "GET",
                                     headers={"X-MudPilot-Key": self._key() or (
                                         get_key() if self.remote.open_to(self.client_address[0]) else ""),
                                              "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=12) as r:
                self._send(r.status, r.read(1 << 20))
        except urllib.error.HTTPError as e:
            self._send(e.code, e.read(1 << 16) or b"{}")
        except (OSError, ValueError):
            self._json(502, {"error": "couldn't reach that MudPilot", "ok": False, "msg": "couldn't reach that MudPilot"})
        return True

    def do_GET(self):
        from . import webpage
        u = urlparse(self.path)
        ip = self.client_address[0]
        static = webpage.FILES.get(u.path)
        if static:
            body, ctype = static
            return self._send(200, body.encode("utf-8"), ctype)       # never cached: an update reaches the phone at once
        if not u.path.startswith("/api/"):
            return self._send(404, b"not found", "text/plain")
        k = self._key()
        if not self.remote.auth_ok(ip, k, "X-MudPilot-Key" in self.headers):
            return self._json(403, {"error": "not paired"})
        self._set_key = k                         # (renew the cookie: a year+ from the last time you looked)
        if u.path != "/api/peers" and self._relay():
            return
        if u.path == "/api/me":
            return self._json(200, self.remote.me())
        if u.path == "/api/screen":
            try:
                since = int((parse_qs(u.query).get("since") or ["0"])[0])
            except ValueError:
                since = 0
            return self._json(200, self.remote.screen(since))
        if u.path == "/api/peers":
            return self._json(200, {"peers": self.remote.peers(), "newest": _newest()})
        if u.path == "/api/map":
            return self._json(200, self.remote.on_main(self.remote.map_data) or {})
        if u.path == "/api/chat":
            try:
                since = float((parse_qs(u.query).get("since") or ["0"])[0])
            except ValueError:
                since = 0.0
            return self._json(200, self.remote.chat(since if since == since else 0.0))
        if u.path == "/api/places":
            if not self.remote.control_on():
                return self._json(200, {"rooms": [], "loops": [], "bosses": [], "error": self.remote.control_why()})
            q = (parse_qs(u.query).get("q") or [""])[0][:60]
            return self._json(200, self.remote.on_main(lambda: self.remote.places(q)) or {})
        return self._json(404, {"error": "no such thing"})

    do_HEAD = do_GET

    def do_POST(self):
        u = urlparse(self.path)
        ip = self.client_address[0]
        try:
            n = min(int(self.headers.get("Content-Length") or 0), 2048)
        except ValueError:
            n = 0
        raw = self.rfile.read(n) if n else b""
        if u.path == "/api/do":
            k = self._key()
            if not self.remote.auth_ok(ip, k, "X-MudPilot-Key" in self.headers):
                return self._json(403, {"error": "not paired"})
            self._set_key = k
            if self._relay(raw):
                return
            try:
                d = json.loads(raw.decode("utf-8") or "{}") or {}
                a, v = str(d.get("a") or ""), str(d.get("v") or "")
            except (ValueError, AttributeError, UnicodeDecodeError):
                return self._json(400, {"ok": False, "msg": "bad request"})
            return self._json(200, self.remote.on_main(lambda: self.remote.act(a, v)))
        if u.path != "/api/pair":
            return self._json(404, {"error": "no such thing"})
        try:
            code = str((json.loads(raw.decode("utf-8") or "{}") or {}).get("code") or "")
        except (ValueError, AttributeError):
            code = ""
        key = self.remote.pair(ip, code)
        if not key:
            return self._json(403, {"error": "wrong or expired code"})
        self._set_key = key
        return self._json(200, {"key": key})
