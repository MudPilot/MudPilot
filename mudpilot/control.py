"""Control folder (data\\control): lets the desktop restart and update MudPilot on the mini PC with nobody there.

Only these names mean anything; what's inside a request file is never run or obeyed:
  restart.request  stop at a safe moment, note the loop and party, close for the launcher (mudpilot.launcher),
                   which installs a newer MudPilot-*.zip from Downloads, waits on 'hold', and opens MudPilot again
  hold             the launcher doesn't reopen MudPilot while this exists (settings being edited)
  resume.json      written here on the way out; the next start logs back in and carries on with that loop
  status.json      written every 30 s: version, connected, what the bot is doing (for whoever's watching)
  launcher.log     the launcher's own notes
  update-soon      (0.8.201) a restart for an update is about to come: tell the party first, so a player at the
                   keys (Revolution's) knows it's coming. The message is fixed here; the file's contents are ignored
  memsnap.request  (12-21) write memsnap.json here: what's big and growing in memory — names and sizes only, never a
                   password, chat or screen text (memsnap.py). memsnap-trace.request starts tracemalloc so a later
                   snapshot shows growth by source line; memsnap-stop.request stops it (it also stops by itself)
A restart request only works when MudPilot was opened by the launcher — otherwise nothing would reopen it.
"""
from __future__ import annotations

import json
import os
import time

from . import __version__
from . import config

CONTROL_DIR = os.path.join(config.DATA_DIR, "control")
RESTART_EXIT = 3                    # exit code that tells the launcher "reopen me"
POST_FIGHT_LOOK_SECS = 10          # after *Combat Off*, wait this long for the look that shows who's still here
SAFE_WAIT_MAX = 120                 # never wait longer than this for a fight to end
RESUME_MAX_AGE = 30 * 60
STATUS_SECS = 10                    # status.json this often (0.8.201: was 30; the All characters window reads it)


def path(name: str) -> str:
    return os.path.join(CONTROL_DIR, name)


def by_launcher() -> bool:
    return os.environ.get("MUDPILOT_LAUNCHER") == "1"


def request_text(why: str) -> str:
    """What an in-app restart.request says: why, and which MudPilot asked. (A report, 2026-12-09: a second MudPilot
    opened 'anyway' on the same character took the Update button's request and restarted itself; the one that asked
    sat at 'restarting at a safe moment' on the old version.) Only the pid line is read (_for_someone_else)."""
    return f"{why}{chr(10)}pid={os.getpid()}{chr(10)}"


