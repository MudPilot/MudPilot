"""Find a monster: search the rooms round its home for a monster that's been dragged off, looking into every room
before stepping in, and stop OUTSIDE the room it's in — no fight — until you're at the keys (Dan, 12-21: the master
assassin that doesn't drop the black star key "got drug to an unknown room. I'd like a loop of that area to find, I'd
like mudpilot to look before it goes into each room and stop when it's found… a find monster feature that doesn't
actually go in and engage but will locate it and sit outside until I'm at keys paying attention").

How it goes:
  • the area: every room within `radius` steps (default 12) of the monster's home room (the nearest home when two
    monsters share the name), or of the room you name with 'at 7/1283';
  • into the area one step at a time; standing in a room, it looks ('l <dir>') into each neighbour in the area it
    hasn't seen yet; then steps — only ever into a room it has already looked into and found clear — towards the
    nearest seen room with neighbours still unseen;
  • a room it can't look into (no plain direction, a shut door, dark) is walked into only after every other room has
    been seen;
  • found (in a room we looked into, or it walked in on us): stop, don't step in, alert (window, phone/Discord,
    party), and keep sitting there. The monster is left alone the whole time (unless it attacks first);
  • not found anywhere: stops and says how many rooms it searched.
Your Stop, Hands off, a hang-up or a death ends it, like Camp lairs.
"""
from __future__ import annotations

import re
import time

from .loopbuild import bfs

RADIUS = 12
MAX_ROOMS = 400
PEEK_WAIT = 4.0          # no answer to a look by then: that room counts as one we can't look into
STEP_CHECK = 4.0         # a step we asked for that isn't walking (and isn't there) after this long has stopped
DIRS = {"N", "S", "E", "W", "NE", "NW", "SE", "SW", "U", "D"}
LOOK_WORD = {"N": "n", "S": "s", "E": "e", "W": "w", "NE": "ne", "NW": "nw", "SE": "se", "SW": "sw", "U": "u", "D": "d"}
DIR_NAME = {"N": "north", "S": "south", "E": "east", "W": "west", "NE": "northeast", "NW": "northwest",
            "SE": "southeast", "SW": "southwest", "U": "up", "D": "down"}
STOP_WORDS = ("Stopped by", "Paused: you moved", "Hung up", "Hands off", "Stopped: character died", "Disconnected")


