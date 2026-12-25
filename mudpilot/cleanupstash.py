"""Before the daily cleanup, move the loop's stash somewhere it lasts (Dan, 12-24: "stash stuff on the loop… white
dragon hides… lots of stuff deletes at cleanup, so I'd like to stack it all night and have MudPilot put it in the
ganghouse, or at least stash it at the ganghouse door, before cleanup").

What the loop's stash hides is tallied (ledger, per stash room). Settings → Loot → "Before cleanup, move the stash to":
a room (the gang house, or its door) and how many minutes before the cleanup time to go. At the end of a lap inside
that window: walk to the stash room, 'search', pick everything up, walk to the gang house room, drop it there (or hide
it, if ticked), back to the loop. Too heavy to take it all at once: more trips, up to MAX_TRIPS. Once a cleanup goes by,
whatever is still on the tally is gone with it and the tally starts again."""
from __future__ import annotations

import json
import os
import re
import time

from .itemcharges import last_cleanup

STEP_SECS = 1.2          # between 'get' / 'drop' lines
MAX_TRIPS = 4            # stash → gang house rounds before giving up on what's left
ARRIVE_SECS = 900        # a walk that hasn't got there in this long: give up


def room_text(t):
    m = re.match(r"^\s*(\d+)\s*[/,\s]\s*(\d+)\s*$", str(t or ""))
    return (int(m.group(1)), int(m.group(2))) if m else None


