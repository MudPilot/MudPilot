"""Boss tracking: kills, sightings and respawn timers.

A boss is what MME treats as one: a monster with a regen time (hours) that spawns
from specific rooms rather than a lair group. Kills are detected when a boss you were
fighting is gone after you gain experience; sightings whenever one shows up in a room.
Timers are kept per board (data/boards/<board>/bosses.json) so they survive restarts
and are shared by every character on that board."""
from __future__ import annotations

import json
import os
import re
import time

from . import config

BOSS_FILE_OVERRIDE = None   # tests only


def fmt_dur(secs: float) -> str:
    secs = int(abs(secs))
    d, h, m = secs // 86400, secs % 86400 // 3600, secs % 3600 // 60
    if d:
        return f"{d}d {h}h"
    if h:
        return f"{h}h {m:02d}m"
    return f"{m}m"


def _hm(secs: float) -> str:
    secs = max(0, int(secs))
    d, rem = divmod(secs, 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    out = (f"{d}d " if d else "") + (f"{h}h " if h or d else "") + f"{m}m"
    return out.strip()


def _parse_hm(text: str) -> float | None:
    t = (text or "").lower().replace("ago", "").strip().rstrip(".").strip()
    if t in ("now", "ready", "due", "just now"):
        return 0.0
    # (Dan, 12-17: '1.25h' read as 25 hours — decimals count; '1:15' = 1h 15m; a bare number = minutes)
    m = re.fullmatch(r"(\d+):(\d{1,2})", t)
    if m:
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60
    if re.fullmatch(r"\d+(?:\.\d+)?", t):
        return float(t) * 60
    total, hit = 0.0, False
    for n, u in re.findall(r"(\d+(?:\.\d+)?|\.\d+)\s*(w|d|h|m)", t):
        hit = True
        total += float(n) * {"w": 604800, "d": 86400, "h": 3600, "m": 60}[u]
    return total if hit else None


class BossTracker:
    def __init__(self, session):
        self.s = session
        self.data: dict = {}          # monster num (str) -> record
        self._pending: dict = {}      # num -> (time we gained exp with it present, the room we were in)
        self.on_change = lambda: None
        self.load()

    # ------------------------------------------------------------ storage
    @property
    def file(self) -> str:
        if BOSS_FILE_OVERRIDE:
            return BOSS_FILE_OVERRIDE
        return os.path.join(config.board_dir(self.s.settings.board), "bosses.json")

    def load(self):
        from . import jsonfile                 # (damaged: kept aside, last good copy — bug hunt 12-20)
        self.data = {k: v for k, v in jsonfile.load(self.file, note=self.s.log).items()
                     if isinstance(v, dict) and str(k).isdigit()}

    def save(self):
        from . import jsonfile                 # (flushed: a power cut can't empty your Stop boxes; hourly .bak)
        jsonfile.save(self.file, self.data, backup=True, indent=1)

    # ------------------------------------------------------------ which bosses count
    def _drop_nums(self) -> set:
        """Monsters MME says drop an item (cached per world)."""
        w = self.s.world
        if getattr(self, "_drops_for", None) is not w:
            import re
            nums = set()
            for src in (getattr(w, "gear", None) or {}, getattr(w, "items", None) or {}):
                for g in src.values():
                    nums.update(int(n) for n in re.findall(r"Monster #(\d+)", (g or {}).get("obtained", "") or ""))
            self._drops, self._drops_for = nums, w
        return self._drops

    def killable(self, mon: dict | None) -> bool:
        """Worth tracking: can be fought (not a 999-protected town NPC) and gives exp or drops something."""
        if not mon:
            return False
        ab = mon.get("abils") or {}
        if ab.get(28, 0) >= 999 or ab.get(139, 0) >= 999:
            return False                  # healers, messengers, guildmasters… can't be killed
        return (mon.get("exp") or 0) > 5 or mon["num"] in self._drop_nums()

    def rec(self, mon: dict) -> dict:
        r = self.data.setdefault(str(mon["num"]), {"name": mon["name"], "kills": []})
        r["name"] = mon["name"]
        return r

    # ------------------------------------------------------------ events
    def bosses_in_view(self):
        """Bosses in the room — and any monster you've put on the list by hand (pMUD: track anything)."""
        v = self.s.state.view
        if not v:
            return []
        out = []
        for _shown, rec in v.monsters:
            if not rec:
                continue
            if (self.data.get(str(rec["num"])) or {}).get("manual"):
                if rec not in out:
                    out.append(rec)
                continue
            b = rec if rec.get("boss") else self.s.world.boss_named(rec["name"])
            if b and b.get("boss") and b not in out and self._could_be(rec, b):
                out.append(b)
        return out

    def _could_be(self, rec, boss) -> bool:
        """A monster that only shares the boss's name (MME has a 400-exp 'dark mage' and the 2,000,000-exp 'Dark Mage';
        the game shows the small one as "small dark mage") is the boss only in one of the boss's own rooms (Dan,
        2026-12-17: a small dark mage on the Black House stairs, 200 exp, went down as 'Boss killed: Dark Mage')."""
        if rec is boss or rec.get("boss") or not boss.get("spawn_rooms"):
            return True
        here = getattr(self.s.state, "room", None)
        if not here:
            return True
        return tuple(here) in {tuple(r) for r in boss["spawn_rooms"]}

    # ------------------------------------------------------------ by hand (pMUD's Monster Stats window)
    def respawn_secs(self, num) -> float:
        """How long it takes to come back: your own figure for it, else MME's regen hours."""
        r = self.data.get(str(num), {})
        if r.get("respawn_min"):
            return float(r["respawn_min"]) * 60
        mon = self.s.world.monsters.get(int(num))
        return float((mon or {}).get("regen_h", 0) or 0) * 3600

    def track(self, mon: dict, respawn_min: float | None = None):
        r = self.rec(mon)
        r["manual"] = True
        r.pop("hidden", None)                    # (Add brings back one you'd removed)
        if respawn_min:
            r["respawn_min"] = float(respawn_min)
        self.save()
        self.on_change()

    def set_kill_time(self, mon: dict, when: float, by="set by hand"):
        """A kill you didn't see (someone else got it, or it died before you logged on)."""
        r = self.rec(mon)
        if by == "set by hand":
            r["manual"] = r.get("manual") or not mon.get("boss")
        r["last_kill"] = r["dead_since"] = when
        r.pop("check_at", None)
        r["kills"] = (r.get("kills") or [])[-49:] + [{"t": when, "by": by, "room": None}]
        r.pop("announced", None)
        self.save()
        self.on_change()

    def set_next_spawn(self, mon: dict, when: float, by="set by hand") -> bool:
        regen = self.respawn_secs(mon["num"])
        if not regen:
            return False
        self.set_kill_time(mon, when - regen, by=by)
        return True

    # ------------------------------------------------------------ shared timers (pMUD's @spawn)
    def spawn_reply(self, mon: dict) -> str:
        """'Ice Queen: dead - Next spawn: 2h 5m' / 'Ice Queen: live - Last known kill: 3h 2m ago'."""
        r = self.data.get(str(mon["num"])) or {}
        now = time.time()
        regen = self.respawn_secs(mon["num"])
        dead = r.get("dead_since")
        if dead and regen and dead + regen > now:
            return f"{mon['name']}: dead - Next spawn: {_hm(dead + regen - now)}"
        if r.get("last_kill"):
            return f"{mon['name']}: live - Last known kill: {_hm(now - r['last_kill'])} ago"
        return f"{mon['name']}: no available data"

    SPAWN_REPLY_RE = re.compile(r"^\{?\s*(.+?)\s*:\s*(dead|live)\s*-\s*(?:next\s+spawn\s*:\s*(.+?)|"
                                r"last\s+known\s+kill\s*:\s*(.+?))\s*\}?\s*$", re.I)

    def ingest_spawn_reply(self, sender: str, text: str) -> bool:
        """Another bot's answer to @spawn: learn the kill time from it (only for monsters on your list, or
        bosses). Returns True if it was one."""
        m = self.SPAWN_REPLY_RE.match((text or "").strip())
        if not m:
            return False
        mon = self.s.world.boss_named(m.group(1)) or self.s.world.identify_monster(m.group(1))
        if not mon or str(mon["num"]) not in self.data:
            return True                              # only monsters already on your list
        secs = _parse_hm(m.group(3) or m.group(4) or "")
        if secs is None:
            return True
        now = time.time()
        if m.group(2).lower() == "dead":
            if not self.set_next_spawn(mon, now + secs, by=f"from {sender}"):
                return True
        else:
            r = self.rec(mon)
            regen = self.respawn_secs(mon["num"])
            if r.get("dead_since") and regen and r["dead_since"] + regen > now:
                return True                          # by your own clock it's still down: keep it
            if not r.get("last_kill") or r["last_kill"] < now - secs - 60:
                r["last_kill"] = now - secs
                r["seen"] = now
                r.pop("dead_since", None)
                self.save()
                self.on_change()
        self.s.log(f"Timer from {sender}: {text.strip('{} ')}")
        return True

    def on_room(self, state):
        now = time.time()
        here = list(state.candidates) if state.candidates else []
        present = {b["num"] for b in self.bosses_in_view()}
        changed = False
        # (12-25: in the dark the list is a guess — the boss of a dark lair room is put on it so everyone attacks it
        #  at once; that's no sighting, and must not wipe its dead clock)
        dark_ = getattr(getattr(state, "view", None), "name", None) in ("(dark)", "(blind)")
        for mon in ([] if dark_ else self.bosses_in_view()):
            if not self.killable(mon):
                continue
            r = self.rec(mon)
            r["seen"] = now
            r["seen_room"] = list(here[0]) if len(here) == 1 else r.get("seen_room")
            r.pop("dead_since", None)
            changed = True
        # a boss we were fighting is gone after the exp came in -> killed
        for num, (t, proom) in list(self._pending.items()):
            if now - t > 90:
                del self._pending[num]
                continue
            if proom and tuple(state.room or ()) != tuple(proom):
                # we left the room (died, fled, teleported) — gone from view isn't a kill (bug hunt 11-29, deaths 3:
                # PVE 11-27 died to the hydra after its heads' exp; 'Boss killed: hydra' kept routes off it for 4 h)
                del self._pending[num]
                continue
            if num not in present and not state.in_combat:
                self.record_kill(self.s.world.monsters[num], by="you")
                try:
                    self.s.bosshunt.after_kill(num)    # pick up what it dropped (not chests)
                except AttributeError:
                    pass
                del self._pending[num]
                changed = True
        if changed:
            self.save()
            self.on_change()

    def _exp_fits(self, mon, n) -> bool:
        """Exp worth this boss: at least a tenth of what MME says it gives (a party splits it). 200 exp isn't the
        2,000,000-exp Dark Mage (Dan, 2026-12-17)."""
        want = float(mon.get("exp") or 0)
        return not n or n <= 0 or want <= 0 or n * 10 >= want

    # a boss's own death line: "The lady of the dark lets out a unearthly wail before vanishing!", "The crimson mist
    # suddenly solidifies and vanishes in a shower of blood!", or any plain one (collapses, dies…)
    BOSS_DEATH_TAIL_RE = re.compile(r"^(?:collapses|dies|falls to the ground|falls dead|breathes its last|turns to dust|"
                                    r"crumbles|disintegrates|is destroyed|[^\"]*?\bvanish(?:es|ing)\b)", re.I)

    def _death_line_kill(self, n) -> bool:
        """(Dan 12-26, phone Boss hunts: lady of the dark "should be up (due 3d 14h ago)" — 'we killed it today'.) Her
        room 15/290 is magically dark: the room list there is a guess that keeps her on it, so 'gone after the exp'
        never came, and her death line isn't one the room tracker knows. Killed three times that day (100,000 exp
        each), each hunt ended "wasn't there (someone got it first?)" and no clock was started. A boss's own death
        line in the lines just before exp worth it is the kill, whatever the room list says."""
        st, w = self.s.state, self.s.world
        mons = [m for m in (w.monsters.get(int(k)) for k in self.data if str(k).isdigit()) if m and m.get("name")]
        mons.sort(key=lambda m: -len(m["name"]))                # 'lady of the dark' before a shorter name
        rec_ = list((getattr(st, "_recent", None) or [])[-9:])     # (this exp line may not be in yet)
        if rec_ and rec_[-1][0].lower().startswith("you gain"):
            rec_ = rec_[:-1]
        for line, _used in reversed(rec_):
            low = line.strip().lower()
            if low.startswith("you gain"):
                break                                       # an earlier kill's exp: its death line isn't this one
            if not low.startswith("the ") or '"' in low:
                continue
            mon = next((m for m in mons if low.startswith("the " + m["name"].lower() + " ")
                        and self.BOSS_DEATH_TAIL_RE.match(low[len(m["name"]) + 5:])), None)
            if not mon or not self.killable(mon) or not self._exp_fits(mon, n) or not self._tracked(mon):
                continue
            self._pending.pop(mon["num"], None)
            self.record_kill(mon, by="you")
            try:
                self.s.bosshunt.after_kill(mon["num"])
            except AttributeError:
                pass
            return True
        return False

    def on_exp(self, n):
        now = time.time()
        if n and n > 0 and self._death_line_kill(n):
            return
        for mon in self.bosses_in_view():
            if self.killable(mon) and self._exp_fits(mon, n):
                self._pending[mon["num"]] = (now, self.s.state.room)
        # its death line ("The crimson mist suddenly solidifies and vanishes in a shower of blood!") already took it
        # off the room list before this exp line: count the one the exp was credited to
        b = self._tracked(getattr(self.s.state, "last_kill_rec", None))
        if b and self.killable(b) and self._exp_fits(b, n):
            self._pending[b["num"]] = (now, self.s.state.room)
        if not self._pending and n > 0:
            # 2026-12-06 hunt (Miserable PVE 12-05 22:44, Bloody Executioner by hand): a cast between rounds printed
            # *Combat Off*, which empties the room list, and no look came before "...sheds his clothes and vanishes!"
            # + 2,000,000 exp — no kill recorded, and 3 min later a Go to stopped before his (dead) room. A boss seen
            # in this room a moment ago, named in the fight lines just before the exp, and worth that much exp (a
            # party splits it: 1,000,000 each for the PvP pair) is the one it was for
            st = self.s.state
            recent = " ".join(e[0] for e in (getattr(st, "_recent", None) or [])[-9:-1]
                              if not e[0].lower().startswith("also here")).lower()
            for num, r in self.data.items():
                mon = self.s.world.monsters.get(int(num))
                if not mon or not r.get("seen") or now - r["seen"] > 120 or not self.killable(mon) \
                        or mon["name"].lower() not in recent or n * 10 < (mon.get("exp") or 0):
                    continue
                if r.get("seen_room") and st.room and tuple(r["seen_room"]) != tuple(st.room):
                    continue
                self._pending[mon["num"]] = (now, st.room)

    def _tracked(self, rec):
        """Its boss-list record: a boss, or one you've added by hand (the same test as bosses_in_view)."""
        if not rec:
            return None
        if (self.data.get(str(rec["num"])) or {}).get("manual"):
            return rec
        b = rec if rec.get("boss") else self.s.world.boss_named(rec["name"])
        return b if b and b.get("boss") and self._could_be(rec, b) else None

    def record_kill(self, mon: dict, by="you", when: float | None = None):
        when = when or time.time()
        r = self.rec(mon)
        r["last_kill"] = when
        r["dead_since"] = when
        r.pop("check_at", None)                        # its own clock now (bosshunt: no more blind checks)
        r["kills"] = (r.get("kills") or [])[-49:] + [{"t": when, "by": by,
                                                      "room": list(self.s.state.room) if self.s.state.room else None}]
        self.s.log(f"Boss killed: {mon['name']} — respawns in ~{fmt_dur(self.respawn_secs(mon['num']))}")
        if hasattr(self.s, "timeline"):
            self.s.timeline.event("boss", mon["name"])
        self.save()
        self.on_change()

    def last_contact(self, num, now=None):
        """(when, text) — the latest of: killed it, a hunt that went to check on it, seen it alive. (None, '—') if
        never. Dan, 2026-12-09: "should say when the last time we either killed them or checked on them was"."""
        now = now or time.time()
        r = self.data.get(str(num), {})
        ev = []
        if r.get("last_kill"):
            ev.append((r["last_kill"], "killed"))
        lh = r.get("last_hunt") or {}
        if lh.get("end"):
            ev.append((lh["end"], "checked — " + str(lh.get("result") or "?")))
        if r.get("seen"):
            ev.append((r["seen"], "seen alive"))
        if not ev:
            return None, "—"
        t, what = max(ev, key=lambda e: e[0])
        ago = now - t
        return t, f"{'just now' if ago < 60 else fmt_dur(ago) + ' ago'}: {what}"

    def history_text(self, num, now=None) -> str:
        """The hover on a boss's row: its last kills (with the gaps between them) and when it's due over the next few
        spawns from the last one — so a missed kill can still be worked out. Dan, 2026-12-09."""
        now = now or time.time()
        r = self.data.get(str(num), {})
        mon = self.s.world.monsters.get(int(num))
        name = (mon or {}).get("name") or r.get("name") or str(num)
        regen = self.respawn_secs(num) if mon else 0
        kills = sorted(k["t"] for k in (r.get("kills") or []) if k.get("t"))
        fmt = lambda t: time.strftime("%a %b %d %I:%M %p", time.localtime(t))
        out = [name + (f" — respawns every ~{fmt_dur(regen)}" if regen else "")]
        if kills:
            out.append("Last kills:")
            prev = None
            for t in kills[-6:]:
                gap = f"   (+{fmt_dur(t - prev)})" if prev else ""
                out.append(f"  {fmt(t)}{gap}")
                prev = t
        else:
            out.append("No kills recorded yet.")
        lh = r.get("last_hunt") or {}
        if lh.get("end"):
            out.append(f"Last hunt: {fmt(lh['end'])} — {lh.get('result', '?')}")
        if r.get("seen"):
            out.append(f"Last seen alive: {fmt(r['seen'])}")
        base = r.get("dead_since") or (kills[-1] if kills else None)
        if base and regen:
            nxt = [base + k * regen for k in range(1, 12) if base + k * regen > now - regen][:3]
            if nxt:
                out.append("Due back (from the last kill, if nobody else got it): " +
                           ", ".join(time.strftime("%I:%M %p", time.localtime(t)) for t in nxt))
        return "\n".join(out)

    def mark_alive(self, mon: dict):
        r = self.rec(mon)
        r["seen"] = time.time()
        r.pop("dead_since", None)
        self.save()
        self.on_change()

    def forget(self, num):
        """Remove from the list — and it stays off: a later kill doesn't put it back (Dan 12-21: "I dont really farm
        enough bosses to justify scrolling through 30 of them"). Its timers and kill history are kept (search + Add
        brings it back with them); Hunt goes off."""
        r = self.data.get(str(num))
        if r is None:
            return
        r["hidden"] = True
        r["hunt"] = False
        r.pop("manual", None)
        self.save()
        self.on_change()

    # ------------------------------------------------------------ status
    def status(self, num) -> tuple[str, float | None]:
        """(text, seconds until respawn — negative = overdue / None)"""
        r = self.data.get(str(num), {})
        mon = self.s.world.monsters.get(int(num))
        now = time.time()
        regen = self.respawn_secs(num)
        dead = r.get("dead_since")
        if dead and regen:
            left = dead + regen - now
            if left > 0:
                return f"dead - respawns in {fmt_dur(left)}", left
            return f"should be up (due {fmt_dur(-left)} ago)", left
        if r.get("seen"):
            return f"seen alive {fmt_dur(now - r['seen'])} ago", None
        return "no data yet", None

    STALE_SECS = 48 * 3600

    def stale(self, num, now=None) -> bool:
        """A boss that only got on the list by being killed, and has been back up for 48 h without another kill:
        you've stopped farming it, so it drops off the list (Dan, 2026-12-16: "If 48 hours goes by that i havent
        killed a boss and its been alive ... it should go away"). Ones you added by hand or tick Hunt on stay. Its
        record is kept, so the next kill puts it straight back with its history."""
        r = self.data.get(str(num)) or {}
        if r.get("manual") or r.get("hunt"):
            return False
        last = r.get("last_kill") or max((k.get("t") or 0 for k in (r.get("kills") or [])), default=0)
        if not last:
            return False
        now = now or time.time()
        return now - (last + self.respawn_secs(num)) > self.STALE_SECS

    def tracked(self) -> list:
        """Bosses on the list: killable ones you've killed lately (or added by hand / ticked Hunt on).
        Ones only ever seen alive stay out — the clock that matters starts at the kill — and ones that have been
        back up for 48 h without a kill drop off (stale)."""
        out = []
        now = time.time()
        for num, r in self.data.items():
            mon = self.s.world.monsters.get(int(num))
            if not mon or r.get("hidden"):
                continue
            if r.get("manual") or r.get("hunt") or (self.killable(mon) and (r.get("last_kill") or r.get("kills"))
                                                    and not self.stale(num, now)):
                out.append(mon)
        return out

    def search(self, q: str, limit: int = 40) -> list:
        """Monsters to add by hand, for the Bosses tab's search box: killable, in game, the name containing `q`;
        bosses first, then the most exp. One per name (a timed one beats an untimed one of the same name)."""
        q = (q or "").strip().lower()
        if not q:
            return []
        hits = [m for m in self.s.world.monsters.values()
                if q in m["name"].lower() and (m.get("in_game") or m.get("boss")) and self.killable(m)]
        hits.sort(key=lambda m: (m["name"].lower() != q, not m.get("boss"), not m.get("regen_h"),
                                 -(m.get("exp") or 0), m["name"].lower()))
        out, seen = [], set()
        for m in hits:
            if m["name"].lower() in seen:
                continue
            seen.add(m["name"].lower())
            out.append(m)
        return out[:limit]

    def tick(self):
        """Announce once when a timer comes due."""
        now = time.time()
        for num, r in self.data.items():
            mon = self.s.world.monsters.get(int(num))
            if not mon or not r.get("dead_since") or r.get("announced") == r["dead_since"]:
                continue
            regen = self.respawn_secs(num)
            if regen and now >= r["dead_since"] + regen:
                r["announced"] = r["dead_since"]
                self.s.log(f"Boss timer: {mon['name']} should be back up")
                try:
                    self.s.on_alert(f"{mon['name']} should be back up", ding=bool(r.get("hunt")))
                except TypeError:
                    self.s.on_alert(f"{mon['name']} should be back up")      # (an older one-argument hook)
                self.save()
                self.on_change()
