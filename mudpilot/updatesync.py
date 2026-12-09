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


class UpdateSync:
    def __init__(self, session):
        self.s = session
        self.pending = None          # {"ver", "who", "how", "until"}
        self._done = set()           # versions offered once already (cancelled, started, or not for us)
        self._poll_at = 0.0
        self._await = None           # {"p", "until"}: waiting for another character here to finish installing it
        self._sig_seen = self._read_signal_t()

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

    def cancel(self, why="you said not now"):
        p = self.pending
        if not p:
            return
        self.pending = None
        self._done.add(p["ver"])
        self.s.log(f"Update: staying on {__version__} for now ({why}) — Help → Check for updates when you're ready")

    def go_now(self):
        if self.pending:
            self.pending["until"] = 0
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
