"""Spell round clock (Dan, 2026-12-05: "spell rounds (bless/curse/heal) are different than combat rounds… can we have a
second countdown timer bar for spell rounds").

Spell durations don't run on the 5-second combat round: they count 3-second spell rounds (MME's durations are in those
too — spells.SPELL_ROUND_SECS). Measured from Miserable's traces (2026-12-05): over 13.6 h, 126 'The mana flux
dissipates rapidly.' lines sat on a 3.000 s beat (wear-offs within ~0.3 s of it), while the hits sat on 5.00 s and
'already cast a spell this round' followed the combat round. The beat's phase differed between two game sessions, so it's
re-learned from what wears off, never assumed.

So: every wear-off line (a bless's own end text, a Messages end rule, or a plain 'fades / wears off / dissipates' line)
is a spell round going off. The phase is the circular average of the last few, and the status bar counts down to the
next one. A run of wear-offs that agree with each other but not with the old phase (the server restarted) takes over.
"""
from __future__ import annotations

import json
import math
import os
import re
import time

PERIOD = 3.0           # seconds per spell round (measured: 3.0001 s over 13.6 h)
KEEP = 8               # wear-offs the phase is averaged over
DEDUPE = 0.5           # wear-offs closer than this are the same spell round
CARRY = 3 * 3600       # keep counting this long after the last wear-off
SAVED_MAX_AGE = 6 * 3600
PROMPT_RE = re.compile(r"^(?:\[[^\]]*\]:\s*)+")
CHAT_RE = re.compile(r"^\w+ (?:telepaths|gossips|says|gangpaths|auctions|yells)|^Broadcast from|^From \w+", re.I)
# plain wear-off wording — not 'is no longer following you' (a person), not a monster's death / item breaking
WEAR_RE = re.compile(r"\b(?:wears off|wear off|has worn off|fades(?: away)?|dissipates|you feel (?:less|slower|weaker|"
                     r"vulnerable|exposed|your (?:\w+ )?(?:protection|shield)s? (?:fade|vanish))|your skin (?:softens|"
                     r"returns to normal)|you can see again|you are no longer (?:blind|confused|held|poisoned|"
                     r"stunned|slowed))\b", re.I)
# (review 12-06: monster deaths on Miserable's 12-04/05 traces — "The chilling cloud dissipates into nothing!",
#  "The spectre shrieks in fury, and fades from view!", "The flame elemental utters an eerie wail, and dissipates!")
NOT_WEAR_RE = re.compile(r"no longer following|dissipates as|corpse|falls to the ground|crumbles|dies\b|is killed|"
                         r", and (?:dissipates|fades)|fades from view|dissipates into nothing", re.I)


class SpellClock:
    def __init__(self, path: str | None = None):
        self.period = PERIOD
        self.events: list = []            # times of recent wear-offs
        self.anchor = 0.0                 # a spell round's time; rounds go off at anchor + n × 3 s
        self.last = 0.0
        self.path = path
        self._saved_at = 0.0
        self.load()

    # ------------------------------------------------------------ input
    def feed(self, text: str, now: float | None = None):
        t = PROMPT_RE.sub("", (text or "").strip())
        if not t or CHAT_RE.match(t) or NOT_WEAR_RE.search(t) or not WEAR_RE.search(t):
            return
        self.note(now)

    def note(self, now: float | None = None):
        """A spell wore off just now (a bless's end text, a Messages end rule): a spell round went off."""
        now = now or time.time()
        if self.events and now - self.events[-1] < DEDUPE:
            return
        self.events = (self.events + [now])[-KEEP:]
        self.last = now
        self._fit(now)
        self.save(now)

    def _phase(self, ts) -> tuple:
        """(phase in seconds, agreement 0..1) of these times on the 3 s beat."""
        c = sum(math.cos(2 * math.pi * t / self.period) for t in ts)
        s = sum(math.sin(2 * math.pi * t / self.period) for t in ts)
        r = math.hypot(c, s) / max(1, len(ts))
        return (math.atan2(s, c) / (2 * math.pi)) % 1 * self.period, r

    def _off(self, t, anchor) -> float:
        """How far t sits from the beat set by anchor, in seconds (0 .. 1.5)."""
        d = (t - anchor) % self.period
        return min(d, self.period - d)

    def _fit(self, now):
        ev = [t for t in self.events if now - t < CARRY]
        if not self.anchor:
            if len(ev) >= 2:
                ph, r = self._phase(ev[-3:])
                if r > 0.8:
                    self.anchor = now - ((now - ph) % self.period)
            return
        # the last three agree with each other but sit off the old beat (server restarted): take theirs
        tail = ev[-3:]
        if len(tail) == 3 and all(self._off(t, self.anchor) > 0.8 for t in tail):
            ph, r = self._phase(tail)
            if r > 0.8:
                self.events = tail
                self.anchor = now - ((now - ph) % self.period)
                return
        near = [t for t in ev if self._off(t, self.anchor) <= 0.8]
        if near:
            ph, _r = self._phase(near)
            self.anchor = now - ((now - ph) % self.period)

    # ------------------------------------------------------------ output
    def left(self, now: float | None = None):
        """(seconds to the next spell round, fraction left) — None until a couple of wear-offs have set the beat."""
        now = now or time.time()
        if not self.anchor or now - max(self.last, self.anchor) > CARRY:
            return None
        rem = self.period - ((now - self.anchor) % self.period)
        return rem, rem / self.period

    # ------------------------------------------------------------ across restarts
    def save(self, now=None):
        now = now or time.time()
        if not self.path or not self.anchor or now - self._saved_at < 60:
            return
        self._saved_at = now
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"anchor": self.anchor, "t": now}, f)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def load(self):
        if not self.path:
            return
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            a, t = float(d["anchor"]), float(d["t"])
        except (OSError, ValueError, KeyError, TypeError):
            return
        if time.time() - t < SAVED_MAX_AGE:
            self.anchor, self.last = a, t
