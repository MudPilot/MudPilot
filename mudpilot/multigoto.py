"""Multi Go to: a list of stops walked one after another, with commands to type at each stop.

Dan, 2026-12-13: "tell mudpilot to goto necromancer, then tell it to goto morukai where i can pre load a command to
type once there... Then send it to lake of fire." / "find a buncha shit in the search and check them for multi goto,
then arrange them however i want too and click each step to add commands to it." / "what about stuff that can fail
and may need retried like perusing red book."

A stop: {"room": [map, num], "name": "Morukai", "outside": False, "cmds": [{"cmd": "ask morukai information",
"wait": "basalt key", "tries": 3}]}. 'outside' stops next door (Goto's '↳ outside <boss>'s room').

Each stop: an ordinary Go to (planned off the window's thread like yours), then — once there, out of combat — each
command in turn. A command with 'wait for' text is sent again until a line with that text shows up (about 8 s each
time), up to its tries; if it never does the trip stops and says so. Commands without one go 2 s apart.
The list is kept per board (multigoto.json) so it's still there next time."""
from __future__ import annotations

import json
import os
import time

from . import config

WAIT_SECS = 8.0         # how long a command waits for its 'wait for' text before it's sent again
GAP_SECS = 2.0          # between commands that don't wait for anything
SETTLE_SECS = 2.5       # out of combat this long after arriving before the first command
STALL_SECS = 45.0       # not walking, not planning, not where we were going: the leg failed
START_GRACE = 12.0      # a Go to may read the pack / ask the party first: not 'stalled' straight away


def _key(room):
    return tuple(room) if room else None


