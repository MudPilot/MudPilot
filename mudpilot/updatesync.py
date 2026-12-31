"""Update one MudPilot, the others follow (Dan, 2026-12-07: "when i update 1 mudpilot it just automatically updates
the others... a 20 second countdown pop up for someone to cancel if now's not a good time").

Two ways the word goes out when this copy updates (the Update button's restart, or @update):
  - the other characters that share this install on this PC: a small file in the install folder, update.signal;
  - the MudPilots in your party, wherever they are: '@mpsync update <version>' by telepath.
Each one that gets it, running an older version from its shortcut, shows a 20 s countdown — "Not now" stops it —
then updates the way @update does: only GitHub's newest official release (never what the sender says), restarting
at a safe moment (fights, deadly rooms, the pyramid timer…) and logging back in. A version already in app\\ (another
character here installed it) needs no download, only the restart."""
from __future__ import annotations

import json
import os
import time

from . import __version__

COUNTDOWN = 20
INSTALL_WAIT = 240              # s: a character on this PC is installing it — wait for that, don't download it again
SIGNAL_FRESH = 15 * 60          # an update.signal older than this is history, not a reason to update now
POLL = 5
HOLD_SECS = 2 * 3600            # (Dan, 12-10) 'Not now' holds every MudPilot on this PC this long


def hold_path() -> str:
    from . import updater
    return os.path.join(updater.install_dir(), "update.hold")


def held():
    """{'until', 'by', 't'} while a 'Not now' hold is on for this PC, else None."""
    try:
        with open(hold_path(), encoding="utf-8") as f:
            d = json.load(f)
        if float(d.get("until") or 0) > time.time():
            return d
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return None


def set_hold(by: str, secs: int = HOLD_SECS):
    try:
        p = hold_path()
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"until": time.time() + secs, "by": by, "t": time.time()}, f)
        os.replace(p + ".tmp", p)
    except OSError:
        pass


def clear_hold():
    try:
        os.remove(hold_path())
    except OSError:
        pass