class MonsterFind:
    def __init__(self, session):
        self.s = session
        self.run = None          # {"name", "nums", "center", "area", "seen", "blind", "peek", "step", "t0", ...}
        self.found = None        # {"name", "room", "dir", "from", "t"} — kept after the search ends, for @find
        try:
            session.state.on_peek.append(self._on_peek)
        except Exception:
            pass

    # ------------------------------------------------------------ start / stop
    def _resolve(self, q):
        w = self.s.world
        q = (q or "").strip().lower()
        if not q:
            return None, []
        mons = [m for m in (w.monsters or {}).values() if m.get("name")]
        hit = [m for m in mons if m["name"].lower() == q] or [m for m in mons if q in m["name"].lower()]
        names = sorted({m["name"].lower() for m in hit})
        if not hit:
            return None, []
        if len(names) > 1 and q not in names:
            return None, names
        name = q if q in names else names[0]
        return name, [m for m in hit if m["name"].lower() == name]

    def start(self, text, by="you", num=None) -> str:
        """'master assassin' / 'master assassin 15' (radius) / 'master assassin at 7/1283 20'. `num`: that one monster
        only (Bosses tab / Goto — two master assassins share the name, 12-22)."""
        st, w, b = self.s.state, self.s.world, self.s.bot
        t = (text or "").strip()
        center = None
        m = re.search(r"\bat\s+(\d+)\s*/\s*(\d+)", t)
        if m:
            center = (int(m.group(1)), int(m.group(2)))
            t = (t[:m.start()] + t[m.end():]).strip()
        radius = RADIUS
        m = re.search(r"\s(\d{1,3})\s*$", " " + t)
        if m:
            radius = max(1, min(40, int(m.group(1))))
            t = t[:len(t) - len(m.group(0)) + 1].strip()
        name, recs = self._resolve(t)
        if num is not None and name:
            recs = [m_ for m_ in recs if m_.get("num") == num] or recs
        if not name:
            return ("which one? " + ", ".join(recs[:5])) if recs else f"no monster called '{t}'"
        here = st.room
        if not here:
            return "I don't know where I am yet - try again in a moment"
        if center is None:
            homes = [tuple(r) for m_ in recs for r in (m_.get("spawn_rooms") or [])]
            if homes:
                d = bfs(w, here, 400)
                center = min(homes, key=lambda r: d.get(r, 10 ** 6))
            else:
                center = tuple(here)
        if center not in w.rooms:
            return f"room {center[0]}/{center[1]} isn't on the map"
        dist = bfs(w, center, radius)
        area = set(sorted(dist, key=dist.get)[:MAX_ROOMS])
        if b.walking:
            b.stop("Stopped: searching for " + name)
        self.found = None
        self.run = {"name": name, "nums": {m_["num"] for m_ in recs}, "center": center, "radius": radius,
                    "area": area, "seen": set(), "blind": set(), "peek": None, "step": None, "t0": time.time(),
                    "by": by, "said": {}}
        cn = self._name(center)
        self.s.log(f"Find {name}: searching {len(area)} rooms within {radius} steps of {cn} — looking into each room "
                   f"before going in, stopping outside it (started by {by})")
        b.status = f"Searching for {name}"
        return f"searching {len(area)} rooms round {cn} for {name} - I'll stop outside its room"

    def stop(self, why="Stopped") -> str:
        r = self.run
        if not r:
            return "not searching"
        self.run = None
        self.s.log(f"Find {r['name']}: {why} ({len(r['seen'])} of {len(r['area'])} rooms seen)")
        return f"search for {r['name']} stopped"

    def note_stop(self, why: str):
        if self.run and any(why.startswith(w_) for w_ in STOP_WORDS):
            self.stop(why)

    def holds_off(self, name) -> bool:
        """Leave this monster alone: we're finding it, not fighting it (until you take over)."""
        n = (name or "").lower()
        live = self.run or (self.found and time.time() - self.found["t"] < 3600)
        tgt = (self.run or self.found or {}).get("name")
        return bool(live and tgt and n == tgt)

    def text(self) -> str:
        f = self.found
        if f:
            ago = int(time.time() - f["t"])
            return (f"{f['name']} found in {self._name(f['room'])}" +
                    (f", {DIR_NAME.get(f['dir'], f['dir'])} of here" if f.get("dir") else "") +
                    f" ({ago // 60} min ago)")
        r = self.run
        if not r:
            return "not searching (@find <monster> [radius] [at map/room])"
        return f"searching for {r['name']}: {len(r['seen'])} of {len(r['area'])} rooms seen"

    # ------------------------------------------------------------ what we see
    def _is_target(self, view) -> bool:
        r = self.run
        for sh, rec in (getattr(view, "monsters", None) or []):
            if rec and rec.get("num") in r["nums"]:
                return True
            if (sh or "").lower().strip() == r["name"] or r["name"] in (sh or "").lower():
                return True
        return False

    def _on_peek(self, view):
        r = self.run
        if not r or not r["peek"]:
            return
        d, room, _t = r["peek"]
        r["peek"] = None
        if view is None or getattr(view, "exits", None) is None:
            r["blind"].add(room)                 # dark: couldn't see in
            return
        r["seen"].add(room)
        if self._is_target(view):
            self._found(room, d, self.s.state.room)

    def _found(self, room, d, frm):
        r = self.run
        name = r["name"]
        self.found = {"name": name, "room": room, "dir": d, "from": frm, "t": time.time()}
        self.run = None
        b = self.s.bot
        if b.walking:
            b.stop(f"Stopped: found {name}")
        where = self._name(room)
        side = f" — {DIR_NAME.get(d, d)} of here ({self._name(frm)}), not going in" if d else " — it's here"
        msg = f"Found {name} in {where}{side}"
        b.status = msg
        self.s.log(msg + f" after {len(r['seen'])} rooms")
        try:
            self.s.on_alert(msg)
        except Exception:
            pass
        try:
            self.s.notify.send("found", msg, force=True)
        except Exception:
            pass
        try:
            if self.s.state.party and len(self.s.state.party) > 1:
                self.s.bot.x.say_party(f"Found {name} {DIR_NAME.get(d, d) if d else 'here'} - waiting for Dan")
        except Exception:
            pass

    # ------------------------------------------------------------ every poll
    def _name(self, room):
        try:
            ri = self.s.world.rooms.get(tuple(room))
            return f"{ri.name} ({room[0]}/{room[1]})" if ri and ri.name else f"{room[0]}/{room[1]}"
        except Exception:
            return str(room)

    def _say(self, key, msg, every=30):
        r = self.run
        if r and time.time() - r["said"].get(key, 0) >= every:
            r["said"][key] = time.time()
            self.s.log(msg)

    def _peekable(self, ex) -> bool:
        return ex.dir in DIRS and getattr(ex, "kind", "normal") in ("normal", "door", "hidden", "text")

    def tick(self):
        r = self.run
        if not r:
            return
        s, st, b = self.s, self.s.state, self.s.bot
        if not getattr(s, "_entered", True) or not s.telnet.connected:
            return
        if getattr(s.settings, "hands_off", False) or b.paused:
            return
        here = tuple(st.room) if st.room else None
        if st.view and self._is_target(st.view) and here:
            self._found(here, None, here)          # it came to us (or we were put in its room)
            return
        if st.in_combat or getattr(b, "_planning", False) or not here:
            return
        now = time.time()
        if r["peek"]:
            if now - r["peek"][2] < PEEK_WAIT:
                return
            r["blind"].add(r["peek"][1])           # never answered: a room we can't look into
            r["peek"] = None
        stp = r["step"]
        if stp:
            if here == stp["to"]:
                r["step"] = None
            elif b.walking or now - stp["at"] < STEP_CHECK:
                return
            else:
                r["step"] = None                   # didn't get there: pick again (from wherever we are)
                stp["fails"] = stp.get("fails", 0) + 1
                r.setdefault("failed", {})[stp["to"]] = r.get("failed", {}).get(stp["to"], 0) + 1
        if b.walking:
            return
        w = s.world
        room = w.rooms.get(here)
        if not room:
            return
        if here in r["area"]:
            r["seen"].add(here)
        # 1. look into every neighbour in the area we haven't seen
        for ex in room.exits.values():
            to = tuple(ex.to) if ex.to else None
            if not to or to not in r["area"] or to in r["seen"] or to in r["blind"]:
                continue
            if not self._peekable(ex):
                r["blind"].add(to)
                continue
            r["peek"] = (ex.dir, to, now)
            s.send(f"l {LOOK_WORD[ex.dir]}", from_bot=True)
            b.status = f"Searching for {r['name']}: looking {DIR_NAME[ex.dir]}"
            return
        # 2. step towards the nearest room with something still to see — through rooms already seen clear
        nxt = self._next_step(here)
        if nxt is None:
            left = r["blind"] - r["seen"]
            if left:
                nxt = self._blind_step(here, left)
        if nxt is None:
            msg = (f"Find {r['name']}: searched {len(r['seen'])} rooms round {self._name(r['center'])} — not there"
                   + (f" ({len(r['area']) - len(r['seen'])} I couldn't reach)" if len(r['seen']) < len(r['area']) else ""))
            self.run = None
            b.status = msg
            s.log(msg)
            try:
                s.on_alert(msg)
            except Exception:
                pass
            return
        r["step"] = {"to": nxt, "at": now}
        b.status = f"Searching for {r['name']}: {len(r['seen'])}/{len(r['area'])} rooms seen"
        self._walk(nxt)

    def _usable(self, here, ex):
        w = self.s.world
        try:
            return w.can_use(ex, level=getattr(self.s.bot, "route_level", lambda: None)())
        except Exception:
            return True

    def _next_step(self, here):
        """First step on the shortest way (through seen-clear rooms) to a seen room that has unseen area neighbours.
        Outside the area yet: the first step towards the nearest area room — stopping in front of it to look."""
        r, w = self.run, self.s.world
        bad = {k for k, n in (r.get("failed") or {}).items() if n >= 3}

        def frontier(k):
            ri = w.rooms.get(k)
            # (any unseen area neighbour, a push-panel / text exit too: standing in it is how that one gets found -
            #  the Dark Chamber's panel to the Darkened Tunnels was never tried when it was only looked into)
            return bool(ri) and any(tuple(e.to) in r["area"] and tuple(e.to) not in r["seen"]
                                    and tuple(e.to) not in r["blind"] for e in ri.exits.values() if e.to)
        if here not in r["area"]:
            # walk in: route to the area, then only to the room in front of it (the step in is a looked-at one)
            path = w.route(here, set(r["area"]) - bad)
            if not path:
                return None
            first = tuple(path[0].to)
            if first in r["area"] and first not in r["seen"]:
                return None                      # in front of it: it gets looked into (or walked into blind) first
            return first
        from collections import deque
        prev = {here: None}
        q = deque([here])
        while q:
            cur = q.popleft()
            if cur != here and frontier(cur):
                while prev[cur] != here:
                    cur = prev[cur]
                return cur
            ri = w.rooms.get(cur)
            if not ri:
                continue
            for e in ri.exits.values():
                to = tuple(e.to) if e.to else None
                if to and to not in prev and to in r["seen"] and to not in bad and self._usable(cur, e) and \
                        (cur, to) not in (r.get("one_way") or ()):
                    prev[to] = cur
                    q.append(to)
        return None

    def _blind_step(self, here, left):
        """Every room we could look into is seen: walk into the ones we couldn't (nearest first)."""
        r, w = self.run, self.s.world
        path = w.route(here, set(left) - {k for k, n in (r.get("failed") or {}).items() if n >= 3})
        if not path:
            return None
        nxt = tuple(path[0].to)
        if nxt in left:
            self._say(("blind", nxt), f"Find {r['name']}: going into {self._name(nxt)} without a look first (can't see "
                                      f"in from here)")
            r["seen"].add(nxt)
        return nxt

    def _walk(self, dest):
        b = self.s.bot
        from . import bgplan
        dest = tuple(dest)
        frm = tuple(self.s.state.room) if self.s.state.room else None

        def check(res, err):
            # (Dan 12-22: "it's not looking before it walks" — a step back into 15/478 from 15/477 is one-way there,
            #  so the Go to planned 341 rooms round, through rooms never looked into, maybe the boss's.) Find only
            #  ever takes one room at a time: anything longer is stopped and that room struck off as a step
            r = self.run
            p = getattr(b, "path", None)
            n = len(getattr(p, "steps", None) or []) if b.walking else 0
            if n > 1 and r is not None and getattr(b, "_goto_target", dest) in (dest, None):
                b.stop(f"Stopped: Find takes one room at a time — {self._name(dest)} is {n} steps away from here")
                if frm:
                    r.setdefault("one_way", set()).add((frm, dest))
                else:
                    r.setdefault("failed", {})[dest] = 3
                r["step"] = None
                self._say(("far", frm, dest), f"Find {r['name']}: no one-step way from {self._name(frm)} into "
                                              f"{self._name(dest)} — not going the long way round", every=60)
        def job(_a):
            try:
                lvl = b.route_level()
            except Exception:
                lvl = None
            way = self.s.world.route(frm, dest, level=lvl) if frm else None
            if way is not None and len(way) > 1:
                return "far"                       # (check() strikes the step off; nothing is sent)
            return b.goto(dest)

        def done(res, err):
            if res == "far":
                r = self.run
                if r is not None:
                    if frm:
                        r.setdefault("one_way", set()).add((frm, dest))
                    r["step"] = None
                    self._say(("far", frm, dest), f"Find {r['name']}: no one-step way from {self._name(frm)} into "
                                                  f"{self._name(dest)} — not going the long way round", every=60)
                return
            check(res, err)
        try:
            bgplan.plan(self.s, job, done, after=getattr(self.s, "tk_after", None))
        except Exception:
            try:
                b.goto(dest)
                check(None, None)
            except Exception:
                pass
