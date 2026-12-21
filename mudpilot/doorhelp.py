"""Followers help bash a door by themselves (Dan, 2026-12-10: "Mudpilot followers should see the leader bashing the
door and automatically helping them. Max of 20 bashes stopping to rest if needed").

A party member in the room bashing a door shows as
    You see Dimebag attempt to bash the door to the east.     (it held)
    You see Dimebag bash the door to the east.                (it's open)
On the first line we bash that door too, about once a second and a half, until it opens (their success line,
'You bashed the door open.', 'The door is already open.'), we or they leave, a fight starts, or we've bashed it
MAX times. Every bash costs a few HP ('You take 3 damage for bashing the door!'): below the rest line we stop
and let the usual rest run, then carry on with the bashes left while they're still at it.
The leader knows (party sync 'doorhelp') and stops telepathing '@do bash' to us.
"""
from __future__ import annotations

import re
import time

SEE_TRY_RE = re.compile(r"^You see (\w+) attempt to bash the door to the (\w+)\.", re.I)
SEE_OPEN_RE = re.compile(r"^You see (\w+) bash the door to the (\w+)\.", re.I)
DONE_RE = re.compile(r"^(?:You bashed the door open|The door (?:is|was) already open|There is no (?:door|exit))", re.I)
FAIL_RE = re.compile(r"^Your attempts to bash through fail", re.I)
DIRS = {"north": "n", "south": "s", "east": "e", "west": "w", "northeast": "ne", "northwest": "nw",
        "southeast": "se", "southwest": "sw", "up": "u", "down": "d", "above": "u", "below": "d"}


class DoorHelp:
    MAX = 20            # bashes per door
    GAP = 1.6           # seconds between our bashes
    STALE = 20          # they stopped bashing this long ago: so do we

    def __init__(self, bot):
        self.b = bot
        self.job = None     # {"room", "dir", "word", "by", "n", "next", "seen", "rest_said"}

    def _on(self):
        cfg = self.b.cfg
        return getattr(cfg, "follower_bash_help", True) and not getattr(cfg, "hands_off", False)

    def note_line(self, text):
        t = (text or "").strip()
        if not t or "bash" not in t.lower() and "door" not in t.lower():
            return
        j = self.job
        m = SEE_OPEN_RE.match(t)
        if m and not t.lower().startswith(f"you see {m.group(1).lower()} attempt"):
            if j and DIRS.get(m.group(2).lower()) == j["dir"]:
                self._end(f"{m.group(1)} got it open")
            return
        if j and DONE_RE.match(t):
            self._end("it's open")
            return
        if j and FAIL_RE.match(t):
            return
        m = SEE_TRY_RE.match(t)
        if not m or not self._on():
            return
        who, d = m.group(1), DIRS.get(m.group(2).lower())
        b, st = self.b, self.b.st
        if not d or b.x.leading():
            return                                   # (leading: we bash it ourselves, our own way)
        party = {n.lower() for n in (st.party or {})}
        me = (b.cfg.my_name or "").lower()
        if who.lower() not in party or who.lower() == me:
            return
        now = time.time()
        if j and j["room"] == st.room and j["dir"] == d:
            j["seen"] = now
            return
        self.job = {"room": st.room, "dir": d, "word": m.group(2).lower(), "by": who, "n": 0, "next": now,
                    "seen": now, "rest_said": False}
        b.log(f"{who} is bashing the door {m.group(2).lower()} — helping (up to {self.MAX} bashes)")

    def _end(self, why):
        j, self.job = self.job, None
        if j and j["n"]:
            self.b.log(f"Door {j['word']}: {why} — stopped helping after {j['n']} bash{'es' if j['n'] != 1 else ''}")

    def busy(self) -> bool:
        return self.job is not None

    def tick(self):
        j = self.job
        if not j:
            return
        b, st = self.b, self.b.st
        now = time.time()
        if not self._on() or b.x.leading():
            return self._end("not helping any more")
        if st.room != j["room"]:
            return self._end("we moved on")
        if now - j["seen"] > self.STALE:
            return self._end(f"{j['by']} stopped bashing")
        if j["n"] >= self.MAX:
            return self._end(f"{self.MAX} bashes done")
        if st.in_combat or now < j["next"]:
            return
        hp, mx = getattr(st, "hp", None), getattr(st, "max_hp", None)
        rest = int(getattr(b.cfg, "rest_below_hp", 60) or 0)
        if hp is not None and mx and rest and hp * 100 < mx * rest:
            if not j["rest_said"]:
                j["rest_said"] = True
                b.log(f"Door {j['word']}: HP {hp}/{mx} — resting before more bashes")
            return
        j["rest_said"] = False
        j["n"] += 1
        j["next"] = now + self.GAP
        b.send(f"bash {j['word']}")