class ControlBox:
    def __init__(self, session, folder: str = CONTROL_DIR):
        self.s = session
        self.dir = folder
        self.started = time.time()
        self.on_restart = None              # the app: save everything and close with RESTART_EXIT
        self.resuming = None                # what resume.json asked for at start-up
        self._next_check = 0.0
        self._next_status = 0.0
        self._asked_at = 0.0
        self._refused = 0.0
        self.app = None                     # the window (app.py sets it): memsnap counts its Tk text widgets too
        self._memsnap = None                # a memory snapshot being taken, one short step per pass (memsnap.py)
        self._memsnap_at = 0.0
        self._memsnap_long = 0.0
        try:
            os.makedirs(self.dir, exist_ok=True)
        except OSError:
            pass

    def _p(self, name):
        return os.path.join(self.dir, name)

    # ------------------------------------------------------------ start-up
    def load_resume(self):
        """resume.json from the last restart: log back in and carry on with the loop, re-invite the party."""
        f = self._p("resume.json")
        try:
            with open(f, encoding="utf-8") as fh:
                r = json.load(fh)
        except (OSError, ValueError):
            return None
        try:
            os.remove(f)
        except OSError:
            pass
        if not isinstance(r, dict) or time.time() - float(r.get("t") or 0) > RESUME_MAX_AGE:
            return None
        s = self.s
        want = os.path.basename(str(r.get("path_file") or "")).lower()
        mp = next((p for p in s.paths if want and os.path.basename(p.filename or "").lower() == want), None)
        if mp is None and want:
            mp = self._path_from_disk(s, want)
        stp_ = r.get("step")
        if mp is not None and isinstance(stp_, int) and 0 <= stp_ <= len(mp.steps or []) and getattr(s, "bot", None):
            s.bot._loop_spot = (mp, stp_)           # (hunt 12-20 loops: back on the loop at the step it was on)
        party = [str(n) for n in r.get("party") or [] if str(n).isalnum()][:6]
        fl = str(r.get("follow") or "")
        if fl.isalpha():
            # a follower doesn't gather a party of its own (Buddy, 2026-10-30, invited Revolution — then
            # 'join Revolution' was 'You must disband your own party first!' every time)
            party = []
            # we stopped our leader before the restart: ask for an invite, join, then @rego them
            s._rejoin = {"leader": fl, "t": time.time(), "asked": 0, "tries": 0, "joined": False}
            s.log(f"Restarted — will ask {fl} for an @invite, join, then @rego")
        if party:
            # Dan, 2026-10-28: after a restart Miserable looped off without Buddy. Hold the loop and re-invite the
            # party we had, until they're back (up to comeback_wait_mins), instead of running solo.
            now_ = time.time()
            wait_ = float(s.settings.comeback_wait_mins or 5) * 60
            s._regroup = {"names": party, "t": now_, "asked": 0, "until": now_ + wait_}
            # (12-14: a member's '@stop until I'm back' was lost — we'd already closed — and another member's automatic
            #  @rego walked the loop off without them. Everyone in the party we had counts as away for the restart: an
            #  @rego from the party waits until they're following again, up to comeback_wait_mins)
            cb = getattr(s, "comeback", None)
            if cb is not None:
                for n in party:
                    cb.away[n.lower()] = now_ - max(0.0, cb.AWAY_SECS - wait_)
                cb.restart_names = {n.lower() for n in party}
        self.resuming = {"title": r.get("title"), "loop": bool(r.get("loop")), "connect": bool(r.get("connected"))}
        rm = r.get("room")
        if isinstance(rm, list) and len(rm) == 2 and all(isinstance(x, int) for x in rm) and getattr(s, "state", None):
            s.state._resume_room = (tuple(rm), time.time())
        if r.get("moving") and getattr(s, "state", None) is not None:
            # closed with a step in flight: the last room saved in the settings is the one we were leaving, and it
            # breaks look-alike ties after logging in (gamestate._narrow). Live 12-20 15:08, PVE: 'w' from 13/523 went
            # out 1 s before the update restart, back in at 13/524 the tracker took 13/523 from there and the loop
            # walked one room past the end of the beach ('Off path at 13/529'). Let 'pro' / the tracker find it
            s.state.last_known = None
        # (0.8.201, bug hunt: the hang-up comes back too — held at the menu, and no connect till the stay-offline
        #  time is up; 'hold_off' is the seconds still to wait, -1 = until you connect yourself)
        if r.get("hold_realm"):
            s.hold_realm = True
        try:
            hu = float(r.get("hung_up_until") or 0)
        except (TypeError, ValueError):
            hu = 0.0
        if hu < 0 or hu > time.time():
            s.safety.hung_up_until = float("inf") if hu < 0 else hu
            self.resuming["hold_off"] = -1 if hu < 0 else hu - time.time()
            s.log("Hung up before the restart — " + ("staying off until you connect" if hu < 0 else
                                                      f"staying off {int((hu - time.time()) / 60) + 1} more min"))
        if str(r.get("hunt") or "").isdigit():
            # 'hunt this boss, then this loop' (written by hand while held — Dan, 2026-11-03: 'finish the hunt then
            # loop' across an update): the hunt starts once we're back in and regrouped (bosshunt.tick)
            s._hunt_resume = {"num": int(r["hunt"]), "back": mp, "t": time.time()}
            mon = s.world.monsters.get(int(r["hunt"])) or {}
            s.log(f"Restarted by the control folder — will hunt {mon.get('name', 'the boss')}"
                  + (f", then {mp.title}" if mp else "") + (f"; will invite {', '.join(party)}" if party else ""))
            if party:
                s._reinvite = party
            self._hold_for_leader(s)
            return self.resuming
        goto = tuple(r["goto"]) if isinstance(r.get("goto"), list) and len(r["goto"]) == 2 else None
        if goto and r.get("walking"):
            from types import SimpleNamespace
            s._drop_resume = {"path": SimpleNamespace(title=f"Go to {goto[0]}/{goto[1]}"), "loop": False,
                              "after": mp, "target": goto}
            s._drop_started = time.time()
            s.log(f"Restarted by the control folder — logging back in to carry on to {goto[0]}/{goto[1]}"
                  + (f", then {mp.title}" if mp else "") + (f"; will invite {', '.join(party)}" if party else ""))
            if party:
                s._reinvite = party
            self._hold_for_leader(s)
            return self.resuming
        if mp and r.get("walking"):
            s._drop_resume = {"path": mp, "loop": bool(r.get("loop")), "after": None, "target": None}
            s._drop_started = time.time()   # comes back in like a dropped line: carry on, re-invite
        if party:
            s._reinvite = party
        s.log("Restarted by the control folder" + (f" — logging back in to carry on with {mp.title}" if mp and
                                                     r.get("walking") else "") +
              (f"; will invite {', '.join(party)}" if party else ""))
        if mp and not r.get("walking") and r.get("stopped"):
            # stopped when the restart came (Revolution @stop'd us for its own restart, 2026-10-29: its @rego
            # afterwards found nothing to carry on with and the party sat idle) — @rego / Rego still works
            s.bot.resume = {"path": mp, "loop": bool(r.get("loop")), "after": None}
            s.log(f"Stopped before the restart — Rego (or @rego) carries on with {mp.title}")
        if r.get("died"):
            s.bot.dead_hold = float(r["died"])     # still dead-held after the restart: nothing walks till you say
            s.log("Died before the restart — nothing walks until you start it yourself")
        sg = r.get("stopped_goto")
        if isinstance(sg, list) and len(sg) == 2:
            sg = tuple(sg)
            s.bot.resume = {"path": None, "loop": False, "after": mp, "target": sg}
            s.bot.stop_note = "before the restart"
            s.log(f"Stopped before the restart on the way to {sg[0]}/{sg[1]} — Rego (or @rego) carries on")
        if r.get("walking") and not mp:
            s.log(f"Couldn't find the path '{r.get('title')}' to carry on with — logging in only")
        self._hold_for_leader(s)
        return self.resuming

    @staticmethod
    def _path_from_disk(s, want):
        """The loop we were on isn't in the path list (12-13: loaded while another character was still copying paths
        into the shared folder): read that one file from the folder and add it, rather than log in with no loop."""
        from .megamud_files import read_mp, resolve_path, find_mp_files
        try:
            f = next((f for f in find_mp_files(s.paths_dir) if os.path.basename(f).lower() == want), None)
            if not f:
                return None
            mp = read_mp(f)
            mp.filename = f
            if s.world.loaded:
                resolve_path(s.world, mp)
            s.paths.append(mp)
            s.log(f"The loop '{mp.title}' wasn't in the path list — read it from its file")
            return mp
        except Exception:
            return None

    @staticmethod
    def _hold_for_leader(s):
        """A follower doesn't walk off on its own after a restart: what it was walking waits until it's back in its
        leader's party (Dan, 2026-10-30: Miserable came back while Revolution was dead in the temple, couldn't get
        to him, and went off looping the Glades solo — 'he'll die again naked and solo'). Never back in → it stays
        put, and Rego carries on when you say."""
        rj = getattr(s, "_rejoin", None)
        dr = getattr(s, "_drop_resume", None)
        if rj and dr:
            rj["then"], s._drop_resume = dr, None
            s.log(f"Not carrying on with {dr['path'].title} until I'm back with {rj['leader']}")

    UPDATE_NOTICE = "{MudPilot update coming - this party restarts in about a minute, back in 2-3}"

    def _update_notice(self):
        """rollout.py's heads-up before it restarts a party (Dan, 2026-11-16: "if revo's at keys he knows it's gonna
        happen"). Telepaths each party member a fixed line — in braces like every bot answer, so no MudPilot treats
        it as a command — and shows it here too."""
        p = self._p("update-soon")
        if not os.path.exists(p):
            return
        self._drop(p)
        s = self.s
        me = (s.settings.my_name or "").lower()
        members = [n for n in (s.state.party or {}) if n and n.lower() != me]
        s.log("Update coming: this party restarts in about a minute" +
              (f" — told {', '.join(members)}" if members else ""))
        try:
            s.on_banner("MudPilot update coming — restarting in about a minute", "down")
        except Exception:
            pass
        if s.telnet.connected and getattr(s, "_entered", False):
            for m in members:
                s.send(f"/{m} {self.UPDATE_NOTICE}", from_bot=True)

    # ------------------------------------------------------------ per poll
    def _memsnap_requests(self, now):
        """memsnap*.request (12-21, Dan: "use one of my guys to capture what we need"): only the names mean anything;
        a request left over from before this start is dropped unread. One snapshot at a time, at most one per
        memsnap.MIN_GAP seconds."""
        from . import memsnap
        for name, what in (("memsnap-stop.request", "stop"), ("memsnap-trace.request", "trace"),
                           ("memsnap.request", "snap")):
            p = self._p(name)
            try:
                mt = os.path.getmtime(p)
            except OSError:
                continue
            self._drop(p)
            if mt < self.started - 5:
                continue
            if what == "stop":
                if memsnap.trace_stop():
                    self.s.log("Control folder: memory trace stopped")
            elif what == "trace":
                if memsnap.trace_start():
                    self.s.log(f"Control folder: memory trace started ({memsnap.TRACE_FRAMES} frame; stops by itself "
                               f"after {memsnap.TRACE_MAX_HOURS:g} h or on memsnap-stop.request)")
            elif self._memsnap is None and now - self._memsnap_at >= memsnap.MIN_GAP:
                self._memsnap_at = now
                self._memsnap = memsnap.steps(self.s, self.app)
        if memsnap.trace_tick():
            self.s.log("Control folder: memory trace stopped (ran its full time)")

    def _memsnap_step(self):
        t = time.perf_counter()
        try:
            out = next(self._memsnap)
            self._memsnap_long = max(getattr(self, "_memsnap_long", 0.0), time.perf_counter() - t)
        except StopIteration:
            out, self._memsnap = None, None
        except Exception as ex:
            self._memsnap = None
            self.s.log(f"Control folder: memory snapshot failed ({type(ex).__name__})")
            return
        if out is not None:
            self._memsnap = None
            out.setdefault("took_ms", {})["longest_step"] = round(self._memsnap_long * 1000)
            self._memsnap_long = 0.0
            self._write("memsnap.json", out)
            pm = (out.get("process") or {}).get("private_mb")
            self.s.log(f"Control folder: memory snapshot written ({out['took_ms'].get('work')} ms of work, longest "
                       f"pause {out['took_ms']['longest_step']} ms"
                       + (f", private {pm:.0f} MB" if pm else "") + ")")

    def tick(self):
        now = time.time()
        if self._memsnap is not None:
            self._memsnap_step()
        if now >= self._next_status:
            self._next_status = now + STATUS_SECS
            self.write_status()
        if now < self._next_check:
            return
        self._next_check = now + 2
        self._update_notice()
        try:
            self._memsnap_requests(now)
        except Exception as ex:
            self.s.log(f"Control folder: memory snapshot: {type(ex).__name__}")
        req = self._p("restart.request")
        try:
            mt = os.path.getmtime(req)
        except OSError:
            self._asked_at = 0.0
            return
        if mt < self.started - 5:
            self._drop(req)                 # left over from before this start
            return
        if self._for_someone_else(req):
            return                              # another MudPilot on this folder asked: it's theirs to take
        if not by_launcher():
            if not self._refused:
                self._refused = now
                self.s.log("Control folder asked for a restart, but this MudPilot wasn't opened by the launcher "
                           "(nothing would reopen it) — ignored. Open MudPilot from its shortcut to allow it.")
            self._drop(req)
            return
        if not self._asked_at:
            self._asked_at = now
            self._leader_stopped = None
            self.s.log("Control folder: restart asked for — stopping at a safe moment")
        st, bot = self.s.state, self.s.bot
        busy = st.in_combat or (getattr(bot, "in_deadly", None) and bot.in_deadly())
        if not busy and getattr(st, "need_refresh", False) and \
                now - (getattr(st, "combat_off_at", 0) or 0) < POST_FIGHT_LOOK_SECS:
            # (report 12-25, 0.8.312: an update closed the moment the first of three dark-elf soldiers died. *Combat
            #  Off* empties the room's monster list until the next look, so _hostile_here saw nobody and the relog came
            #  back in with two soldiers swinging.) Just out of a fight and not looked again yet: wait for the look
            busy = True
        if not busy and getattr(bot, "_planning", False) and now - self._asked_at < SAFE_WAIT_MAX:
            # (threads hunt 12-20) a Go to still being worked out on the planner's thread (Rego, back to the loop, a
            # comeback): nothing's walking yet, so resume.json would say 'not walking' and the next start stands there
            return
        if not busy and self._hostile_here(st, bot) and now - self._asked_at < SAFE_WAIT_MAX:
            # (report 12-13: an update closed out of combat with a hostile monster in the room — the relog walks
            #  back in next to it. Out of combat isn't a safe moment while something here would fight us)
            if self.ready_note():
                self.s.log("Control folder: restart waits till there's no hostile monster in the room")
            return
        if busy and now - self._asked_at < SAFE_WAIT_MAX:
            return
        try:
            hurry = bool(bot.hurrying())
        except Exception:
            hurry = False
        if hurry and now - self._asked_at < 600:
            # pyramid timer running: a restart forgets the timer and stands still for the re-plan — thrown out
            # (pyramid hunt 2026-11-30; 11-22 21:04 'Update coming' landed in 12/2005)
            if self.ready_note():
                self.s.log("Control folder: restart waits till the pyramid timer's done")
            return
        r = self.s.world.room(st.room) if st.room else None
        if getattr(self.s.settings, "pvp_realm", False) and r is not None and r.lair and bot.walking \
                and now - self._asked_at < SAFE_WAIT_MAX * 3:
            # (only while walking: standing still we'd never leave it — the wait just ran its 6 minutes)
            # PvP: don't log out in a regen room (Dan, 2026-10-30) — the loop walks on; close once it's out of one
            if self.ready_note():
                self.s.log("Control folder: restart waits till we're out of this lair room (PvP)")
            return
        behind = self._members_behind(st, now)
        if behind and now - self._asked_at < SAFE_WAIT_MAX:
            # (report 12-29: an update closed the moment the leader stepped into the next room, before its member
            #  followed — the member was left a room back with hostiles and the party broke up. Leading a party:
            #  close once everyone's walked in after us)
            if self.ready_note():
                self.s.log(f"Control folder: restart waits for {', '.join(behind)} to catch up")
            return
        ld = self._leader()
        if ld and self.s.telnet.connected and not getattr(self, "_leader_stopped", None):
            # following someone else's party: stop them, or they walk off and leave us behind while we restart
            # (@invite + @rego when we're back). Only now — asked first, the stopped leader kept us in a PvP lair
            # room and the lair wait above ran its full 6 minutes (Revolution, 2026-10-30)
            self.s.send(f"/{ld} @stop", from_bot=True)
            self.s.log(f"Restart: asked {ld} to @stop until I'm back")
            self._leader_stopped = ld
            return                              # close on the next check (2 s): let the telepath go out first
        self._drop(req)
        self.write_resume()
        try:
            from .notify import quiet_for
            quiet_for()                     # (Dan, 12-13: no ntfy for the disconnect / reconnect of an update)
        except Exception:
            pass
        self.s.log("Control folder: closing for a restart")
        if self.on_restart:
            self.on_restart()

    MEMBER_CATCHUP_SECS = 20       # a sneaking member walks in with no line: don't wait on them longer than this

    def _members_behind(self, st, now) -> list:
        """Party members who haven't walked into this room since we did (we lead: we follow nobody)."""
        if self._leader():
            return []
        x = getattr(self.s.bot, "x", None)
        if x is not None and getattr(x, "_following", None):
            return []
        me = (getattr(self.s.settings, "my_name", "") or "").split()[0].lower() if \
            getattr(self.s.settings, "my_name", "") else ""
        names = [n.split()[0] for n in (st.party or {}) if n and n.split()[0].lower() != me]
        mv = getattr(st, "moved_at", None)
        if not names or not mv or now - mv[1] > self.MEMBER_CATCHUP_SECS:
            return []
        here = " ".join(p.lower() for p in ((st.view.players if st.view else None) or []))
        moves = getattr(st, "member_moves", None) or {}
        out = []
        for n in names:
            m = moves.get(n.lower())
            if m and m[1] == "in" and m[0] >= mv[1]:
                continue
            if n.lower() in here and not (m and m[1] == "out" and m[0] >= mv[1]):
                continue
            out.append(n)
        return out

    @staticmethod
    def _hostile_here(st, bot) -> bool:
        """A monster we'd fight (bot.hostile) is in the room — not one that can't be killed."""
        try:
            mons = (st.view.monsters if st.view else None) or []
            unk = getattr(bot, "_unkillable", None)
            return any(rec and bot.hostile(rec) and not (unk and unk(rec)) for _sh, rec in mons)
        except Exception:
            return False

    @staticmethod
    def _for_someone_else(req) -> bool:
        """Asked for by another MudPilot that's still running (request_text's pid line). Requests from the desktop
        (minipc.py, rollout) carry no pid and are for whoever runs here, as before."""
        try:
            with open(req, encoding="utf-8", errors="replace") as f:
                txt = f.read(400)
        except OSError:
            return False
        pid = next((ln[4:].strip() for ln in txt.splitlines() if ln.startswith("pid=")), "")
        if not pid.isdigit() or int(pid) == os.getpid():
            return False
        try:
            from .launcher import _pid_alive
            return bool(_pid_alive(int(pid)))
        except Exception:
            return False

    def restart_for_update(self, ver) -> bool:
        """The Update button's 'Restart now': this folder's own safe restart, the one @update uses — it waits out a
        fight, @stops the leader we follow and writes resume.json, so MudPilot logs back in and carries on as the box
        says. (Hunt 12-06: the button closed straight away with no resume.json — Miserable PVE and Buddy (no
        auto-connect) sat offline 2-11 min after each update on 12-04/05 until Dan clicked Connect.)"""
        try:
            with open(self._p("restart.request"), "w") as f:
                f.write(request_text("Update button"))
        except OSError:
            return False
        self.s.log(f"Updating to MudPilot {ver} — restarting at a safe moment")
        return True

    def ready_note(self) -> bool:
        """Say the PvP lair wait once a minute, not every check."""
        now = time.time()
        if now - getattr(self, "_lair_note_at", 0) > 60:
            self._lair_note_at = now
            return True
        return False

    def _leader(self):
        """The party leader we follow, if it isn't us."""
        b = self.s.bot
        if getattr(b, "walking", False) and getattr(b, "loop", False) and getattr(b, "path", None) is not None:
            # walking a loop of our own: we follow nobody, whoever's party we're still in. Dan, 2026-11-13: Miserable
            # PVE, still in Evolution's party from a relog, looped Tidepool alone — its restart @stopped Evolution's
            # whole party and then walked off to Rotting Glade to rejoin them
            return None
        x = getattr(b, "x", None)
        ld = getattr(x, "_following", None) if x else None
        rj = getattr(self.s, "_rejoin", None)
        if not ld and rj:
            ld = rj.get("leader")             # still on our way back to them: a restart carries that on (2026-10-30)
        if not ld and x is not None and getattr(x, "_followed", None) and (
                time.time() - float(getattr(x, "_followed_t", 0) or 0) < 300):
            # following them up to a few minutes ago: the leader logged off just before our own restart (a rollout
            # closes the party one by one) and the game cleared 'following'. Dan, 2026-11-16: Buddy came back
            # thinking he led, invited everyone, and Evolution's party re-formed under him without its loop
            ld = x._followed
        if not ld:
            # we @stopped them for this restart and they logged off first (a rollout closes every follower): they're
            # still who we rejoin (Buddy, 2026-11-02, came back with no leader and got left)
            ld = getattr(self, "_leader_stopped", None)
        me = (self.s.settings.my_name or "").lower()
        return ld if ld and ld.lower() != me and ld.isalpha() else None

    def _drop(self, f):
        # a file the desktop just made over the network can be locked for a moment: try again, don't just shrug
        # (Evolution, 2026-11-03: the request outlived the close, and the rollout waited 7 minutes for him)
        for i in range(8):
            try:
                os.remove(f)
                return
            except FileNotFoundError:
                return
            except OSError:
                time.sleep(0.25)
        try:
            os.remove(f)
        except OSError as ex:
            self.s.log(f"Control folder: couldn't remove {os.path.basename(f)} ({ex})")

    # ------------------------------------------------------------ files
    def write_resume(self):
        s, bot = self.s, self.s.bot
        # (soak 12-06: on the comeback's Go to a member's room the loop lives in comeback.fetch['back'] — the restart
        #  carried on to their room and stood there, loop forgotten. Carry on with what the fetch was for instead;
        #  the regroup after the restart re-invites them)
        cbb = (getattr(getattr(s, "comeback", None), "fetch", None) or {}).get("back")
        if not (cbb and bot.walking and bot.path and bot.path.title.startswith("Go to ")):
            cbb = None
        mp = bot.path if bot.walking and bot.path and not bot.path.title.startswith("Go to ") else None
        if cbb and cbb[0] != "goto":
            if getattr(cbb[0], "filename", ""):
                mp = cbb[0]
            else:
                cbb = None                      # (a loop with no file can't be found again: as before)
        if mp is None and bot.walking and bot.after_goto is not None:
            mp = bot.after_goto                 # on the way to the loop: carry on to it
        if mp is None:
            r = getattr(bot, "resume", None) or getattr(s, "_drop_resume", None)
            mp = (r or {}).get("path") if (r or {}).get("path") and not r["path"].title.startswith("Go to ") else None
            # (0.8.201, bug hunt: a restart while the line was down — outage, mid-reconnect — found walking False
            #  (the drop clears it) and forgot the loop; what the drop kept to carry on with is still walking)
            walking = bool(mp and not getattr(bot, "resume", None) and getattr(s, "_drop_resume", None))
        else:
            walking = True
        try:
            s.remember_party()
        except Exception:
            pass
        # a Go to (or the errand fetching a key for one) carries on to where you were going — the errand starts
        # again by itself when the Go to finds the key still missing
        goto, after = None, None
        er = getattr(getattr(bot, "errands", None), "active", None)
        er_mp = ((er or {}).get("then") or (None, None))[0] if er and not er.get("target") else None
        if not (getattr(er_mp, "filename", "") and not str(getattr(er_mp, "title", "")).startswith("Go to ")):
            er_mp = None
        if er and er.get("target"):
            goto, after = er["target"], er.get("after")
        elif er_mp is not None:
            # (p:errands, 2026-11-29: an errand for a plain path — a loop that needs a raft — was lost by a restart:
            #  it carried on to the item room's Go to and stood there. The path again instead; it finds the item
            #  still missing and the errand starts over)
            mp, walking = er_mp, True
        elif cbb:
            if cbb[0] == "goto":
                goto, after = cbb[1], (cbb[2] if len(cbb) > 2 else None)
        elif bot.walking and bot.path and bot.path.title.startswith("Go to ") and getattr(bot, "_goto_target", None):
            goto, after = bot._goto_target, bot.after_goto
        elif not bot.walking and not getattr(bot, "resume", None) and (getattr(s, "_drop_resume", None) or {}).get("target"):
            goto, after = s._drop_resume["target"], s._drop_resume.get("after")   # (0.8.201, bug hunt: as above)
        stopped_goto = None
        rs = getattr(bot, "resume", None) or {}
        if not goto and not bot.walking and rs.get("target"):
            # stopped on a Go to (a follower's @stop before its own restart): keep it for Rego / @rego.
            # Revolution, 2026-10-30: stopped on the way to the Bank of Godfrey, restarted, and sat 'Idle'
            stopped_goto = rs["target"]
            mp = rs.get("after") if getattr(rs.get("after"), "filename", "") else None
        if goto:
            walking = True
            mp = after if after is not None and getattr(after, "filename", "") else None
        # (0.8.201, bug hunt: down and waiting to reconnect by itself counts as connected — the next start gets back
        #  in instead of sitting offline unless auto_connect happened to be on)
        on = bool(s.telnet.connected) or bool(getattr(s, "_want_connected", False) and s.settings.auto_reconnect)
        r = {"t": time.time(), "version": __version__, "connected": on,
             "walking": walking, "loop": bool(mp and (bot.loop if bot.path is mp else mp.is_loop)),
             "title": mp.title if mp else None, "path_file": os.path.basename(mp.filename) if mp else None,
             "goto": list(goto) if goto else None,
             "stopped_goto": list(stopped_goto) if stopped_goto else None,
             # (12-14: a 13:33 death was carried through every restart after — only one that's still fresh)
             "died": (getattr(bot, "dead_hold", 0) or 0) if time.time() - (getattr(bot, "dead_hold", 0) or 0) < 3600
             else 0,
             "party": list(getattr(s, "_reinvite", None) or []),
             # walking a loop of our own (or a Go to on the way to one) means we're not following anybody, whatever
             # party we were in last — a follower's walking is its leader's. Dan, 2026-11-10: Buddy left
             # Evolution's party to loop Crimson Fort on his own; after a restart he stood there waiting for an
             # invite from Evolution
             "follow": None if walking and mp is not None and not getattr(s, "_rejoin", None) else self._leader(),
             # stopped (a follower's @stop before its own restart): kept so their @rego still carries on with it
             "stopped": bool(not walking and mp and getattr(bot, "resume", None))}
        # (0.8.201, bug hunt: a hang-up lived only in memory — a restart inside the stay-offline time logged straight
        #  back into the room it had just fled. -1 = stay off until you connect yourself; older files lack these keys)
        hu = float(getattr(getattr(s, "safety", None), "hung_up_until", 0) or 0)
        r["hung_up_until"] = -1 if hu == float("inf") else (hu if hu > time.time() else 0)
        r["hold_realm"] = bool(getattr(s, "hold_realm", False))
        # (0.8.227.117, live 12-12: a restart in the Catacombs — 141 rooms named alike, no 'pro' on that board — came
        #  back not knowing which one it was in, and the Go to to the necromancer said "current room unknown". We log
        #  back in to the same room, so the next start trusts it if the room it's shown matches)
        try:
            rm = getattr(getattr(s, "state", None), "room", None)
            r["moving"] = False
            if rm and any(e and e[0] == "move" for e in (getattr(s.state, "pending", None) or ())):
                # (hunt 12-20 loops: closed a second after a step went out, before the room came back — PVE 12-19
                #  15:00, 'n' from 13/442 landed in 13/441, a look-alike, and the next start trusted 13/442)
                rm = None
                r["moving"] = True              # (and not the saved last room either — load_resume)
            r["room"] = [int(rm[0]), int(rm[1])] if rm else None
        except (TypeError, ValueError, IndexError):
            r["room"] = None
        # the loop's step too (hunt 12-20 loops): start_path picks the copy of this room nearest it, as after a
        # comeback / Stop / dropped line (loop_walker 12-06) — a restart at Tidepool's 13/420 (steps 64 and 75) took
        # the copy nearest step 1 and skipped the 10-step spur in between
        try:
            ls_ = getattr(bot, "_loop_spot", None)
            stp_ = bot.idx if (mp is not None and bot.walking and bot.path is mp) else \
                (ls_[1] if (mp is not None and ls_ and ls_[0] is mp) else None)
            r["step"] = int(stp_) if stp_ is not None else None
        except (TypeError, ValueError, IndexError, AttributeError):
            r["step"] = None
        self._write("resume.json", r)

    def write_status(self):
        s = self.s
        st, bot = s.state, s.bot
        try:
            rate = s.stats.exp_rate()
        except Exception:
            rate = None
        d = {"t": time.time(), "version": __version__, "by_launcher": by_launcher(),
             "connected": bool(s.telnet.connected), "in_game": bool(getattr(s, "_entered", False)),
             "walking": bool(bot.walking), "path": bot.path.title if bot.path else None,
             "status": str(getattr(bot, "status", ""))[:160], "room": list(st.room) if st.room else None,
             "hp_pct": round(st.hp_pct()) if st.max_hp else None,
             "ma_pct": round(st.ma_pct()) if st.max_ma else None,
             "in_combat": bool(st.in_combat), "exp_hr": round(rate) if rate else None,
             "hands_off": bool(getattr(s.settings, "hands_off", False)),
             # which settings profile is running: the next start opens this one even if app.json says otherwise
             # (Dan, 2026-11-13: after Revolution's PC lost power, PVEREV came up on a two-week-old profile)
             "profile": getattr(s.settings, "profile", None)}
        d.update(self._overview_fields())
        try:
            d["follows"] = self._leader()      # (0.8.204: rollout.py closes followers before the in-game leader)
        except Exception:
            d["follows"] = None
        try:
            from .tpshare import my_realm
            d["realm"] = my_realm(s.settings)  # (12-24: tpshare — which characters share a realm; hashed)
        except Exception:
            pass
        self._write("status.json", d)
        if getattr(s.settings, "status_broadcast", False):
            try:                            # (0.8.201) optional LAN packet for the All characters window; off by default
                from . import overview
                overview.send_status(d, int(getattr(s.settings, "status_broadcast_port", 0) or overview.UDP_PORT))
            except Exception:
                pass

    def _overview_fields(self) -> dict:
        """(0.8.201) What the All characters window (overview.py) shows besides the above: who, where, level. Never a
        password, chat or screen text — just names and numbers the window prints. Anything that fails is left out."""
        s = self.s
        st, bot, cfg = s.state, s.bot, s.settings
        out = {}
        try:
            r = s.world.room(st.room) if st.room else None
            hu = float(getattr(getattr(s, "safety", None), "hung_up_until", 0) or 0)
            out.update({
                "name": cfg.my_name or "", "board": cfg.board or "", "pvp_realm": bool(getattr(cfg, "pvp_realm", False)),
                "level": int(st.level or cfg.char_level or 0),
                "cls": str(getattr(st, "char_class", "") or cfg.char_class or "")[:20],
                "room_name": (r.name if r else "")[:80],
                "hp": st.hp, "max_hp": st.max_hp, "ma": st.ma, "max_ma": st.max_ma,
                "loop": bool(getattr(bot, "loop", False)),
                "hung_up": hu > time.time(), "dead": bool(getattr(bot, "dead_hold", 0)),
                "status_every": STATUS_SECS})
        except Exception:
            pass
        try:                                  # (Dan 12-21) exp to the next level + how long, same numbers as @exp
            st_ = s.state
            if st_.level and getattr(st_, "exp_line_at", 0):
                _, can, to, need, rate = s.remote.level_numbers()
                if can:
                    out["can_train"] = int(can)
                if need is not None and need > 0:
                    out["exp_need"], out["exp_to"] = int(need), int(to)
                    if rate > 0:
                        out["lvl_secs"] = int(need / rate * 3600)
        except Exception:
            pass
        return out

    def _write(self, name, data):
        tmp = self._p(name + ".tmp")
        try:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=1)
            os.replace(tmp, self._p(name))
        except OSError:
            pass
