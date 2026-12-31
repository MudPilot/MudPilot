"""Boss hunt: when a boss you've ticked "Hunt" for is due back, step off the loop, go kill it, come back.

Like pMUD's auto-kill diversion. Once per spawn: the respawn clock comes due → if MudPilot is out
looping (not resting, not fighting) and the boss's room is within reach (Bosses tab: max steps),
it remembers the loop, walks to the boss, fights it (stop-before-boss is skipped for it), then picks
the loop up again. Not there when it arrives (someone beat you to it) → waits a little, then goes
back. Nothing is retried until the boss is killed again and its clock comes round once more.

A boss that can turn up in any of several lairs (the crimson mist: one of twelve monsters for sixteen lairs round
the Ancient Ruin) gets a sweep instead: the shortest tour through all of them, last-seen first, fighting it wherever
it shows, and only giving up after the whole round (Dan, 2026-11-02).
"""
from __future__ import annotations

import re
import time

WAIT_THERE = 25         # seconds at the spawn room before giving up on it
GIVE_UP = 600           # whole trip
SWEEP_LOOK = 3          # a sweep: seconds in each lair to see what's there before the next
SWEEP_LEG_SECS = 60     # …and this much more time for the whole trip per lair
WALK_SECS = 3           # …and this much per step of the walk there