class CleanupStash:
    def __init__(self, bot, path=None):
        self.bot = bot
        self.path = path
        self.job = None           # {"phase", "loop", "stash", "house", "t", "q": [cmds], "trips", "moved": {}}
        self._ledger = None
        self._done_for = 0.0      # the cleanup time we already moved the stash for

    @property
    def s(self):
        return self.bot.s

    @property
    def cfg(self):
        return self.s.settings

    # ------------------------------------------------------------ the tally
    def ledger(self) -> dict:
        """{"map/room": {"items": {name: qty}, "t": when}} — what we hid in each stash room since the last cleanup."""
        if self._ledger is None:
            self._ledger = {}
            if self.path and os.path.exists(self.path):
                try:
                    with open(self.path, encoding="utf-8") as f:
                        self._ledger = json.load(f) or {}
                except Exception:
                    self._ledger = {}
        self._forget_old()
        return self._ledger

    def _save(self):
        if not self.path:
            return
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._ledger or {}, f)
            os.replace(tmp, self.path)
        except Exception:
            pass

    def _forget_old(self):
        """Anything hidden before the last cleanup went with it."""
        at = last_cleanup(time.time(), self.cfg.cleanup_time)
        if at is None or not self._ledger:
            return
        old = [k for k, v in self._ledger.items() if (v or {}).get("t", 0) < at]
        for k in old:
            del self._ledger[k]
        if old:
            self._save()

    def note_hidden(self, room, items):
        """extras.stash_tick hid these [(qty, name)] in `room`."""
        if not room or not items:
            return
        led = self.ledger()
        k = f"{room[0]}/{room[1]}"
        rec = led.setdefault(k, {"items": {}, "t": 0})
        for q, n in items:
            rec["items"][n] = int(rec["items"].get(n, 0)) + int(q)
        rec["t"] = time.time()
        self._save()

    def _take(self, room, got: dict):
        """Picked these {name: qty} back up from `room`: off the tally."""
        led = self.ledger()
        rec = led.get(f"{room[0]}/{room[1]}")
        if not rec:
            return
        for n, q in got.items():
            left = int(rec["items"].get(n, 0)) - int(q)
            if left > 0:
                rec["items"][n] = left
            else:
                rec["items"].pop(n, None)
        if not rec["items"]:
            led.pop(f"{room[0]}/{room[1]}", None)
        self._save()

    # ------------------------------------------------------------ when
    def house(self):
        return room_text(getattr(self.cfg, "cleanup_stash_room", ""))

    def next_cleanup(self, now=None):
        now = now or time.time()
        at = last_cleanup(now, self.cfg.cleanup_time)
        return None if at is None else at + 86400

    def due(self, now=None) -> bool:
        cfg = self.cfg
        if not getattr(cfg, "cleanup_stash_on", False) or not self.house():
            return False
        now = now or time.time()
        nxt = self.next_cleanup(now)
        if nxt is None or nxt == self._done_for:
            return False
        return nxt - now <= max(1, int(getattr(cfg, "cleanup_stash_mins", 30) or 30)) * 60

    def busy(self) -> bool:
        return self.job is not None

    def holding(self, now=None) -> bool:
        """The stash went to the gang house for this cleanup and it hasn't happened yet: stash nothing more on the
        loop till then (it would be cleaned up) — keep it in the pack."""
        now = now or time.time()
        return bool(self._done_for) and now < self._done_for

    # ------------------------------------------------------------ start
    def lap_end(self, loop) -> bool:
        """End of a lap: time to move the stash? True = started (the loop picks up again afterwards)."""
        if self.job or not self.due():
            return False
        b = self.bot
        try:
            if b.x.leader() is not None:
                return False                      # a follower walks with its leader
        except Exception:
            pass
        stash = b.x.stash_room(loop)
        led = self.ledger()
        rec = led.get(f"{stash[0]}/{stash[1]}") if stash else None
        self._done_for = self.next_cleanup()
        if not stash or not rec or not rec.get("items"):
            carrying = [(q, n) for q, n in b.x.to_stash()]
            if not carrying:
                b.log("Cleanup soon — nothing in the stash to move")
                return False
            # nothing hidden yet, but carrying stash things: take those straight to the gang house
            self.job = {"phase": "to_house", "loop": loop, "stash": stash, "house": self.house(), "t": time.time(),
                        "q": [], "trips": 1, "moved": {}}
            self._walk(self.job["house"])
            return True
        what = ", ".join(f"{q} {n}" for n, q in rec["items"].items())
        b.log(f"Cleanup at {time.strftime('%H:%M', time.localtime(self._done_for))} — moving the stash ({what}) from "
              f"{stash[0]}/{stash[1]} to {self.house()[0]}/{self.house()[1]} so it isn't cleaned up")
        self.job = {"phase": "to_stash", "loop": loop, "stash": stash, "house": self.house(), "t": time.time(),
                    "q": [], "trips": 1, "moved": {}}
        self._walk(stash)
        return True

    def _walk(self, room):
        b = self.bot
        j = self.job
        j["t"] = time.time()
        j["walk_to"] = tuple(room)
        if b.st.room and tuple(b.st.room) == tuple(room):
            return
        if not b.goto(tuple(room)):
            self.cancel(f"can't get to {room[0]}/{room[1]}")

    def cancel(self, why):
        j, self.job = self.job, None
        if j is None:
            return
        self.bot.log(f"Cleanup stash: {why} — back to the loop")
        self._back(j)

    def _back(self, j):
        lp = j.get("loop")
        if lp is not None:
            try:
                self.bot.goto(lp.steps[0].room, then=lp)
            except Exception:
                pass

    # ------------------------------------------------------------ each tick
    def _arrived(self, j) -> bool:
        b = self.bot
        return (not b.walking and b.st.room is not None and tuple(b.st.room) == j.get("walk_to"))

    def tick(self) -> bool:
        """True = took the tick."""
        j = self.job
        if not j:
            return False
        b, st = self.bot, self.bot.st
        now = time.time()
        if st.in_combat:
            return False
        if j["phase"] in ("to_stash", "to_house"):
            if self._arrived(j):
                j["phase"] = "get" if j["phase"] == "to_stash" else "put"
                j["q"], j["t"], j["inv"] = [], 0.0, None
                if j["phase"] == "get":
                    rec = self.ledger().get(f"{j['stash'][0]}/{j['stash'][1]}") or {}
                    j["want"] = dict(rec.get("items") or {})
                    j["q"] = ["search"] + [f"get {n}" if not _coin(n) else f"get {q} {n}"
                                           for n, q in j["want"].items()
                                           for _ in range(1 if _coin(n) else min(int(q), 30))]
                    j["before"] = self._carried()
                else:
                    j["q"] = self._put_cmds()
                return True
            if not b.walking and now - j["t"] > 20:
                self._walk(j["walk_to"])          # the walk stopped short (a fight, a door): go on
                return True
            if now - j["t"] > ARRIVE_SECS:
                self.cancel("the walk didn't get there")
            return False
        if now - j["t"] < STEP_SECS:
            return True
        if j["q"]:
            b.send(j["q"].pop(0))
            j["t"] = now
            return True
        if j["inv"] is None:
            j["inv"] = st.inv_seq
            b.send("i")
            j["t"] = now
            return True
        if st.inv_seq == j["inv"] and now - j["t"] < 8:
            return True
        if j["phase"] == "get":
            after = self._carried()
            got = {n: min(int(q), max(0, after.get(self._key(n), 0) - j["before"].get(self._key(n), 0)))
                   for n, q in j["want"].items()}
            got = {n: q for n, q in got.items() if q}
            self._take(j["stash"], got)
            if not got and not b.x.to_stash():
                self.job = None
                b.log("Cleanup stash: nothing there to pick up (gone already?) — back to the loop")
                self._back(j)
                return True
            j["phase"] = "to_house"
            self._walk(j["house"])
            return True
        # put: what's still in the pack
        moved = [(q, n) for q, n in b.x.to_stash()]
        left = self.ledger().get(f"{j['stash'][0]}/{j['stash'][1]}") if j.get("stash") else None
        b.log(f"Cleanup stash: left the stash at {j['house'][0]}/{j['house'][1]}"
              + (f" (still carrying {', '.join(f'{q} {n}' for q, n in moved)})" if moved else ""))
        if left and left.get("items") and j["trips"] < MAX_TRIPS:
            j["trips"] += 1
            j["phase"] = "to_stash"
            b.log(f"Cleanup stash: more to fetch — trip {j['trips']}")
            self._walk(j["stash"])
            return True
        self.job = None
        self._back(j)
        return True

    def _carried(self) -> dict:
        """{item name or coin kind: how many} in the pack."""
        from .extras import parse_carry, coin_kind_
        out = {}
        for q, n in parse_carry(self.bot.st.carrying or ""):
            if "(" in n or coin_kind_(n):
                continue
            out[n] = out.get(n, 0) + q
        for k, v in (self.bot.st.coins or {}).items():
            if v:
                out[k] = out.get(k, 0) + v
        return out

    @staticmethod
    def _key(name):
        from .extras import coin_kind_
        return coin_kind_(name) or name

    def _put_cmds(self) -> list:
        hide = bool(getattr(self.cfg, "cleanup_stash_hide", False))
        cmds = []
        for q, n in self.bot.x.to_stash():
            verb = "hide" if hide else "drop"
            if _coin(n):
                cmds.append(f"{verb} {q} {n}")
            else:
                cmds += [f"{verb} {n}"] * min(int(q), 30)
        return cmds


def _coin(name) -> bool:
    from .extras import coin_kind_
    return bool(coin_kind_(name))