class UpdateSync:
    def __init__(self, session):
        self.s = session
        self.pending = None          # {"ver", "who", "how", "until"}
        self._done = set()           # versions offered once already (cancelled, started, or not for us)
        self._poll_at = 0.0
        self._await = None           # {"p", "until"}: waiting for another character here to finish installing it
        self._sig_seen = self._read_signal_t()
        h = held()
        self._hold_seen = float((h or {}).get("t") or 0)
        self._hold_said = None

    # ------------------------------------------------------------ out
    @staticmethod
    def signal_path() -> str:
        from . import updater
        return os.path.join(updater.install_dir(), "update.signal")

    def announce(self, ver: str):
        """This copy is restarting into `ver`: tell the others."""
        cfg = self.s.settings
        if not getattr(cfg, "update_others", True):
            return
        me = cfg.my_name or "another MudPilot"
        self._done.add(ver)
        try:
            p = self.signal_path()
            tmp = p + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"ver": ver, "by": me, "t": time.time(), "pid": os.getpid()}, f)
            os.replace(tmp, p)
            self._sig_seen = self._read_signal_t()
        except OSError:
            pass
        told = []
        try:
            ps = self.s.partysync
            for n in ps._peers_now():
                self.s.send(f"/{n} @mpsync update {ver}", from_bot=True)
                told.append(n)
        except Exception:
            pass
        self.s.log(f"Update: telling the other MudPilots to update to {ver} too"
                   + (f" ({', '.join(told)} in your party, and the other characters on this PC)" if told
                      else " (the other characters on this PC)"))

    # ------------------------------------------------------------ in
    def offer(self, ver: str, who: str, how: str):
        """Another MudPilot updated to `ver`: count down, then update this one too (unless you say not now)."""
        from . import updater
        ver = (ver or "").strip()
        if not ver or ver in self._done or self.pending:
            return
        if updater.vtuple(ver) <= updater.vtuple(__version__):
            self._done.add(ver)
            return
        h = held()
        if h:
            if self._hold_said != ver:
                self._hold_said = ver
                self.s.log(f"Update: {who} updated to MudPilot {ver} — not following yet ('Not now' on "
                           f"{h.get('by') or 'a character here'} holds updates till "
                           f"{time.strftime('%H:%M', time.localtime(float(h['until'])))})")
            return
        if not getattr(self.s.settings, "update_others", True):
            self._done.add(ver)
            self.s.log(f"Update: {who} updated to MudPilot {ver} — not following (Settings: update with the others "
                       "is off). Update when you're ready")
            return
        if not (updater.under_launcher() and updater.frozen()):
            self._done.add(ver)
            self.s.log(f"Update: {who} updated to MudPilot {ver} — this copy runs from source, update it by hand")
            return
        self.pending = {"ver": ver, "who": who, "how": how, "until": time.time() + COUNTDOWN}
        self.s.log(f"Update: {who} updated to MudPilot {ver} — updating this one too in {COUNTDOWN} s "
                   "('Not now' on the pop-up to stay on this version)")
        try:
            self.s.on_update_offer(dict(self.pending))
        except Exception:
            pass

    def cancel(self, why="you said not now", hold=True):
        """'Not now': this one stays, and (Dan, 12-10: "the not now isn't working quite right") so does every MudPilot
        on this PC for the next two hours — the hourly auto-update too — and a restart for the update that's already
        waiting for a safe moment is called off (Buddy's click landed the second the countdown ran out)."""
        p = self.pending
        self.pending = None
        self._await = None
        if p:
            self._done.add(p["ver"])
        withdrew = self._withdraw_restart()
        if hold:
            set_hold(self.s.settings.my_name or "a character here")
            h = held()
            self._hold_seen = float((h or {}).get("t") or 0)
        if p or withdrew:
            self.s.log(f"Update: staying on {__version__} for now ({why}) — every MudPilot on this PC holds off for "
                       f"{HOLD_SECS // 3600} h; Help → Check for updates when you're ready")

    def _withdraw_restart(self) -> bool:
        """Call off a restart this copy asked for to update (not one you asked for from the control folder)."""
        rc = getattr(self.s, "remote", None)
        u = getattr(rc, "_upd", None) if rc else None
        try:
            req = self.s.control._p("restart.request")
            with open(req, encoding="utf-8") as f:
                txt = f.read()
            first = txt.splitlines()[0].lower() if txt else ""
            mine = f"pid={os.getpid()}" in txt
        except (OSError, AttributeError):
            req, first, mine = None, "", False
        gone = False
        if req and mine and "update" in first:
            try:
                os.remove(req)
                gone = True
            except OSError:
                pass
            try:
                self.s.control._asked_at = 0.0
            except AttributeError:
                pass
        if u and (u.get("auto") or u.get("quiet")):
            rc._upd = None
            gone = True
        if gone:
            try:
                self.s.on_banner(f"Update called off — staying on MudPilot {__version__}", "up")
            except Exception:
                pass
        return gone

    def go_now(self):
        clear_hold()
        if self.pending:
            self.pending["until"] = 0
            # (report 12-30: 'Update now' did nothing — the automatic follow's "once the Go to is done" hold caught it
            #  again, with a stopped Go to that would hold it for half an hour. You asked: the restart still waits for
            #  a safe moment, but not for that)
            self.pending["asked"] = True
            self.tick()

    @staticmethod
    def _installed(ver) -> bool:
        from . import updater
        try:
            from . import launcher
            return ver in launcher.app_versions(updater.install_dir())
        except Exception:
            return False

    def _start(self, p):
        self._done.add(p["ver"])
        self.pending = None
        installed = self._installed(p["ver"])
        if not installed and p.get("how") == "pc":
            # (Dan, 2026-12-07: PVE and Buddy both 'Access is denied: MudPilot-0.8.227.48.zip.part' — Miserable's
            # restart was installing that very zip while they downloaded it again into the same file.) The one that
            # told us is restarting into it right now: wait for its install, then just restart
            self._await = {"p": p, "until": time.time() + INSTALL_WAIT}
            self.s.log(f"Update: waiting for {p['who']} to finish installing MudPilot {p['ver']}, then restarting "
                       "into it")
            return
        self._go(p, installed)

    def _go(self, p, installed):
        rc = self.s.remote
        if installed:
            # another character here already brought it in: just the safe restart
            self.announce(p["ver"])                    # (its own party, wherever they are, follows too)
            self.s.log(f"Update: MudPilot {p['ver']} is already installed here — restarting into it at a safe moment")
            try:
                self.s.on_banner(f"Updating to MudPilot {p['ver']} (with {p['who']}) — restarting at a safe moment",
                                 "down")
            except Exception:
                pass
            try:
                from . import control
                with open(self.s.control._p("restart.request"), "w") as f:
                    f.write(control.request_text(f"update with {p['who']}"))
            except OSError as e:
                self.s.log(f"Update failed: couldn't ask for the restart ({e})")
            return
        why = rc.start_update(p["who"], quiet=True)
        if why:
            self.s.log(f"Update: {why}")

    # ------------------------------------------------------------ tick
    @classmethod
    def _read_signal(cls):
        try:
            with open(cls.signal_path(), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    @classmethod
    def _read_signal_t(cls) -> float:
        d = cls._read_signal()
        return float((d or {}).get("t") or 0)

    def tick(self):
        now = time.time()
        if now >= getattr(self, "_hold_check", 0):
            self._hold_check = now + 2
            h = held()
            t = float((h or {}).get("t") or 0)
            if h and t > self._hold_seen:
                # 'Not now' on another character here: this one stays too
                self._hold_seen = t
                if self.pending or self._await or getattr(getattr(self.s, "remote", None), "_upd", None):
                    self.cancel(f"Not now on {h.get('by') or 'another character'}", hold=False)
        aw = self._await
        if aw and now >= self._poll_at + POLL:
            self._poll_at = now
            if self._installed(aw["p"]["ver"]):
                self._await = None
                self._go(aw["p"], True)
            elif now > aw["until"]:
                self._await = None
                self.s.log(f"Update: {aw['p']['who']}'s install of {aw['p']['ver']} didn't show up — fetching it myself")
                self._go(aw["p"], False)
            return
        p = self.pending
        if p and now >= p["until"]:
            # (Dan, 12-12) following another MudPilot's update is still an update: same rules as the hourly one —
            # never on the way to a boss (a Go to, even one stopped partway), never while you play by hand
            try:
                why = "" if p.get("asked") else self.s.remote._auto_hold()
            except Exception:
                why = ""
            if why:
                p["until"] = now + 30
                if p.get("held") != why:
                    p["held"] = why
                    self.s.log(f"Update: following {p['who']} to MudPilot {p['ver']} once {why}")
                return
            self._start(p)
            return
        if now - self._poll_at < POLL:
            return
        self._poll_at = now
        d = self._read_signal()
        t = float((d or {}).get("t") or 0)
        if not d or t <= self._sig_seen:
            return
        self._sig_seen = t
        if d.get("pid") == os.getpid() or now - t > SIGNAL_FRESH:
            return
        self.offer(str(d.get("ver") or ""), str(d.get("by") or "another MudPilot"), "pc")