class BossHunt:
    def __init__(self, session):
        self.s = session
        self.active = None          # {"num", "name", "room", "dead_since", "back": (path, loop), "t", "arrived"}
        self._lair_cache = {}

    # ------------------------------------------------------------ which boss, where
    def _room_for(self, mon, rec):
        # 2026-12-06 hunt: only where it comes back — a boss that wanders or comes after you dies somewhere else (Miserable
        # PVE killed the Bloody Executioner on the Northern Road 17/161, his rooms are 17/591-594; Mayor Godfrey killed at
        # 1/766): a hunt went to the kill room, "wasn't there", and booked the next look a whole respawn later
        sp = mon.get("spawn_rooms") or []
        home = {tuple(r) for r in sp} | set(self.lairs(mon))
        kills = [k for k in rec.get("kills") or [] if k.get("room") and (not home or tuple(k["room"]) in home)]
        if kills:
            return tuple(kills[-1]["room"])
        if rec.get("seen_room") and (not home or tuple(rec["seen_room"]) in home):
            return tuple(rec["seen_room"])
        return tuple(sp[0]) if sp else None

    def lairs(self, mon) -> list:
        """Every lair room this monster can spawn in (MME's lair lists)."""
        num = mon["num"]
        if num not in self._lair_cache:
            out = []
            for k, r in self.s.world.rooms.items():
                if not r.lair:
                    continue
                nums = {x.strip() for x in r.lair.split(":")[-1].split(",")}
                if str(num) in nums:
                    out.append(k)
            self._lair_cache[num] = out
        return self._lair_cache[num]

    def _tour(self, here, rooms, first=None) -> list:
        """The lairs in a short walking order (nearest next), starting with where it was last seen."""
        from .loopbuild import bfs
        w = self.s.world
        left = [r for r in rooms if r != first]
        out = [first] if first else []
        cur = first or here
        while left:
            dist = bfs(w, cur, 80) if cur else {}
            nxt = min(left, key=lambda r: dist.get(r, 10 ** 6))
            out.append(nxt)
            left.remove(nxt)
            cur = nxt
        return out

    def due(self):
        """[(mon, rec, room)] bosses ticked for hunting whose respawn time has come (not tried this spawn)."""
        b = self.s.bosses
        now = time.time()
        out = []
        for num, rec in b.data.items():
            if not rec.get("hunt"):
                continue
            mon = self.s.world.monsters.get(int(num))
            regen = b.respawn_secs(num) if mon else 0
            if not mon or not regen:
                continue
            chk = rec.get("check_at")
            if chk and now >= chk and rec.get("check_tried") != chk:
                pass                                   # a booked check (never caught it yet): look again
            elif not rec.get("dead_since") or now < rec["dead_since"] + regen or                     rec.get("hunt_tried") == rec["dead_since"]:
                continue
            room = self._room_for(mon, rec) or next(iter(self.lairs(mon)), None)
            if room:
                out.append((mon, rec, room))
        return out

    # ------------------------------------------------------------ running
    def tick(self):
        s, b, st, cfg = self.s, self.s.bot, self.s.state, self.s.settings
        if not s.telnet.connected or not s._entered:
            return
        self._loot_tick()
        if self.active:
            return self._follow_up()
        hr = getattr(s, "_hunt_resume", None)
        if hr and getattr(s, "_regroup", None) and not b.walking:
            # (12-13: the regroup is only ever cleared by walk(), so a hunt waiting on it with nothing walking
            #  waited forever — re-invite here, and the hunt starts once everyone's back or the wait runs out)
            b.regroup_hold()
        if hr and time.time() - hr["t"] > 20 and st.room and not st.in_combat and not getattr(s, "_regroup", None)                 and not getattr(b, "_planning", False)                 and not s.comeback.holding():
            # a restart that was asked to hunt (resume.json 'hunt'): once back in and the party's together
            s._hunt_resume = None
            mon = s.world.monsters.get(int(hr["num"]))
            if mon:
                # (its route worked out on the route planner's thread, like @hunt — not the window's)
                from . import bgplan
                back = (hr["back"], True) if hr.get("back") else None
                bgplan.plan(s, lambda _a: self.hunt_now(mon, back=back),
                            lambda res, err: s.log("Boss hunt: " + (res if err is None else
                                                                    f"couldn't plan it ({type(err).__name__}: {err})")),
                            after=getattr(s, "tk_after", None))
            return
        if getattr(b.x, "_following", None) and not getattr(b.x, "_own_party", False):
            # (0.8.201, party hunt: a follower is never "walking", so with the leader's @hunt on it farmed bosses on
            #  its own and walked off from the leader — the leader hunts, the party follows, like lair camp)
            return
        on_loop = cfg.boss_hunt_on and b.walking and b.path
        farming = cfg.boss_farm_on and not b.walking and not b.detour and not getattr(b, "paused", False) \
            and not str(b.status).startswith(("Stopped by you", "Hung up", "Stopped: character died"))
        if not (on_loop or farming):
            return
        if st.in_combat or st.resting or (st.view and st.view.monsters) or b.detour:
            return
        if getattr(s.comeback, "fetch", None) or s.comeback.holding():
            # (Dan, 12-29, Omni: the golem hunt set off while Tommy was still being fetched; the fetch then finished
            #  with the walk from before the hunt and left the party at the Pier. The party's together first)
            return
        if st.max_hp and st.hp_pct() < max(cfg.rest_until_hp - 5, 50):
            return                                     # not while hurt: the next rest comes first
        due = self.due()
        if not due:
            return
        here = st.room
        if not here:
            # 2026-12-06 hunt (Evolution 12-04 19:00:18, 1 s after entering the realm, a look-alike room not confirmed
            # yet): ranked from nowhere = "no route to 1/1797 from here", and the golem's next look booked 30 h off
            return                                     # a later tick, once we know where we are
        # nearest due boss first
        ranked = self._ranked_for(due, here)
        if ranked is None:
            return                                     # being worked out off the window's thread: a later tick
        for _n, mon, rec, room, route, sweep in ranked:
            rec["hunt_tried"] = rec.get("dead_since")
            if rec.get("check_at"):
                rec["check_tried"] = rec["check_at"]
            s.bosses.save()
            if route is None:
                s.log(f"Boss hunt: {mon['name']} is due, but there's no route to {room[0]}/{room[1]} from here")
                self.note(mon["num"], "didn't go — no route from here")
                self._book_check(mon, rec)
                continue
            # (2026-12-24, Dan: "hunt should always just happen. 80 isn't that far" — Tank skipped the necromancer at
            #  274 walking steps, close with a sys goto. A ticked hunt goes however far it is; no step limit.)
            origin = None if on_loop else (getattr(self, "_chain_from", None) or here)
            self._chain_from = None
            back = (b.path, b.loop) if on_loop else None
            if on_loop and not b.loop and b.after_goto is not None:
                # on the Go to back to a loop's start (the last hunt's way home): come back to the loop, not
                # that Go to (Evolution, 2026-11-06: the golem hunt took 'Go to 17/183' as home, arrived, stood)
                back = (b.after_goto, True)
            self._start(mon, rec, room, route, sweep, back, origin, "should be up")
            return

    def _rank(self, due, here) -> list:
        """[(steps, mon, rec, room, route, sweep)] for the due bosses, nearest first.
        Ordered by the plain map route (cheap); a Go to's real route (doors, keys, danger — the slow part) is worked
        out only down the list until one can be gone for: the bosses after it aren't looked at this time (still
        due, ranked again after this hunt). (Tracebacks note 11-30: a full Go to plan to every due boss.)"""
        if not here:
            return [(10 ** 6, mon, rec, room, None, []) for mon, rec, room in due]
        lvl = getattr(self.s.state, "level", None) or None
        cands = []
        for mon, rec, room in due:
            lairs = self.lairs(mon)
            sweep = self._tour(here, lairs, first=room if room in lairs else None) if len(lairs) > 1 else []
            if sweep:
                room = sweep[0]
            try:
                plain = self.s.world.route(here, room, level=lvl)
            except Exception:
                plain = None
            cands.append((len(plain) if plain is not None else 10 ** 6, mon, rec, room, sweep))
        cands.sort(key=lambda x: x[0])
        ranked = []
        for _n, mon, rec, room, sweep in cands:
            route = self._route(here, room)
            ranked.append((len(route) if route is not None else 10 ** 6, mon, rec, room, route, sweep))
            if route is not None:
                break                                  # the one it goes for
        return ranked

    RANK_KEEP = 60          # s: a ranking worked out off the window's thread is used by a tick this soon after

    def _ranked_for(self, due, here):
        """_rank, worked out on the route planner's thread (bgplan) when there's a window: on the window's thread it
        froze Evolution for 2-8 s at a time (ui_freeze.log 11-18 → 12-01: ~80 s, 'stuck 15 s in the game' twice).
        None = not ready yet — a later tick picks it up (the same bosses still due: checked again then).
        Headless (tests) it's worked out right here, as before."""
        after = getattr(self.s, "tk_after", None)
        if after is None:
            return self._rank(due, here)
        now = time.time()
        key = tuple(sorted(int(m["num"]) for m, _r, _room in due))
        got = getattr(self, "_ranked", None)
        if got and got[0] == key and now - got[1] < self.RANK_KEEP:
            self._ranked = None
            cur = {int(m["num"]): (m, r) for m, r, _room in due}
            return [(n, cur[num][0], cur[num][1], room, route, sweep) for n, num, room, route, sweep in got[2]]
        if getattr(self, "_ranking", False) or getattr(self.s.bot, "_planning", False) \
                or now - getattr(self, "_rank_failed", 0) < self.RANK_KEEP:
            return None                                # (one at a time; another route being worked out goes first)
        from . import bgplan
        self._ranking = True

        def done(res, err):
            self._ranking = False
            if err is not None:
                self._rank_failed = time.time()
                self.s.log(f"Boss hunt: working out the routes failed ({type(err).__name__}: {err})")
                return
            self._ranked = (key, time.time(), [(n, int(m["num"]), room, route, sweep)
                                               for n, m, _r, room, route, sweep in res or []])
        try:
            bgplan.plan(self.s, lambda _a: self._rank(due, here), done, after=after)
        except Exception as ex:
            done(None, ex)
        return None

    def _start(self, mon, rec, room, route, sweep, back, origin, why) -> bool:
        s, b = self.s, self.s.bot
        self.active = {"num": mon["num"], "name": mon["name"], "room": room, "dead_since": rec.get("dead_since") or 0,
                       "back": back, "from": origin, "t": time.time(), "arrived": 0,
                       "killed": 0, "sweep": list(sweep[1:]), "lairs": len(sweep), "order": list(sweep),
                       "trip": WALK_SECS * len(route)}     # (a far one — Hunt now from 263 steps — gets the walk too)
        b._boss_ok = room                              # stop-before-boss doesn't stop us at its door
        s.log(f"Boss hunt: {mon['name']} {why} — "
              + (f"leaving {back[0].title} to kill it" if back else "going to kill it")
              + f" ({len(route)} steps to {room[0]}/{room[1]})"
              + (f" — it can be in any of {len(sweep)} lairs: checking them all, nearest next" if sweep else ""))
        s.notify.send("track", f"Boss hunt: going for {mon['name']}")
        a = self.active
        try:
            s.bosses.on_change()                       # the Bosses tab's Last hunt: 'hunting it now'
        except Exception:
            pass

        def went(ok):
            if not ok and self.active is a:
                s.log("Boss hunt: couldn't start the walk" + (" — staying on the loop" if back else ""))
                self.note(a["num"], "couldn't start the walk", a["t"])
                self.active = None
        # (off the window's thread, like the bot's other Go tos — goto_bg; headless it's goto() right here)
        r = b.goto_bg(room, done=went)
        return self.active is a if r is None else bool(r)    # (None: still being worked out)

    def named(self, q):
        """The monster a name means, for hunting: of the same-named ones the one with a respawn time, then the most
        exp (MME has two 'crimson mist's — the 300k one with a 7-hour regen, and an 11k one with none)."""
        q = (q or "").strip().lower()
        w = self.s.world
        mons = [m for m in w.monsters.values() if m.get("in_game") and self.s.bosses.killable(m)]
        hits = [m for m in mons if m["name"].lower() == q] or [m for m in mons if q in m["name"].lower()]
        if not hits:
            return None
        return max(hits, key=lambda m: (bool(m.get("regen_h")), m.get("exp") or 0))

    def hunt_now(self, mon, back=None) -> str:
        """Go for it now, clock or no clock (Dan, 2026-11-03: the crimson mist, never killed by us — no clock to say
        it's due, and a Go to only walks to the nearest of its 16 lairs). Every lair it can be in, nearest
        next; back to the loop or the room you were in after. What happened, to say."""
        s, b, st = self.s, self.s.bot, self.s.state
        if self.active:
            return f"already hunting {self.active['name']}"
        here = st.room
        if not here:
            return "not sure where I am — can't plan the hunt"
        rec = s.bosses.data.get(str(mon["num"]))
        if rec is None:
            s.bosses.track(mon)
            rec = s.bosses.data.get(str(mon["num"])) or {}
        rec["hunt"] = True                             # (not caught: looked for again every respawn — _book_check)
        rec["hunt_far"] = True                         # you asked for it by name: no step limit on those looks
        s.bosses.save()
        lairs = self.lairs(mon)
        first = self._room_for(mon, rec)
        if len(lairs) > 1:
            sweep = self._tour(here, lairs, first=first if first in lairs else None)
            room = sweep[0]
        else:
            room = first or next(iter(lairs), None)
            sweep = []
        if not room:
            return f"MME doesn't say where {mon['name']} lives"
        route = self._route(here, room)
        if route is None:
            return f"no route to {mon['name']} ({room[0]}/{room[1]})"
        if back is None:
            if b.walking and b.path and b.loop:
                back = (b.path, b.loop)
            elif b.last_path is not None and b.last_loop:
                # not looping right now (stopped, on a Go to): back to the last loop after, not just this room
                # (Dan, 2026-11-03: 'finish the hunt then loop')
                back = (b.last_path, True)
        if not self._start(mon, rec, room, route, sweep, back, None if back else here, "— hunting it now"):
            return f"couldn't start the walk to {mon['name']}"
        return (f"hunting {mon['name']}: " + (f"{len(sweep)} lairs, nearest next" if sweep else
                                              f"{room[0]}/{room[1]}") + f", {len(route)} steps to the first")

    def _follow_up(self):
        s, b, st = self.s, self.s.bot, self.s.state
        a = self.active
        now = time.time()
        rec = s.bosses.data.get(str(a["num"]), {})
        if rec.get("dead_since", 0) > a["dead_since"]:
            if st.in_combat:
                return                                 # its friends first
            if not a["killed"]:
                a["killed"] = now
                cmds = [c.strip() for c in (s.settings.boss_loot_cmd or "").split(";") if c.strip()]
                if cmds:
                    s.log(f"Boss hunt: {a['name']} killed — grabbing the loot ({'; '.join(cmds)})")
                    for c in cmds:
                        s.send(c, from_bot=True)
                s.send("", from_bot=True)              # look: what it left on the floor
                return
            if now - a["killed"] < 2:
                return
            if not a.get("looted"):
                a["looted"] = True
                if self.grab_drops(a["num"]):
                    a["killed"] = now - 2              # a moment for the gets to land
                    return
            if now - a["killed"] < 4:
                return                                 # let the pick-ups land
            return self._done(f"{a['name']} killed")
        if getattr(b, "_user_stop_at", 0) > a["t"]:
            # 2026-12-06 hunt (Buddy 11-22 21:01: Hunt now Mayor Godfrey, Stop 15 s later, his own Go to Fulgore — when
            # that arrived the hunt said "the walk there stopped" and walked him back to the loop). The status check
            # below misses a Stop made while resting or followed by your own Go to: your Stop ends the hunt
            self.active = None
            b._boss_ok = None
            s.log("Boss hunt: cancelled (you stopped it)")
            self.note(a["num"], "cancelled (you stopped it)", a["t"])
            return
        on_way = b.walking or getattr(b, "_planning", False) or (st.room == a["room"] and not a["arrived"])
        if now - a["t"] > GIVE_UP + SWEEP_LEG_SECS * a.get("lairs", 0) + a.get("trip", 0) and not on_way:
            # (12-11, Buddy: 563 steps to the guardian golem with rests on the way took 38 min — the budget ran out
            #  the moment he arrived and he turned round without a look. A walk that's still going, or one that's
            #  just got there, isn't 'too long': the walk has its own stuck checks; this is for waiting about)
            return self._done("took too long")
        arr_ = getattr(b, "_arrived_dest", None)
        if not a["arrived"] and not b.walking and arr_ is not None and tuple(arr_) == tuple(a["room"]) and \
                getattr(b, "_arrived_at", 0) >= a.get("leg0", a["t"]):
            # (Dan, 12-20, Omni: Hunt now crimson mist, 16 lairs — the Go to arrived at the first one in the middle of a
            #  fight and a party rest, so 'arrived' was never set; after the rests the room tracker wasn't sure of the
            #  room any more and 20 s later "the walk there stopped" sent the party back to the loop. The Go to
            #  saying it got there is arrival enough)
            a["arrived"] = b._arrived_at
        if st.in_combat or (st.resting and getattr(b, "_rest_begun", False)):
            # (12-24, Omni: Tommy sat down at the 6th crimson mist lair, ⏩ ended the rest, and the game still said
            #  '(Resting)' — nothing stands you up but a move, and the hunt waited on that for good. Only a rest the
            #  bot is still having holds the sweep; the next leg's first step stands us up)
            return
        if (st.room == a["room"] or a["arrived"]) and not b.walking:
            if not a["arrived"]:
                a["arrived"] = now
            present = any(m["num"] == a["num"] for m in s.bosses.bosses_in_view())
            if not present and self._blind_attack(a, now):
                return
            if not present and a.get("sweep") and now - a["arrived"] > SWEEP_LOOK:
                self._sweep_next(a, f"no {a['name']} here")                    # not in this lair: the next one
                return
            if not present and now - a["arrived"] > (SWEEP_LOOK if a.get("lairs") else WAIT_THERE):
                return self._done(f"{a['name']} wasn't in any of its {a['lairs']} lairs (someone got it first?)"
                                  if a.get("lairs") else f"{a['name']} wasn't there (someone got it first?)")
        elif b.walking or getattr(b, "_planning", False):
            a["leg_t"] = now                           # 'stopped' = stood still 20 s, not 20 s since the hunt began
            #                                            (its route still being worked out — bgplan — isn't stopped)
        elif not a["arrived"] and (b.errands.active or b.errands.asking or s.trips.trip):
            a["leg_t"] = now                           # fetching what the way needs (a raft at the Pier, the bank), or
            return                                     # asking the party who has one: the walk goes on after — not
            #                                            'stopped' (Evolution, 2026-11-03; the @have ask, 2026-11-06)
        elif not a["arrived"] and now - a.get("leg_t", a["t"]) > 5:
            if str(b.status).startswith(("Stopped by you", "Hung up")):
                self.active = None                     # you took over: don't drag it back to the loop
                b._boss_ok = None
                s.log("Boss hunt: cancelled (you stopped it)")
                self.note(a["num"], "cancelled (you stopped it)", a["t"])
                return
            if now - a.get("leg_t", a["t"]) > 20:
                return self._done("the walk there stopped")

    BLIND_AFTER = 2.0       # s in a dark lair (the torch / a look first) before swinging at the boss blind

    def _blind_attack(self, a, now) -> bool:
        """Dan, 12-24: "if we're walking into a bosses room, mudpilot should automatically attempt to engage even if
        its dark" — Lady of the Dark's room: they'd walk in and stand there, nothing on the room's list. Too dark to see
        in the boss's own room: put the boss on the list, as if it had been seen, and the fight logic swings at it.
        Not there → the game's 'Your command had no effect' takes it off again (Bot._attack_no_effect) and the
        hunt's usual wait / next lair goes on. Once per room per hunt. True = just done (this tick's work)."""
        s, st = self.s, self.s.state
        v = st.view
        if v is None or getattr(v, "name", None) not in ("(dark)", "(blind)"):
            return False
        if st.room is not None and tuple(st.room) != tuple(a["room"]):
            return False
        if tuple(a.get("blind_room") or ()) == tuple(a["room"]) or now - a["arrived"] < self.BLIND_AFTER:
            return False
        mon = s.world.monsters.get(int(a["num"]))
        if not mon:
            return False
        a["blind_room"] = tuple(a["room"])
        a["arrived"] = now                             # its wait in the room counts from the swing
        if not any(r and int(r.get("num", -1)) == int(mon["num"]) for _sh, r in v.monsters):
            v.monsters = list(v.monsters) + [(mon["name"], mon)]
            st.view_seq += 1
        s.log(f"Boss hunt: too dark to see in here — attacking {mon['name']} blind (it should be here)")
        return True

    def _route(self, here, room):
        """The way there as a Go to finds it: through doors you pick or bash, or with keys it fetches on the way
        (Dan, 2026-11-03: '@hunt guardian golem' — 'no route', behind the green metal door Evolution picks)."""
        b, cfg = self.s.bot, self.s.settings
        r = b.plan_route(here, room)
        if r is None and (cfg.auto_get_items or cfg.bash_key_doors):
            r = b.keyed_route(here, room)
        return r

    def after_kill(self, num):
        """A boss killed here, on a loop or by hand (a hunt does its own): look, then pick up its drops."""
        a = self.active
        if a and int(a["num"]) == int(num):
            return
        self._loot = {"num": int(num), "t": time.time(), "looked": 0, "room": self.s.state.room}

    def _loot_tick(self):
        lt = getattr(self, "_loot", None)
        if not lt:
            return
        s, now = self.s, time.time()
        if now - lt["t"] > 30:
            self._loot = None                          # walked on / fighting on: too late
            return
        if lt.get("room") and s.state.room and s.state.room != lt["room"]:
            self._loot = None                          # walked on: its drops are a room behind (report 12-13)
            return
        if s.state.in_combat:
            return                                     # its friends first
        if not lt["looked"]:
            lt["looked"] = now
            s.send("", from_bot=True)                  # look: what it left on the floor
        elif now - lt["looked"] >= 2:
            self._loot = None
            self.grab_drops(lt["num"])

    def grab_drops(self, num) -> list:
        """Pick up what the boss drops — the items on its drop list (MME's, and what we've seen it drop) that are
        on the floor — and not chests, they're heavy (Dan, 2026-11-03: 'as opposed to having everybody get-all').
        The names sent 'get'."""
        s = self.s
        mon = s.world.monsters.get(int(num))
        v = s.state.view
        if mon and v is not None and not v.items and getattr(v, "name", None) in ("(dark)", "(blind)"):
            return self._grab_blind(mon)
        if not mon or not v or not v.items:
            return []
        ms = getattr(s.state, "move_sent_at", 0)
        if ms and time.time() - ms < 4 and ms > (v.t or 0) and any(e[0] == "move" for e in (s.state.pending or [])):
            return []           # (report 12-13: 'sw', then 'get tattered scroll' — this floor is the room we just left)
        try:
            names = {n.lower() for n, _p in s.combatlog.mme_drops(mon)}
            names |= {n.lower() for n in (s.combatlog.seen_drops(mon["name"])[1] or {})}
        except Exception:
            names = set()
        got = []
        from .gamestate import coin_kind
        for _q, name in v.items:
            nm = name.lower().strip()
            if not nm or "chest" in nm or nm in got:
                continue
            # (shop_bank hunt, 2026-12-06: Miserable 12-05 picked up the slave-master's, guardian golem's and Bloody
            #  Executioner's silver and copper, then dropped them the same second — his cash rules skip both. Coins are
            #  the loot's job (cash rules, encumbrance); an item rule's 'never' / 'drop' (the usual junk) is never got)
            rule = s.bot.item_rule(name)
            if coin_kind(nm) or ((rule.get("never") or (rule.get("drop") and not rule.get("get")))
                                 and nm not in s.bot.errands.wanted()):
                continue
            if any(nm == d or nm.rstrip("s") == d or nm == d + "s" for d in names):
                s.send(f"get {name}", from_bot=True)
                got.append(nm)
        if got:
            s.log(f"Boss hunt: picking up what {mon['name']} dropped — {', '.join(got)}")
        return got

    def _grab_blind(self, mon) -> list:
        """(Dan 12-26: "Are the guys trying to pickup the robes she drops every time she dies? That's the whole reason
        we do this") Lady of the dark's room is magically dark — no light shows the floor — so 'what's on the floor'
        was always empty and her black diamond and robes were left there. In a dark room, 'get' each thing on its drop
        list by name; what isn't there just gets "You don't see …"."""
        s = self.s
        try:
            names = [n for n, _p in s.combatlog.mme_drops(mon)]
            names += [n for n in (s.combatlog.seen_drops(mon["name"])[1] or {}) if n.lower() not in
                      {x.lower() for x in names}]
        except Exception:
            names = []
        from .gamestate import coin_kind
        got = []
        for name in names:
            nm = name.lower().strip()
            if not nm or "chest" in nm or "portal" in nm or coin_kind(nm) or nm in got:
                continue
            rule = s.bot.item_rule(name)
            if (rule.get("never") or (rule.get("drop") and not rule.get("get"))) and nm not in s.bot.errands.wanted():
                continue
            s.send(f"get {name}", from_bot=True)
            got.append(nm)
        if got:
            s.log(f"Boss hunt: too dark to see the floor — trying for what {mon['name']} drops: {', '.join(got)}")
        return got

    def _book_check(self, mon, rec):
        """Not caught (not there, too far, no way): look again one respawn later, and again after that, till it's
        caught at home and its own clock takes over (Dan, 2026-11-03: the crimson mist, 7 h — 'keep checking every
        7 hours, it'll catch it home eventually')."""
        regen = self.s.bosses.respawn_secs(mon["num"])
        if not regen:
            return
        rec["check_at"] = time.time() + regen
        self.s.bosses.save()
        mins = regen / 60
        self.s.log(f"Boss hunt: looking for {mon['name']} again in "
                   + (f"{mins / 60:.0f} h" if mins >= 90 else f"{mins:.0f} min"))

    def _reachable(self, room) -> bool:
        """A way to this lair with what we carry, keeping out of avoided areas — no keys or items to fetch first."""
        s, b, st = self.s, self.s.bot, self.s.state
        here = st.room
        if not here:
            return True
        try:
            avoid = b.avoid_for(room, here) or None
            have = b.held_items() or set()
            return s.world.route(here, room, level=b.route_level(), avoid=avoid, have=have) is not None or \
                s.world.route(here, room, level=b.route_level(), have=have) is not None and \
                (getattr(s.settings, "avoid_mode", "ask") or "ask").lower() == "allow"
        except Exception:
            return True

    def _sweep_next(self, a, why):
        """On to the next lair of a sweep. One we can't get to (12-24, Omni: crimson mist's 3/611 — "only through Black
        Wasteland" — ended the hunt with 8 of 16 lairs unchecked) is passed over for the one after it."""
        s, b, now = self.s, self.s.bot, time.time()
        if self.active is not a:
            return
        if not a.get("sweep"):
            return self._done(f"{a['name']} wasn't in any lair it could get to (someone got it first?)")
        nxt = a["sweep"].pop(0)
        if not self._reachable(nxt):
            # (12-24, Omni: 3/611 needs the dragon key — nobody carried one, so the Go to set off farming the five
            #  fangs to make one, round and round the Ancient Ruin. A hunt never fetches anything for one lair)
            a.setdefault("skipped", []).append(nxt)
            return self._sweep_next(a, f"{nxt[0]}/{nxt[1]} needs something we don't carry, skipping it")
        a.update(room=nxt, arrived=0, leg_t=now, leg0=now)
        b._boss_ok = nxt
        done_n = a["lairs"] - len(a["sweep"])
        s.log(f"Boss hunt: {why} — lair {done_n} of {a['lairs']}: {nxt[0]}/{nxt[1]}")

        def after(ok, a=a, nxt=nxt):
            if ok or self.active is not a:
                return
            a.setdefault("skipped", []).append(nxt)
            self._sweep_next(a, f"can't get to {nxt[0]}/{nxt[1]}, skipping it")
        b.goto_bg(nxt, done=after)

    WALK_RETRIES = 3        # a walk there that broke before arriving: looked for again soon, this many times
    WALK_RETRY_SECS = 15 * 60

    def _done(self, why):
        s, b = self.s, self.s.bot
        a, self.active = self.active, None
        b._boss_ok = None
        self.note(a["num"], why.replace(a["name"], "", 1).strip(" —") or why, a["t"])
        rec = s.bosses.data.get(str(a["num"]))
        if rec is not None and not a.get("killed") and rec.get("hunt"):
            mon = s.world.monsters.get(int(a["num"]))
            walk_broke = not a.get("arrived") and why in ("the walk there stopped", "took too long")
            if mon and walk_broke and rec.get("walk_fails", 0) < self.WALK_RETRIES:
                # (Dan, 12-29, Omni: a comeback cut into the golem walk and the hunt booked its next look a whole
                #  respawn on — 100 h. It never got there, so nothing was learned: try again soon, a few times)
                rec["walk_fails"] = rec.get("walk_fails", 0) + 1
                rec["check_at"] = time.time() + self.WALK_RETRY_SECS
                s.bosses.save()
                s.log(f"Boss hunt: trying for {mon['name']} again in {self.WALK_RETRY_SECS // 60} min "
                      f"(the walk didn't get there)")
            elif mon:
                rec.pop("walk_fails", None)
                self._book_check(mon, rec)
        elif rec is not None:
            rec.pop("walk_fails", None)
        if s.state.dead or getattr(b, "_death_at", 0) > a["t"]:
            return                                     # died on the way: nothing restarts by itself
        if not a.get("back"):
            nxt = self.due()
            if nxt:
                self._chain_from = a.get("from")
                s.log(f"Boss hunt: {why} — next: {nxt[0][0]['name']}")
                return                                 # the next tick takes the next due boss
            fr = a.get("from")
            if fr and s.state.room != fr:
                s.log(f"Boss hunt: {why} — back to where I was ({fr[0]}/{fr[1]})")
                b.goto_bg(fr)
            else:
                s.log(f"Boss hunt: {why}")
            return
        mp, loop = a["back"]
        s.log(f"Boss hunt: {why} — back to {mp.title}")
        if b.walking:
            b.stop("Boss hunt over")
        here = s.state.room
        if here and mp.resolved and mp.steps and mp.steps[0].room and not any(x.room == here for x in mp.steps):
            # far off it: a Go to its start, then the loop — the way back can be through doors you pick (Evolution,
            # 2026-11-03: back from the guardian golem's room, 154 steps, the loop's own way back had no route
            # through the locked doors — 'lost and no route back to the path', sitting there)
            # (off the window's thread — goto_bg; no way there → the loop's own way back, as before)
            b.goto_bg(mp.steps[0].room, then=mp, done=lambda ok: ok or b.start_path(mp, loop=loop, checked=True))
            return
        b.start_path(mp, loop=loop, checked=True)

    def user_cancel(self, why):
        """You picked a loop or path while a hunt was on (Dan, 12-25, Omni: Hunt now giant two-headed troll from its own
        room, Loop 8 s later — the loop's walking read as 'still on the way there' and the hunt never ended: 'already
        hunting' 90 min on). The hunt stands down; a boss with no clock yet gets its next look booked a respawn on,
        so it's still looked for."""
        a, self.active = self.active, None
        if not a:
            return
        s = self.s
        s.bot._boss_ok = None
        s.log(f"Boss hunt: {a['name']} — cancelled ({why})")
        self.note(a["num"], f"cancelled ({why})", a["t"])
        rec = s.bosses.data.get(str(a["num"]))
        mon = s.world.monsters.get(int(a["num"]))
        if rec is not None and mon and rec.get("hunt") and not rec.get("dead_since") and \
                (rec.get("check_at") or 0) <= time.time():
            self._book_check(mon, rec)

    def note(self, num, result, started=None):
        """What the last hunt for this boss did, for the Bosses tab's Last hunt column (Dan, 2026-12-07: "if I
        didn't click it I would never know that it went" — the guardian golem hunt that found nothing)."""
        rec = self.s.bosses.data.get(str(num))
        if rec is None:
            return
        now = time.time()
        rec["last_hunt"] = {"t": started or now, "end": now, "result": str(result)[:120]}
        self.s.bosses.save()
        try:
            self.s.bosses.on_change()
        except Exception:
            pass

    def last_text(self, num, now=None) -> str:
        """'2h 5m ago — wasn't there (someone got it first?)', 'on the way now', or '—'."""
        from .bosses import fmt_dur
        a = self.active
        if a and int(a["num"]) == int(num):
            return "hunting it now" + (f" (lair {a['lairs'] - len(a.get('sweep') or [])} of {a['lairs']})"
                                       if a.get("lairs", 0) > 1 else "")
        lh = (self.s.bosses.data.get(str(num)) or {}).get("last_hunt")
        if not lh:
            return "—"
        ago = (now or time.time()) - lh.get("end", lh.get("t", 0))
        return f"{'just now' if ago < 60 else fmt_dur(ago) + ' ago'} — {lh.get('result', '?')}"

    def next_due(self):
        """(boss name, seconds until it's due) for the soonest ticked boss."""
        b = self.s.bosses
        best = None
        for num, rec in b.data.items():
            mon = self.s.world.monsters.get(int(num))
            regen = b.respawn_secs(num) if mon else 0
            if not rec.get("hunt") or not mon or not regen:
                continue
            if rec.get("check_at"):
                left = rec["check_at"] - time.time()
            elif rec.get("dead_since"):
                left = rec["dead_since"] + regen - time.time()
            else:
                continue
            if best is None or left < best[1]:
                best = (mon["name"], left)
        return best

    def reset(self, why=""):
        self.active = None
