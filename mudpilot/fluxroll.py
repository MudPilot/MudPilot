"""Reading a mana-regen roll from the mana tick, for boards that don't show it (Dan, 12-23: "mudpilot knows a stock
mana tick ... it'll compare the difference after a flux cast automatically to determine how the roll was").

Paradigm's and Omniverse's 'abil' list Spell Effects, so a flux / ntap / nity rule reads its ManaRgn roll there
(ability 145). A plain stock board has no 'abil' ("Your command had no effect", Bot.abil_off), so the rule could never
tell a good roll from a bad one. Only there does this take over.

Stock's mana tick (statbreaks.mana_tick, para=False) is (100 + ManaRgn%) × R ÷ 100, R from level, casting stat and
magery: the tick grows in step with the roll. So:
  * the plain tick — the server's big 30-second tick with no mana-regen spell up — is learned per level (kept in
    data\\flux_ticks.json); until one is seen, the first cast waits for it (≤ WAIT_PLAIN s), or the stat formula
    stands in when 'stat' has been read;
  * after a cast, the first big tick that isn't capped at full mana gives the roll: ≈ 100 × tick ÷ plain − 100.
    The rule's "Keep it ≥ N" is then judged on the tick it buys: tick ≥ plain × (100 + N) ÷ 100;
  * meditating ticks don't count (the game pays them before ManaRgn%), and neither do the small in-between ones.
"""
from __future__ import annotations

import json
import os
import statistics
import time

REGEN_ABIL = 145
WAIT_PLAIN = 75.0          # no plain tick known: the first cast waits this long for one
READ_SECS = 95.0           # a cast whose roll isn't read by then (missed ticks): kept, not recast
KEEP = 8