class MultiGoto:
    def __init__(self, s):
        self.s = s
        self.stops: list[dict] = []
        self.run: dict | None = None        # {"i", "phase", "t", ...} while a trip runs
        self.on_change = None               # the window's refresh (status line / list highlight)
        self._loaded_board = None
        self.repeat = False                 # start again from the first stop when the last one's done (Dan, 12-13)
        self.name = ""                      # the saved list this came from ('Feather quest'), if any
        self.back_loop = False              # back to the loop you were on when it started (Dan, 12-13: "send it back to
                                            # looping tidepool when its done")

    # ------------------------------------------------------------ the list (kept per board)
    def _file(self):
        return os.path.join(config.board_dir(self.s.settings.board), "multigoto.json")

    def load(self):
        board = self.s.settings.board
        if self._loaded_board == board:
            return self.stops
        self._loaded_board = board
        try:
            with open(self._file(), "r", encoding="utf-8") as f:
                d = json.load(f)
            self.stops = [self._clean(x) for x in d.get("stops", []) if isinstance(x, dict) and x.get("room")]
            self.repeat = bool(d.get("repeat"))
            self.back_loop = bool(d.get("back_loop"))
            self.name = str(d.get("name") or "")
        except (OSError, ValueError, AttributeError, TypeError):   # (wrong-shaped file — bug hunt 12-20)
            self.stops = []
        return self.stops

    def save(self):
        try:
            p = self._file()
            os.makedirs(os.path.dirname(p), exist_ok=True)
            tmp = p + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"stops": self.stops, "repeat": bool(self.repeat), "back_loop": bool(self.back_loop),
                           "name": getattr(self, "name", "")}, f,
                          indent=1)
            os.replace(tmp, p)
        except OSError as e:
            self.s.log(f"Multi Go to: couldn't save the list ({e})")

    # ------------------------------------------------------------ saved lists ('quest scripts', Dan 12-13)
    def _dir(self):
        return os.path.join(config.board_dir(self.s.settings.board), "multigoto")

    @staticmethod
    def _safe(name):
        import re
        n = re.sub(r"[^\w .()'&+-]+", "", (name or "")).strip(" .")[:60]
        return n

    def saved(self) -> list:
        """Names of the saved lists on this board, A-Z."""
        try:
            return sorted((f[:-5] for f in os.listdir(self._dir()) if f.lower().endswith(".json")), key=str.lower)
        except OSError:
            return []

    def save_as(self, name) -> str:
        """Save the list as `name`. Returns the name used ('' if the name's no good)."""
        n = self._safe(name)
        if not n:
            return ""
        try:
            os.makedirs(self._dir(), exist_ok=True)
            p = os.path.join(self._dir(), n + ".json")
            tmp = p + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"name": n, "stops": self.stops, "repeat": bool(self.repeat),
                           "back_loop": bool(self.back_loop)}, f, indent=1)
            os.replace(tmp, p)
        except OSError as e:
            self.s.log(f"Multi Go to: couldn't save '{n}' ({e})")
            return ""
        self.name = n
        self.save()
        self.s.log(f"Multi Go to: saved as '{n}' ({len(self.stops)} stops)")
        return n

    def open_saved(self, name) -> bool:
        """Load a saved list as the current one (not while a trip runs)."""
        if self.run:
            return False
        n = self._safe(name)
        try:
            with open(os.path.join(self._dir(), n + ".json"), "r", encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            return False
        if not isinstance(d, dict) or not isinstance(d.get("stops", []), list):
            return False                          # (wrong-shaped file — bug hunt 12-20)
        self.stops = [self._clean(x) for x in d.get("stops", []) if isinstance(x, dict) and x.get("room")]
        self.repeat = bool(d.get("repeat"))
        self.back_loop = bool(d.get("back_loop"))
        self.name = n
        self.save()
        self._changed()
        self.s.log(f"Multi Go to: opened '{n}' ({len(self.stops)} stops)")
        return True

    def delete_saved(self, name) -> bool:
        n = self._safe(name)
        try:
            os.remove(os.path.join(self._dir(), n + ".json"))
        except OSError:
            return False
        if getattr(self, "name", "") == n:
            self.name = ""
            self.save()
        return True

    @staticmethod
    def _clean(x):
        cmds = []
        for c in x.get("cmds") or []:
            if isinstance(c, str):
                c = {"cmd": c}
            cmd = str(c.get("cmd") or "").strip()
            if cmd:
                try:
                    tries = max(1, min(20, int(c.get("tries") or 1)))
                except (TypeError, ValueError):
                    tries = 1
                cmds.append({"cmd": cmd, "wait": str(c.get("wait") or "").strip(), "tries": tries})
        room = [int(x["room"][0]), int(x["room"][1])]
        return {"room": room, "name": str(x.get("name") or f"{room[0]}/{room[1]}"),
                "outside": bool(x.get("outside")), "cmds": cmds}

    def add(self, room, name="", outside=False):
        self.load()
        st = self._clean({"room": room, "name": name, "outside": outside})
        self.stops.append(st)
        self.save()
        self._changed()
        return st

    def set_stops(self, stops):
        self.stops = [self._clean(x) for x in stops]
        self.save()
        self._changed()

    # ------------------------------------------------------------ running
    def running(self) -> bool:
        return self.run is not None

    def start(self, first=0) -> str:
        """Walk the list from stop `first`. Returns '' or why it can't."""
        self.load()
        if not self.stops:
            return "the Multi Go to list is empty"
        if self.run:
            return "a Multi Go to is already running"
        if not self.s.telnet.connected:
            return "not connected"
        first = max(0, min(first, len(self.stops) - 1))
        self.run = {"i": first, "phase": "go", "t": time.time(), "lap": 1, "back": self._loop_now()}
        names = " → ".join(x["name"] for x in self.stops[first:])
        self.s.log(f"Multi Go to: {names}")
        self._changed()
        return ""

    def _loop_now(self):
        """The loop to go back to: the one running now, else the last one you ran."""
        b = self.s.bot
        if getattr(b, "walking", False) and getattr(b, "loop", False) and getattr(b, "path", None) is not None:
            return b.path
        if getattr(b, "last_loop", False) and getattr(b, "last_path", None) is not None:
            return b.last_path
        return None

    def _back_to_loop(self, mp):
        s, b = self.s, self.s.bot
        s.log(f"Multi Go to: done — back to {mp.title}")
        here = s.state.room
        if here and getattr(mp, "resolved", False) and mp.steps and mp.steps[0].room and \
                not any(x.room == here for x in mp.steps):
            b.goto_bg(mp.steps[0].room, then=mp, done=lambda ok: ok or b.start_path(mp, loop=True, checked=True))
        else:
            b.start_path(mp, loop=True, checked=True)

    def cancel(self, why="Stopped"):
        if not self.run:
            return
        i = self.run["i"]
        self.run = None
        self.s.log(f"Multi Go to stopped at stop {i + 1} of {len(self.stops)}: {why}")
        self._changed()

    def _fail(self, why):
        stop = self.stops[self.run["i"]] if self.run and self.run["i"] < len(self.stops) else None
        name = stop["name"] if stop else "?"
        self.cancel(why)
        msg = f"Multi Go to stopped at '{name}': {why}"
        self.s.bot.status = msg
        try:
            self.s.on_alert(msg)
        except Exception:
            pass

    def note_stop(self, why):
        """Bot.stop: your Stop (or a hang-up, death, Hands off) ends the trip too."""
        if self.run and self.run.get("phase") != "planning" and not self.run.get("starting"):
            if why.startswith("Stopped by you") or "died" in why.lower() or "hung up" in why.lower():
                self.cancel(why)

    def status_text(self) -> str:
        r = self.run
        if not r:
            return ""
        n = len(self.stops)
        stop = self.stops[r["i"]] if r["i"] < n else None
        if not stop:
            return ""
        what = {"go": "going to", "planning": "working out the way to", "walking": "walking to",
                "settle": "at", "cmds": "at"}.get(r["phase"], "at")
        lap = f" (round {r.get('lap', 1)})" if self.repeat else ""
        return f"Multi Go to {r['i'] + 1}/{n}{lap}: {what} {stop['name']}"

    def _changed(self):
        cb = self.on_change
        if cb:
            try:
                cb()
            except Exception:
                pass

    def _target(self, stop):
        """The room this stop ends in ('outside': the room next door on the way in)."""
        room = _key(stop["room"])
        if stop.get("outside"):
            out = self.s.bot.outside_of(room)
            return _key(out) if out else None
        return room

    # ------------------------------------------------------------ per tick
    def tick(self):
        r = self.run
        if not r:
            return
        s, b, st = self.s, self.s.bot, self.s.state
        now = time.time()
        if r["i"] >= len(self.stops) and self.repeat and self.stops:
            r.update(i=0, phase="go", t=now, target=None, lap=r.get("lap", 1) + 1)
            s.log(f"Multi Go to: every stop done — round {r['lap']}, starting again from {self.stops[0]['name']}")
            self._changed()
            return
        if r["i"] >= len(self.stops):
            back = r.get("back") if self.back_loop else None
            self.run = None
            self._changed()
            if back is not None:
                try:
                    s.on_alert(f"Multi Go to done — back to {back.title}")
                except Exception:
                    pass
                return self._back_to_loop(back)
            s.log("Multi Go to: done — every stop visited")
            b.status = "Multi Go to done"
            try:
                s.on_alert("Multi Go to done")
            except Exception:
                pass
            self._changed()
            return
        stop = self.stops[r["i"]]
        ph = r["phase"]
        if ph == "go":
            if getattr(b, "_planning", False) or st.in_combat:
                return
            tgt = self._target(stop)
            if tgt is None:
                return self._fail(f"no way into {stop['room'][0]}/{stop['room'][1]} found")
            r["target"] = tgt
            if st.room and _key(st.room) == tgt:
                s.log(f"Multi Go to: already at {stop['name']}")
                return self._arrived(now)
            r.update(phase="planning", t=now)
            self._changed()
            room = _key(stop["room"])

            def fn(ask, room=room, outside=stop.get("outside")):
                return b.goto_outside(room, ask=ask) if outside else b.goto(room, ask=ask)

            def done(ok, err, i=r["i"]):
                rr = self.run
                if not rr or rr["i"] != i:
                    return
                if err is not None:
                    return self._fail(f"error planning the route ({err})")
                if not ok:
                    if st.room and _key(st.room) == rr.get("target"):
                        return self._arrived(time.time())
                    why = getattr(b, "no_route_msg", "") or "no route from here"
                    return self._fail(why)
                rr.update(phase="walking", t=time.time(), idle=None)
                self._changed()
            from . import bgplan
            bgplan.plan(s, fn, done, after=getattr(s, "tk_after", None))
            return
        if ph == "planning":
            return
        if ph == "walking":
            if st.room and _key(st.room) == r.get("target") and not b.walking:
                return self._arrived(now)
            busy = (b.walking or getattr(b, "_planning", False) or st.in_combat
                    or getattr(b, "_pending_goto", None) or getattr(b, "_pending_abil", None)
                    or (getattr(b, "errands", None) is not None and (b.errands.active or b.errands.asking))
                    or (getattr(s, "comeback", None) is not None and getattr(s.comeback, "fetch", None)))
            if busy or now - r["t"] < START_GRACE:
                r["idle"] = None
                return
            r["idle"] = r.get("idle") or now
            if now - r["idle"] > STALL_SECS:
                return self._fail(f"the Go to stopped short ({(b.status or 'not walking')[:80]})")
            return
        if ph == "settle":
            if st.in_combat or b.walking:
                r["t"] = now
                return
            if now - r["t"] >= SETTLE_SECS:
                r.update(phase="cmds", c=0, sent=None, tries=0)
            return
        if ph == "cmds":
            if st.in_combat:
                return                              # fight first, then carry on with the commands
            cmds = stop["cmds"]
            c = r["c"]
            if c >= len(cmds):
                return self._next(now)
            cmd = cmds[c]
            if r["sent"] is None:
                return self._send(cmd, now)
            if r.get("seen"):
                s.log(f"Multi Go to: '{cmd['cmd']}' worked (saw '{cmd['wait']}')")
                r.update(c=c + 1, sent=None, tries=0, seen=False)
                return
            if not cmd["wait"]:
                if now - r["sent"] >= GAP_SECS:
                    r.update(c=c + 1, sent=None, tries=0)
                return
            if now - r["sent"] >= WAIT_SECS:
                if r["tries"] >= cmd["tries"]:
                    return self._fail(f"'{cmd['cmd']}' never got '{cmd['wait']}' ({cmd['tries']} tries)")
                s.log(f"Multi Go to: no '{cmd['wait']}' yet — '{cmd['cmd']}' again "
                      f"(try {r['tries'] + 1} of {cmd['tries']})")
                self._send(cmd, now)

    def _send(self, cmd, now):
        r = self.run
        r["sent"], r["seen"] = now, False
        r["tries"] = r.get("tries", 0) + 1
        self.s.send(cmd["cmd"], from_bot=True)

    def _arrived(self, now):
        r = self.run
        stop = self.stops[r["i"]]
        self.s.log(f"Multi Go to: at {stop['name']} (stop {r['i'] + 1} of {len(self.stops)})"
                   + (f" — {len(stop['cmds'])} command(s) to type" if stop["cmds"] else ""))
        r.update(phase="settle", t=now)
        self._changed()

    def _next(self, now):
        r = self.run
        r.update(i=r["i"] + 1, phase="go", t=now, target=None)
        self._changed()

    # ------------------------------------------------------------ what the game says
    def feed_line(self, text):
        r = self.run
        if not r or r.get("phase") != "cmds" or r.get("sent") is None:
            return
        stop = self.stops[r["i"]] if r["i"] < len(self.stops) else None
        if not stop or r["c"] >= len(stop["cmds"]):
            return
        cm = stop["cmds"][r["c"]]
        w, low = cm["wait"], (text or "").strip().lower()
        if low.endswith(cm["cmd"].lower()):
            return                               # our own command echoed back ('peruse red book', wait 'red book')
        if w and w.lower() in low:
            r["seen"] = True
