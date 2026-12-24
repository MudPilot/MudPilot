"""Session statistics: exp over time (for the exp chart), time split between fighting,
resting, walking and idle, kills and exp per monster, cash, deaths."""
from __future__ import annotations

import re
import time

REASON_KEY = re.compile(r"\s*\(.*\)$")      # "mana below 40% (31%)" → "mana below 40%"
ATTACK_RE = re.compile(r"^(?:a|at|att|attack|aa|bs|backstab)\s+(\S+)", re.I)


class SessionStats:
    SAMPLE_SECS = 20

    def __init__(self, session):
        self.s = session
        self.reset()
        session.state.on_exp.append(self.on_exp)

    def reset(self):
        self.start = time.time()
        self.samples = [(self.start, 0, 0)]      # (t, cumulative exp, kills)
        self.time_in = {"fighting": 0.0, "resting": 0.0, "walking": 0.0, "idle": 0.0}
        self.mobs: dict = {}                       # name -> {"kills", "exp"}
        self.last_target = ""
        self._last_tick = time.time()
        self._last_sample = 0.0
        self.rests = 0
        self._was_resting = False
        self.rest_log: list = []         # finished rests: why it sat down, how long, what it gained, why it got up
        self._rest = None                # the rest in progress
        self._rest_gap = None            # (t, snapshot) — got up; finalised unless it sits right back down
        # MegaMUD's Monsters box (Dan, 2026-12-07): rounds to kill / to clear the room, runs, lowest HP / mana
        self.rtk_n = self.rtk_sum = 0              # kills, and the rounds each took
        self.rtc_n = self.rtc_sum = 0              # fights that killed something, and their rounds (first to Combat Off)
        self.runs = 0                              # ran from a fight (Bot.flee, not backing off to rest)
        self.hp_low = None                         # (hp, max) at the lowest point this session
        self.ma_low = None
        self._fight_rounds = self._kill_rounds = self._fight_kills = 0
        self._seen_round = getattr(getattr(self.s, "clock", None), "last_round", 0.0)
        self._fighting = False
        self._out_at = 0.0

    def note_command(self, cmd: str):
        m = ATTACK_RE.match(cmd.strip())
        if m:
            self.last_target = m.group(1).lower()
        else:
            parts = cmd.strip().split()
            if len(parts) == 2 and self.s.spellbook.find(parts[0]):
                self.last_target = parts[1].lower()

    def on_exp(self, n):
        st = self.s.state
        name = "unknown"
        mons = [rec["name"] if rec else shown for shown, rec in (st.view.monsters if st.view else [])]
        if getattr(st, "last_kill_name", None):
            name = st.last_kill_name                  # its own death line said which one died
        elif self.last_target:
            hit = [m for m in mons if self.last_target in m.lower()]
            if hit:
                name = hit[0]
            else:
                name = self.last_target
        elif mons:
            name = mons[0]
        d = self.mobs.setdefault(name, {"kills": 0, "exp": 0})
        d["kills"] += 1
        d["exp"] += n
        if n > 0:
            self._count_rounds()                  # (the killing blow's round is in by now)
            self.rtk_n += 1
            self.rtk_sum += max(1, self._kill_rounds)
            self._kill_rounds = 0
            self._fight_kills += 1
            self._fighting = True
        self.sample(force=True)

    # ------------------------------------------------------------ rounds to kill / clear
    def _count_rounds(self):
        clk = getattr(self.s, "clock", None)
        lr = getattr(clk, "last_round", 0.0) or 0.0
        if lr and lr != self._seen_round:
            self._seen_round = lr
            if self.s.state.in_combat or self._fighting:
                self._fight_rounds += 1
                self._kill_rounds += 1
                self._fighting = True

    FIGHT_GAP = 3.0     # out of combat this long = the fight's over (a re-attack's *Combat Off* / *Engaged* isn't)

    def _fight_track(self, now):
        st = self.s.state
        self._count_rounds()
        if st.in_combat:
            self._out_at = 0.0
            self._fighting = True
            return
        if not self._fighting:
            return
        if not self._out_at:
            self._out_at = now
            return
        if now - self._out_at < self.FIGHT_GAP:
            return
        if self._fight_kills:
            self.rtc_n += 1
            self.rtc_sum += max(self._fight_rounds, self._fight_kills, 1)
        self._fight_rounds = self._kill_rounds = self._fight_kills = 0
        self._fighting = False
        self._out_at = 0.0

    def _low_track(self):
        st = self.s.state
        if st.max_hp and 0 < st.hp <= st.max_hp and (self.hp_low is None or st.hp < self.hp_low[0]):
            self.hp_low = (st.hp, st.max_hp)
        if st.max_ma and 0 <= st.ma <= st.max_ma and (self.ma_low is None or st.ma < self.ma_low[0]):
            self.ma_low = (st.ma, st.max_ma)

    def rtk(self):
        return self.rtk_sum / self.rtk_n if self.rtk_n else None

    def rtc(self):
        return self.rtc_sum / self.rtc_n if self.rtc_n else None

    def level_plan(self):
        """MegaMUD's 'Exp. needed: 53,161,654 (L50)' / 'Will level in: +2 in 13-14 hours': exp to the first level you
        haven't got the exp for yet (levels you can already train for counted in), and how many levels you'll be able
        to train by then. (need, that level, levels up from now, seconds) — None when the class/race exp table isn't
        known or doesn't match what the game says."""
        st = self.s.state
        lvl, tot_exp = int(st.level or 0), int(getattr(st, "exp_total", 0) or 0)
        if lvl < 1 or tot_exp <= 0:
            return None
        try:
            from . import expcalc
            cls = st.char_class or getattr(self.s.settings, "char_class", "") or ""
            chart = expcalc.chart_for(self.s.world, cls, st.race or "")
        except Exception:
            return None
        if chart is None:
            return None
        upto = lvl + 40
        try:
            # (Qzyphus 12-24: the table 'st' and training use - Paradigm = GreaterMUD's even when the setting says
            #  stock. At 0 still to earn both tables say 'ready', so the first one tried wins until 'exp' is typed)
            gm0 = expcalc.greatermud_for(self.s.settings, lvl, tot_exp, chart)
        except Exception:
            gm0 = getattr(self.s.settings, "exp_formula", "") == "greatermud"
        tot = None
        nxt_game = int(getattr(st, "exp_next_total", 0) or 0)
        lax = None
        for gm in (gm0, not gm0):
            # (Paradigm is GreaterMUD's formula to the exp — Miserable, Buddy, MiserablePVE all exact — while the
            #  setting says stock: whichever agrees with the game's own 'Exp needed' is the one)
            key = (chart, gm, upto)
            cache = self.__dict__.setdefault("_tables", {})
            if key not in cache:
                try:
                    cache[key] = [expcalc.exp_needed(l, chart, True) for l in range(1, upto + 1)] if gm else                         expcalc._stock_table(upto, chart)
                except Exception:
                    continue
            t_ = cache[key]
            nxt = t_[lvl] if len(t_) > lvl else 0           # total exp for level lvl+1
            if not nxt:
                continue
            if st.exp_needed:
                if abs((tot_exp + st.exp_needed) - nxt) > max(2, nxt * 0.002):
                    continue                                 # not this board's table
            elif nxt > tot_exp or not t_[lvl - 1] <= tot_exp:
                continue                                     # ready to train, by the game — not by this table
            elif nxt_game and abs(nxt - nxt_game) > max(2, nxt * 0.002):
                # (Qzyphus 12-11: '0 needed (1094025463)' — both tables say 'ready to train', only GreaterMUD's has
                #  1094025463 for L48; the stock one said 17.8M to L49 when L49 was already earned)
                lax = lax or t_
                continue
            tot = t_
            break
        tot = tot or lax
        if tot is None:
            return None
        now_exp = tot_exp + int(getattr(st, "_exp_since_line", 0) or 0)
        target = next((l for l in range(lvl + 1, upto + 1) if tot[l - 1] > now_exp), None)
        if not target:
            return None
        need = tot[target - 1] - now_exp
        rate = self.exp_rate(1800) or self.exp_rate()
        secs = need / rate * 3600 if rate > 0 else None
        return need, target, target - lvl, secs

    def sample(self, force=False):
        now = time.time()
        if force or now - self._last_sample >= self.SAMPLE_SECS:
            self._last_sample = now
            st = self.s.state
            self.samples.append((now, st.exp_gained, st.kills))
            if len(self.samples) > 5000:
                self.samples = self.samples[::2]

    def tick(self):
        now = time.time()
        dt = min(now - self._last_tick, 5)
        self._last_tick = now
        st, bot = self.s.state, self.s.bot
        if not self.s.telnet.connected:
            return
        if st.in_combat:
            k = "fighting"
        elif st.resting:
            k = "resting"
        elif bot.walking:
            k = "walking"
        else:
            k = "idle"
        self.time_in[k] += dt
        self._rest_track(now)
        self._fight_track(now)
        self._low_track()
        if now - getattr(self, "_lag_t", 0) > 30:
            self._lag_t = now
            self.lag_check()
        self._was_resting = st.resting
        self.sample()

    # ------------------------------------------------------------ rest diagnosis
    REJOIN = 4.0        # up and back down within this = the same rest (an interruption), not a new one

    def _snap(self):
        st = self.s.state
        return {"hp": st.hp_pct() if st.max_hp else 100, "ma": st.ma_pct() if st.max_ma else 100}

    def _rest_track(self, now):
        st, bot = self.s.state, self.s.bot
        if st.resting and not self._was_resting:
            gap = self._rest_gap
            if self._rest and gap and now - gap[0] <= self.REJOIN:
                self._rest["breaks"] += 1          # sat straight back down: same rest
                self._rest_gap = None
                return
            if self._rest and gap:
                self._rest_finish(*gap)
            why = getattr(bot, "_rest_reason", None) or "you (or a trigger) sat down"
            bot._rest_reason = None
            self._rest = {"t": now, "why": why, "start": self._snap(), "breaks": 0,
                          "kind": "meditate" if st.meditating else "rest",
                          "rgen": bool(getattr(getattr(bot, "smart", None), "rgen_active", lambda: False)()),
                          "room": list(st.room) if st.room else None}
            self.rests += 1
        elif not st.resting and self._was_resting and self._rest:
            if st.in_combat:
                end = "a fight broke it up"
                if st.room:                        # (0.8.224: automation._rest_broken_here)
                    bot._rest_broken = (getattr(bot, "_rest_broken", None) or [])[-20:] + [(now, tuple(st.room))]
            else:
                end = getattr(bot, "_rest_end", None) or "got up"
            bot._rest_end = None
            self._rest_gap = (now, self._snap(), end)
        elif self._rest_gap and not st.resting and now - self._rest_gap[0] > self.REJOIN:
            self._rest_finish(*self._rest_gap)

    def _rest_finish(self, t_end, snap, end):
        r, self._rest, self._rest_gap = self._rest, None, None
        if not r:
            return
        r.update({"secs": round(t_end - r["t"]), "end": snap, "ended": end})
        self.rest_log.append(r)
        sm = getattr(self.s.bot, "smart", None)
        if sm is not None:
            st = self.s.state
            sm.learn_rest(r, st.max_hp, st.max_ma)        # smart resting's rates (smartrest.py)
        del self.rest_log[:-300]
        gained = []
        if snap["hp"] != r["start"]["hp"]:
            gained.append(f"HP {r['start']['hp']:.0f}%→{snap['hp']:.0f}%")
        if snap["ma"] != r["start"]["ma"]:
            gained.append(f"MA {r['start']['ma']:.0f}%→{snap['ma']:.0f}%")
        self.s.log(f"Rest {r['secs']} s ({r['kind']}{', ' + ', '.join(gained) if gained else ''}) — "
                   f"why: {r['why']}; ended: {end}" + (f"; interrupted {r['breaks']}×" if r["breaks"] else ""))

    def rest_summary(self) -> list:
        """[(reason, count, avg secs, total secs, interrupted)] — biggest time sink first."""
        by = {}
        for r in self.rest_log:
            key = REASON_KEY.sub("", r["why"]).strip()
            d = by.setdefault(key, [0, 0, 0])
            d[0] += 1
            d[1] += r["secs"]
            d[2] += 1 if (r["breaks"] or r["ended"] == "a fight broke it up") else 0
        return sorted(((k, n, tot / n, tot, br) for k, (n, tot, br) in by.items()), key=lambda x: -x[3])

    # ------------------------------------------------------------ lag meter
    def lag_stats(self, window=600):
        """Board response time over the last `window` s: (avg, 90th percentile, worst, samples)."""
        now = time.time()
        xs = sorted(l for t, l in self.s.state.lag_samples if now - t <= window)
        if not xs:
            return None
        return (sum(xs) / len(xs), xs[min(len(xs) - 1, int(len(xs) * 0.9))], xs[-1], len(xs))

    def lag_check(self):
        """Slow board for 10 minutes straight → say so (once an hour): it costs rounds and steps."""
        ls = self.lag_stats(600)
        now = time.time()
        if ls and ls[3] >= 40 and ls[0] >= 1.5 and now - getattr(self, "_lag_warned", 0) > 3600:
            self._lag_warned = now
            self.s.log(f"Lag: the board has averaged {ls[0]:.1f} s to answer for 10 min (worst {ls[2]:.1f} s) — "
                       "that slows every step and fight")

    # ------------------------------------------------------------ derived
    def elapsed(self) -> float:
        return max(time.time() - self.start, 1)

    def exp_rate(self, window: float | None = None) -> float:
        """Exp per hour over the whole session, or over the last `window` seconds."""
        if not self.samples:
            return 0.0
        now = time.time()
        if window is None:
            return self.s.state.exp_gained / (self.elapsed() / 3600)
        base = next((smp for smp in self.samples if smp[0] >= now - window), self.samples[0])
        span = max(now - base[0], 60)
        return (self.s.state.exp_gained - base[1]) / (span / 3600)

    def time_to_level(self) -> float | None:
        st = self.s.state
        rate = self.exp_rate(1800) or self.exp_rate()
        if not st.exp_needed or rate <= 0:
            return None
        need = max(0, st.exp_needed - st._exp_since_line)
        return need / rate * 3600


def short_exp(n) -> str:
    """350k, 2.4m, 9.5k, 850 — the bottom bar's exp-to-level."""
    n = max(0, int(n))
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}m".replace(".0m", "m") if n < 10_000_000 else f"{n / 1_000_000:.0f}m"
    if n >= 1000:
        return f"{n / 1000:.1f}k".replace(".0k", "k") if n < 10_000 else f"{n / 1000:.0f}k"
    return str(n)


def short_hours(secs) -> str:
    if secs is None:
        return ""
    h = secs / 3600
    if h < 1:
        return f"{max(1, round(secs / 60))}m"
    return f"{h:.1f}h" if h < 10 else f"{h:,.0f}h"


def level_text(exp_needed, since_line, secs) -> str:
    """Bottom bar (Dan, 12-09): '350k to lvl · 3.2h'. Blank till the game's 'exp' answer says what's needed."""
    if not exp_needed:
        return ""
    need = max(0, int(exp_needed) - int(since_line or 0))
    if need <= 0:
        return "Ready to train!"
    t = short_hours(secs)
    return f"{short_exp(need)} to lvl" + (f" · {t}" if t else "")