class FluxRoll:
    def __init__(self, bot, path=None):
        self.bot = bot
        self.path = path
        self.plain: dict = {}          # {level: [ticks]}
        self.reads: dict = {}          # {cast key: (cast time, tick, est roll)}
        self._last_ma = None
        self._first_want = 0.0
        self._said: set = set()
        self.load()

    # ------------------------------------------------------------ which rules / boards
    @staticmethod
    def regen_rule(b) -> bool:
        a = str(b.get("ability") or "").strip()
        return a == str(REGEN_ABIL) or a.endswith(f"({REGEN_ABIL})")

    def board_shows_roll(self) -> bool:
        cfg, st = self.bot.cfg, self.bot.st
        if "paradigm" in (cfg.board or "").lower():
            return True
        # an ability table with numbered rows ("Mana Regen(145) +20" under Worn / Spell effects) is Paradigm's kind:
        # it shows the roll when it's up. A stock 'abil' has none
        return bool(getattr(st, "abil_rows", None))

    def applies(self, b) -> bool:
        # (Omniverse's 'abil' has the numbered table with Spell Effects — the roll is read there. Only a board that
        #  never answers 'abil' with one — two tries with no rows: Bot.abil_off — falls back to the tick)
        if not self.regen_rule(b) or self.board_shows_roll():
            return False
        off = getattr(self.bot, "abil_off", None)
        return bool(off and off())

    # ------------------------------------------------------------ ticks
    def _level(self) -> int:
        st = self.bot.st
        return int(getattr(st, "level", 0) or getattr(self.bot.cfg, "char_level", 0) or 0)

    def _regen_up(self, now) -> bool:
        """Is any mana-regen rule's spell (maybe) up right now?"""
        b = self.bot
        for r in (getattr(b.cfg, "buffs", None) or []):
            if not (r.get("enabled", True) and self.regen_rule(r)):
                continue
            k = r.get("cast", "")
            if b._buff_cast.get(k) and not b._buff_off.get(k):
                return True
        return False

    def feed(self, now=None):
        """Every tick of the bot: a big mana rise on the server beat is a regen tick."""
        b, st = self.bot, self.bot.st
        now = now or time.time()
        ma, prev = st.ma, self._last_ma
        self._last_ma = ma
        if ma is None or prev is None or not st.max_ma or ma <= prev:
            return
        d = ma - prev
        if getattr(st, "meditating", False):
            return                                     # paid before ManaRgn%: tells nothing about the roll
        if ma >= st.max_ma:
            return                                     # capped at full: not the whole tick
        rc = getattr(b, "regen", None)
        nxt = rc.srv_next_in(now) if rc is not None else None
        if nxt is not None and rc.srv_period:
            off = min(nxt, rc.srv_period - nxt)
            if off > 3.0:
                return                                 # off the beat: not the server tick
        elif d < 0.04 * st.max_ma:
            return                                     # beat not known yet: only clear ticks
        if now - b._cool.get("heal", 0) < 6:
            return
        lvl = self._level()
        if not self._regen_up(now):
            lst = self.plain.setdefault(lvl, [])
            lst.append(d)
            del lst[:-KEEP]
            self.save()
            return
        for r in (getattr(b.cfg, "buffs", None) or []):
            if not (r.get("enabled", True) and self.applies(r)):
                continue
            k = r.get("cast", "")
            ct = b._buff_cast.get(k, 0)
            if not ct or b._buff_off.get(k) or now - ct < 1.0:
                continue
            got = self.reads.get(k)
            if got and got[0] == ct:
                continue                               # this cast is read already
            base = self.plain_tick()
            est = round(100.0 * d / base - 100) if base else None
            self.reads[k] = (ct, d, est)
            if est is not None:
                b.log(f"{r.get('name') or k}: mana tick {d} vs {base:g} without it — roll ≈ {est:+d}")

    def plain_tick(self) -> float:
        lst = self.plain.get(self._level()) or []
        if lst:
            return float(statistics.median(lst))
        return float(self._formula() or 0)

    def _formula(self) -> int:
        try:
            from .statbreaks import mana_tick
            st, w = self.bot.st, self.bot.s.world
            cls = next((c for c in (getattr(w, "classes", None) or {}).values()
                        if (c.get("Name") or "").lower() == (st.char_class or "").lower()), None) \
                if getattr(st, "char_class", None) else None
            if not cls or not self._level():
                return 0
            mt, ml = int(cls.get("MageryType") or 0), int(cls.get("MageryLVL") or 0)
            need = {1: st.intellect, 2: st.willpower, 3: st.intellect and st.willpower, 4: st.charm}.get(mt)
            if not need:
                return 0
            return mana_tick(self._level(), int(st.intellect or 0), int(st.willpower or 0), int(st.charm or 0),
                             mt, ml, 0, para=False)
        except Exception:
            return 0

    # ------------------------------------------------------------ the rule's answer
    def status(self, b, want, op, now=None):
        """(needs_cast, description) for a mana-regen rule on a board that doesn't show the roll."""
        bot = self.bot
        now = now or time.time()
        k = b.get("cast", "")
        ct = bot._buff_cast.get(k, 0)
        base = self.plain_tick()
        if bot._buff_off.get(k) or not ct:
            if not base:
                if not self._first_want:
                    self._first_want = now
                if now - self._first_want < WAIT_PLAIN:
                    return False, "waiting for a mana tick without it first (to read the roll by)"
            return True, ("wore off" if bot._buff_off.get(k) else "not cast yet")
        got = self.reads.get(k)
        if not got or got[0] != ct:
            if now - ct > READ_SECS:
                return False, "until it wears off (no mana tick read since the cast)"
            return False, "reading the roll at the next mana tick"
        _ct, tick, est = got
        if not base or est is None:
            if k not in self._said:
                self._said.add(k)
                bot.log(f"{b.get('name') or k}: no plain mana tick known yet — can't judge the roll, keeping it")
            return False, f"tick {tick} (no plain tick to compare)"
        goal = int(base * (100 + want) // 100)
        ok = tick >= goal if op == ">=" else tick <= goal
        return (not ok), f"≈{est:+d} from the mana tick ({tick} vs {base:g}; want {op} {want:+d})"

    # ------------------------------------------------------------ saving
    def load(self):
        if not self.path or not os.path.exists(self.path):
            return
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            self.plain = {int(k): [int(x) for x in v][-KEEP:] for k, v in (d.get("plain") or {}).items()}
        except Exception:
            self.plain = {}

    def save(self):
        if not self.path:
            return
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"plain": {str(k): v for k, v in self.plain.items()}}, f)
            os.replace(tmp, self.path)
        except Exception:
            pass
