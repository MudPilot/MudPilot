"""Regen clock: learns MajorMUD's regen tick while you rest — how often HP/mana come back and
how much each tick gives (as % of max) — so a rest can end on a tick instead of sitting through
one more full tick for the last 1-2%.

A tick is an HP or mana rise on the prompt while resting/meditating with no heal cast just
before it. The period is the median gap between ticks in one sitting; the gain is the median
rise per tick. Until it has seen a few ticks it knows nothing and changes nothing.

The server's mana tick (0.8.228, PVE traces 2026-11-28/29): one server-wide beat, every 30.0 s, the same while
walking, fighting or meditating, and it doesn't drift over hours. Every big mana rise (any state, not just a rest)
is a tick on that beat, so the beat is learned across rests (never reset when you stand up) and kept in datanext to round_clock.json — the walker can then sit down just before the tick instead of ~10 s early.
"""
from __future__ import annotations

import json
import os
import statistics
import time

SRV_KEEP = 12          # server ticks the beat's phase is taken from
SRV_CARRY = 3600       # trust the beat this long after the last tick seen (it doesn't drift)
SRV_SAVED_MAX_AGE = 6 * 3600


class RegenClock:
    def __init__(self, path=None):
        self.last = None              # (hp, ma) on the previous prompt
        self.last_tick = 0.0
        self.gaps: list = []
        self.hp_gain: list = []       # % of max per tick
        self.ma_gain: list = []
        self.period = None
        # (0.8.227, PVE logs: meditating, HP ticks every ~5-10 s but mana only every ~15-30 s — one shared period
        #  made the top-off wait 7 s for a mana tick that never came) — each stat's own tick gap too
        self.last_stat = {"hp": 0.0, "ma": 0.0}
        self.stat_gaps = {"hp": [], "ma": []}
        self._sat_at = 0.0
        # the server-wide mana tick: kept across rests (0.8.228)
        self.srv_period = None
        self.srv_anchor = 0.0         # a tick's time on the beat
        self.srv_last = 0.0           # the last server tick seen (any state)
        self.srv_hits: list = []      # recent tick times
        self.srv_rises: list = []     # recent mana rises, any size (picks out the real ticks)
        self.srv_gain = {"rest": [], "walk": []}   # mana per tick, resting/meditating vs up and about
        self.path = path
        self._saved_at = 0.0
        self.load()

    @property
    def learned(self) -> bool:
        return self.period is not None and (len(self.hp_gain) >= 3 or len(self.ma_gain) >= 3)

    def gain(self, which) -> float:
        lst = self.hp_gain if which == "hp" else self.ma_gain
        return statistics.median(lst) if len(lst) >= 3 else 0.0

    def feed(self, resting: bool, hp, max_hp, ma, max_ma, healed_recently=False, now=None):
        now = now or time.time()
        cur = (hp, ma)
        prev, self.last = self.last, cur
        self._srv_feed(prev, ma, max_ma, resting, now)
        if not resting:
            self._sat_at = 0.0
            return False
        if not self._sat_at:
            self._sat_at = now
            self.last_tick = 0.0
            self.last_stat = {"hp": 0.0, "ma": 0.0}
            return False
        if prev is None or healed_recently:
            return False
        dhp = (hp - prev[0]) if hp is not None and prev[0] is not None else 0
        dma = (ma - prev[1]) if ma is not None and prev[1] is not None else 0
        if dhp <= 0 and dma <= 0:
            return False
        # a tick
        if self.last_tick:
            gap = now - self.last_tick
            if 2.0 <= gap <= 90:
                self.gaps = (self.gaps + [gap])[-20:]
                if len(self.gaps) >= 2:
                    self.period = statistics.median(self.gaps)
        for k, dv in (("hp", dhp), ("ma", dma)):
            if dv > 0:
                if self.last_stat[k] and 2.0 <= now - self.last_stat[k] <= 90:
                    self.stat_gaps[k] = (self.stat_gaps[k] + [now - self.last_stat[k]])[-20:]
                self.last_stat[k] = now
        if dhp > 0 and max_hp:
            self.hp_gain = (self.hp_gain + [100.0 * dhp / max_hp])[-20:]
        if dma > 0 and max_ma:
            self.ma_gain = (self.ma_gain + [100.0 * dma / max_ma])[-20:]
        self.last_tick = now
        return True

    def stat_period(self, which):
        """Median gap between ticks that raised this stat ('hp' / 'ma'), or None until seen twice."""
        g = self.stat_gaps.get(which) or []
        return statistics.median(g) if len(g) >= 2 else None

    def just_ticked(self, now=None, within=2.0) -> bool:
        return bool(self.last_tick) and (now or time.time()) - self.last_tick <= within

    def next_in(self, now=None):
        n = self.srv_next_in(now)
        if n is not None:
            return n
        if not self.learned or not self.last_tick:
            return None
        return max(0.0, self.last_tick + self.period - (now or time.time()))

    # ---------------------------------------------------------- the server's mana tick (0.8.228)
    def _srv_feed(self, prev, ma, max_ma, resting, now):
        if prev is None or ma is None or prev[1] is None or not max_ma:
            return
        d = ma - prev[1]
        if d <= 0:
            return
        self.srv_rises = (self.srv_rises + [d])[-30:]
        r = sorted(self.srv_rises)
        big = r[int(0.75 * (len(r) - 1))] if len(r) >= 5 else 0
        if d < max(0.5 * big, 0.04 * max_ma):
            return                    # the small half-tick meditating (+37 vs +235), a capped tick: not the beat
        self.srv_gain["rest" if resting else "walk"] = (self.srv_gain["rest" if resting else "walk"] + [d])[-20:]
        self.srv_hits = (self.srv_hits + [now])[-40:]
        self.srv_last = now
        self._srv_fit(now)

    def _srv_fit(self, now):
        h = self.srv_hits
        gaps = [b - a for a, b in zip(h, h[1:]) if 10 <= b - a <= 300]
        if len(gaps) >= 4:
            # one tick: the shortest gap that keeps coming back (a longer one is a tick we didn't see — full mana)
            need = max(3, len(gaps) // 4)
            base = next((x for x in sorted(gaps) if sum(1 for y in gaps if abs(y - x) <= 0.1 * x) >= need), None)
            if base:
                fit = [(x, max(1, round(x / base))) for x in gaps]
                fit = [(x, k) for x, k in fit if abs(x - k * base) <= 0.1 * base]
                if len(fit) >= need:
                    p = sum(x for x, _k in fit) / sum(k for _x, k in fit)
                    if 10 <= p <= 120:
                        self.srv_period = p
        p = self.srv_period
        if not p:
            return
        # the phase: the middle of the recent ticks, folded onto the beat (an odd rise off the beat doesn't move it)
        res = sorted(((t - now + p / 2) % p) - p / 2 for t in h[-SRV_KEEP:])
        near = [x for x in res if abs(x) <= 3.0]
        self.srv_anchor = now + (statistics.median(near) if len(near) * 2 > len(res) else 0.0)
        self.save(now)

    @property
    def srv_ready(self) -> bool:
        return bool(self.srv_period and self.srv_anchor and time.time() - self.srv_last <= SRV_CARRY)

    def srv_next_in(self, now=None):
        """Seconds to the server's next mana tick, or None while the beat isn't known."""
        now = now or time.time()
        if not (self.srv_period and self.srv_anchor) or now - self.srv_last > SRV_CARRY:
            return None
        return (self.srv_anchor - now) % self.srv_period

    def srv_tick_gain(self, which="rest"):
        """Median mana a server tick gives resting/meditating ('rest') or up and about ('walk'); 0 = not seen."""
        g = self.srv_gain.get(which) or []
        return statistics.median(g) if len(g) >= 3 else 0.0

    def mana_per_sec(self) -> float:
        """Mana coming back a second, all told (the server ticks seen lately over the beat); 0 = not known."""
        g = (self.srv_gain.get("rest") or []) + (self.srv_gain.get("walk") or [])
        if not self.srv_period or len(g) < 5:
            return 0.0
        return sum(g) / len(g) / self.srv_period

    def load(self):
        if not self.path or not os.path.exists(self.path):
            return
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            at, p, a = float(d.get("at", 0)), float(d.get("period", 0)), float(d.get("anchor", 0))
            if 10 <= p <= 120 and a and time.time() - at <= SRV_SAVED_MAX_AGE:
                self.srv_period, self.srv_anchor, self.srv_last = p, a, at
        except Exception:
            pass

    def save(self, now):
        if not self.path or now - self._saved_at < 300:
            return
        self._saved_at = now
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"period": round(self.srv_period, 3), "anchor": round(self.srv_anchor, 3), "at": now}, f)
            os.replace(tmp, self.path)
        except Exception:
            pass
