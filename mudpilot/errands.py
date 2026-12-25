"""Get what a path needs before walking it — like MegaMUD going after Thrag's keys.

A path (or Go to) needs keys and items its doors ask for in MME: "(Key: 475)", "(Item: 191)".
When one is missing, MudPilot looks up where MME says it comes from:
  - dropped by a monster  → walk to its room, kill it (it keeps coming back if it respawns),
                            pick the item up
  - sold in a shop        → walk there and buy it
and when everything is in hand it walks the path it was asked to. Quest/scripted items
(MME "Textblock") can't be fetched automatically; MudPilot says so and stops.
Tolls: the gate wants cash. If you're short MudPilot says how much and stops.
"""
from __future__ import annotations

import re
import time
from types import SimpleNamespace

WAIT_MINS = 20            # give up on a monster that hasn't dropped the item after this long in its room
WALK_MINS = 30            # give up on the errand when the walk to its item room hasn't got there in this long
SHOP_TRIES = 3
ASK_SECS = 15             # how long the party gets to answer '@have log raft'
RECENT_HAVE_SECS = 600    # a 'yes' to @have this recent fills in for an answer the game lost
REASKS = 2                # questions nobody answered are asked again this many times
GIVE_TRIES = 2            # a member too heavy to take the raft: this many more tries after they drop coins
ROOM_SECS = 8             # ...giving them this long to drop and re-read their pack
NO_RE = re.compile(r"\b(?:no|not|none|nope|don'?t|doesn'?t)\b", re.I)
# what the game says back to the leader's buy-and-hand-over (Evolution, 2026-11-09: 'You cannot afford wooden
# skiff.' then 'You don't have wooden skiff to give!' — and it logged 'Gave a wooden skiff to Revolution')
AFFORD_RE = re.compile(r"\byou cannot afford\b", re.I)
NOGIVE_RE = re.compile(r"\byou don'?t have (.+?) to give\b", re.I)
GAVE_RE = re.compile(r"\byou (?:give|(?:just )?gave) (.+?) to (\w+)", re.I)   # 'You give…' / 'You just gave log raft to Capra.'
# the game's own line for it, at the start (after a prompt) — not someone's chat that has the words in it
GAVE_LINE_RE = re.compile(r"(?:^|\]:)\s*You (?:give|just gave) (.+?) to (\w+)\.?\s*$", re.I)
GIVEN_HAVE_SECS = 1800  # one we handed a member counts as theirs this long (they may drop it — the next round asks)


class Errands:
    def __init__(self, bot):
        self.bot = bot
        self.active = None       # {"todo": [step], "then": (mp, loop), "started": t}
        self.asking_key = None   # '@have <key>' to the party before going after a key (_from_party)
        self.asking = None       # party '@have' round: {"mp", "loop", "picks", "q": {member: [num]}, "ans", "t"}
        self.party_boats = False  # the party carries rafts (a raft @have round): '@stash' on the next loop
        self._rounds = {}        # path title -> (rounds asked, when)
        self.giving_up = None    # (why, mp, after, target): a walk that won't go — bot.give_up on the next tick
        self.given_to = {}       # (member lower, item) -> when we handed them one (12-11: not asked '@have' again)
        self.known_have = {}     # (member lower, item) -> (has it, when): '@have' answers, for routing a party (0.8.190)

    @property
    def s(self):
        return self.bot.s

    # ------------------------------------------------------------ planning
    def source_for(self, num, toward=None, extra=(), frm=None, near=None, without=(), _depth=0):
        """Best way to get item #num: {"kind": shop / ask / monster, "room", "what", maybe "cmd" / "summon"} or None.
        Every room of every source counts (MME's raft shop is both Arlysia's docks and Silvermere's pier — taking
        the first sent a raft run 236 rooms to Arlysia); with a destination, by the whole detour there and on.
        extra: items fetched before this one (the gate key's statue is past the bloodstone orb's door).
        without: items still to be fetched — never assumed in hand on the way to this one."""
        w = self.s.world
        g = w.gear.get(num) if getattr(w, "gear", None) else None
        here = frm or self.bot.st.room
        cands = []                                   # (kind, room, what, extra)
        for m in re.finditer(r"(Shop|Monster) #(\d+)(?:\(([\d.]+)%\))?", (g or {}).get("obtained", "")):
            kind, n, pct = m.group(1), int(m.group(2)), m.group(3)
            if kind == "Shop":
                sh = w.shops.get(n, {})
                empty = getattr(self, "_empty_shops", None) or {}
                for rm in sh.get("rooms") or []:
                    if time.time() - empty.get((num, tuple(rm)), 0) < 1800:
                        continue                     # out of stock a moment ago (0.8.201, bug hunt)
                    try:
                        price = self.s.trips.price(num, sh.get("markup"))   # (its markup: shops differ, p:errands)
                    except Exception:
                        price = None
                    cands.append(("shop", tuple(rm), f"sold: {sh.get('name') or f'shop #{n}'} ({rm[0]}/{rm[1]})",
                                  {"price": price} if price else {}))
            else:
                mon = w.monsters.get(n) or {}
                what = f"drop: {mon.get('name') or f'monster #{n}'}" + (f" {pct}%" if pct else "")
                tsf = getattr(self.bot, "_fight_too_strong", None)
                est = tsf([mon], here=False) if (mon and callable(tsf)) else 0
                if isinstance(est, (int, float)) and est > 0:
                    # (0.8.223, m149 N1: an L10 sent to kill Sheriff Lionheart for the jail key — not a fight to plan)
                    self.__dict__.setdefault("too_strong", {})[num] = (mon.get("name") or f"monster #{n}", est)
                    continue
                spawns = [tuple(rm) for rm in mon.get("spawn_rooms") or []]
                if spawns and not mon.get("boss"):
                    # 0.8.227.10 (Dan: "the loop… long enough to never wait on regen should be across the board for
                    # anything it needs to farm — black serpent key, black star key etc."): its lairs count too, so
                    # the farm loop is long enough that it never stands waiting for one room to refill
                    ref = tuple(near or here or (0, 0))
                    extra_ = [tuple(k) for k in w.lair_rooms(n) if tuple(k) not in spawns]
                    spawns = self._near_lairs(spawns + extra_, ref, here, num, extra, without)
                for rm in spawns:
                    cands.append(("monster", tuple(rm), what, {}))
                if not mon.get("spawn_rooms") and not (getattr(w, "summons", {}) or {}).get(n):
                    # no spawn room in MME, but lairs that spawn it (dark cultists: the regen rooms round the
                    # Black House door) — the nearest few; else hunt it where we need its drop
                    ref = tuple(near or here or (0, 0))
                    # (0.8.227.10, Dan: "build itself a path with regen rooms where it's never waiting for mobs to
                    #  regen… if 3 rooms is enough great, if it's 10 then loop 10": up to 12, nearest first — the
                    #  farm tour keeps the ones close together)
                    lairs = self._near_lairs(w.lair_rooms(n), ref, here, num, extra, without)
                    for rm in lairs:
                        cands.append(("monster", tuple(rm), what + " (its lair)", {}))
                    if not lairs and near:
                        cands.append(("monster", tuple(near), what + " (wanders)", {"roam": True}))
                for rm, trig in (getattr(w, "summons", {}) or {}).get(n, []):
                    # nothing lives there until you call it up: 'touch statue' at the Black Steel Gate (gate key)
                    cands.append(("monster", tuple(rm), what, {"summon": trig}))
        stash = getattr(self.bot, "stash", None)
        if stash and num in stash.stashed() and stash.room():
            # our own, hidden at the loop (Dan, 2026-11-05: reuse them rather than rebuying — they're heavy)
            r = stash.room()
            cands.append(("stash", r, f"stashed at {r[0]}/{r[1]}", {}))
        seen_tr = set()
        for a in (getattr(w, "npc_gives", {}) or {}).get(num, []):
            if not w.req_ok(SimpleNamespace(req=a["req"]), self.bot.st.level or None, self.bot.held_items()):
                # 12-21 (Dan: "the glowing key is made by sleazy shopkeeper with an opal brooch that captain of the guard
                # drops"): a trade that only lacks items — fetch them first (the party's, else their own source), then
                # ask. The chain's whole walk is this source's cost
                tk_ = (a.get("cmd"), tuple(a.get("room") or ()), tuple((a.get("req") or {}).get("items") or ()))
                if tk_ not in seen_tr:
                    seen_tr.add(tk_)
                    tr = self._trade_cand(num, a, here, near, extra, without, _depth)
                    if tr:
                        cands.append(tr)
                continue
            its_ = list(dict.fromkeys((a.get("req") or {}).get("items") or []))
            # (a trade you already hold the items for: still one that waits for its NPC to be there — _trade_ready)
            cands.append(("ask", tuple(a["room"]), f"'{a['cmd']}' at {a['room'][0]}/{a['room'][1]}",
                          {"cmd": a["cmd"], **({"trade": its_, "npc": a.get("monster")} if its_ else {})}))
        if not cands:
            return None
        lvl = self.bot.route_level()
        avoid = self.bot.avoid_set() or None          # a fetch never walks you through an avoided area
        if avoid and here and tuple(here) in avoid:
            # already inside it: walk out the short way, as a Go to does (Dan, 2026-11-09: Miserable in the
            # Negative Power Plane — 'no known place to get' the golden lion key the floating key drops)
            avoid = None
        have = set(self.bot.held_items() or set()) | set(extra)
        best = self._rank(cands, here, toward, num, lvl, avoid, have)
        if best is None and here and (self.s.settings.auto_get_items or self.s.settings.bash_key_doors):
            # nothing in reach with the keys you carry — you're behind a door you pick (Evolution, 2026-11-03, in the
            # guardian golem's rooms: 'no known place to get' a log raft): as a Go to plans it, through those doors
            best = self._rank(cands, here, toward, num, lvl, avoid,
                              (set(self.bot.every_item()) | set(extra)) - set(without) - {num})
            # (never the item being fetched itself: the way to the rope shop went down Storm Mountain's rope exits, the red
            #  rock key's lair is behind its own key door — m1617 #3)
        if not best:
            return None
        if best[1] == "monster" and not best[4].get("summon") and not best[4].get("roam") and not (w.monster_names.get(re.sub(r"^drop:\s*|\s+[\d.]+%|\s*\(its lair\)$", "", best[3]).strip().lower())
                     or {}).get("boss"):
            # (any monster with more than one room to find it in — its spawn rooms and lairs — not just lair-only ones)
            # 0.8.227.10 (Dan: "why is miserable pvp stopped walking… it just needs to hunt for a key"): the black
            # serpent key's dark monks have no spawn room in MME, only lairs — it walked to one, killed the one monk
            # there and stood waiting up to 20 min for that lair to fill, Idle. Go round all of them instead
            lairs = [r for k_, r, wh_, _x in cands if k_ == "monster" and wh_ == best[3]]
            try:
                from .board_fixes import farm_rooms
                fixed = farm_rooms(w, w.item_name(num))
            except Exception:
                fixed = None
            if fixed and set(fixed) & set(lairs):
                fixed = [r for r in fixed if r in lairs] or fixed
                near_ = w.dist_map(here, max_dist=400) if here and hasattr(w, "dist_map") else {}
                i0 = min(range(len(fixed)), key=lambda i: (near_ or {}).get(fixed[i], 10 ** 6))
                tour = fixed[i0:] + fixed[:i0]
                mon = w.monster_names.get(re.sub(r"^drop:\s*|\s+[\d.]+%|\s*\(its lair\)$", "", best[3]).strip().lower())
                return {"num": num, "kind": "farm", "key": None, "room": tour[0], "rooms": tour, "dist": best[5],
                        "what": f"hunt {(mon or {}).get('name') or 'its dropper'} round its {len(tour)} set rooms "
                                f"for the {w.item_name(num)}", "mon": mon, "drop": best[3]}
            if len(lairs) > 1:
                tour, left = [best[2]], [r for r in lairs if r != best[2]]
                while left:
                    d_ = w.dist_map(tour[-1], max_dist=self.LAIR_HOP) if hasattr(w, "dist_map") else {}
                    nxt = min(left, key=lambda k: (d_ or {}).get(k, 10 ** 6))
                    if (d_ or {}).get(nxt, 10 ** 6) > self.LAIR_HOP:
                        break                        # (the rest are far off: not part of this round)
                    tour.append(nxt)
                    left.remove(nxt)
                mon = w.monster_names.get(re.sub(r"^drop:\s*|\s+[\d.]+%|\s*\(its lair\)$", "", best[3]).strip().lower())
                if len(tour) > 1:
                    return {"num": num, "kind": "farm", "key": None, "room": tour[0], "rooms": tour, "dist": best[5],
                            "what": f"hunt {(mon or {}).get('name') or 'its dropper'} round {len(tour)} of its rooms "
                                    f"for the {w.item_name(num)}", "mon": mon, "drop": best[3]}   # (drop: its %, for _item_cost)
                # (review 8, 2026-11-29: every other lair farther than LAIR_HOP — a 'tour' of one room stood in it up to
                #  45 min, 'Idle at one lair'. One room is the plain monster wait: fight it there, 20 min cap)
        return {"num": num, "kind": best[1], "room": best[2], "what": best[3], "dist": best[5], **best[4]}

    TRADE_DEPTH = 2          # a trade's item that itself comes from a trade: this deep, no more
    NPC_WAIT_MINS = 15       # at the trading NPC's room and he isn't there: wait this long for him (else say when)

    def _trade_cand(self, num, a, here, near, extra, without, depth):
        """12-21 (Dan: "I was trying to goto dark-elf archmage, it wouldn't go because nobody had a glowing key. The
        glowing key is made by sleazy shopkeeper with an opal brooch that captain of the guard drops"): an NPC trade
        ('ask shopkeeper brooch' at 8/486) whose only lack is items. A source_for candidate whose extra carries the
        fetches to do first ("chain": the party's hand-over, else each item's own source — the captain of the guard
        at 8/530), "pre_dist" (the walk round them to the NPC, None = just here → NPC) and "fight" (a kill on the
        way: ranks with monster sources). None when an item can't be had (too strong, no source, out of reach)."""
        w, bot = self.s.world, self.bot
        req = a.get("req") or {}
        items = list(dict.fromkeys(req.get("items") or []))
        if not items or num in items or depth >= self.TRADE_DEPTH or not a.get("room"):
            return None
        busy = self.__dict__.setdefault("_trading", set())
        if num in busy or busy & set(items):
            return None                               # (a trade that needs what it's for, round the loop)
        held = set(bot.held_items() or set()) | set(extra)
        if not w.req_ok(SimpleNamespace(req=req), bot.st.level or None, held | set(items)):
            return None                               # (level / quest flag / cash: not an errand's to fetch — _ask_why)
        room = tuple(a["room"])
        need = [i for i in items if i not in held]
        mh = getattr(bot, "_member_has", None)
        party = [i for i in need if callable(mh) and mh(i)]
        walk = [i for i in need if i not in party]
        steps, at, pre, fight, got = [], (tuple(here) if here else None), 0, False, set(held)
        busy.add(num)
        try:
            for i in party:
                # a member carries it (party sync kit / an '@have' yes): handed over where we stand — its own source
                # stays as the step, so a hand-over that never comes still gets one ('_from_party' asks first)
                src = self.source_for(i, None, got, at, near=near, without=set(without) | set(walk),
                                      _depth=depth + 1)
                steps.append(dict(src, dist=0, party_has=True) if src else
                             {"num": i, "kind": "party", "room": None, "what": "from the party", "dist": 0})
                got.add(i)
            for k, i in enumerate(walk):
                last = k == len(walk) - 1
                src = self.source_for(i, room if last else None, got, at, near=near,
                                      without=set(without) | set(walk[k + 1:]), _depth=depth + 1)
                if not src:
                    return None
                steps.append(src)
                pre += float(src.get("dist") or 0)
                fight = fight or src.get("kind") in ("monster", "farm") or bool(src.get("fight"))
                if src.get("room"):
                    at = tuple(src["room"])
                got.add(i)
        finally:
            busy.discard(num)
        names = " and ".join(w.item_name(i) for i in items)
        return ("ask", room, f"'{a['cmd']}' at {room[0]}/{room[1]} with the {names}",
                {"cmd": a["cmd"], "trade": items, "npc": a.get("monster"), "chain": steps,
                 "pre_dist": pre if walk else None, "fight": fight})

    def _expand(self, src, ask_party=True):
        """A source as errand steps: a trade's fetches first (each dropped if the traded item turns up — 'key'), then
        the ask. ask_party: a soft '@have' for the traded item itself in front (someone may carry a glowing key)."""
        chain = src.get("chain") if src else None
        if not chain:
            return [src]
        num = src["num"]
        ask = {k: v for k, v in src.items() if k != "chain"}
        out = []
        me = (self.s.settings.my_name or "").lower()
        if ask_party and [n for n in (self.s.state.party or {}) if n.lower() != me]:
            out.append({"num": num, "kind": "party", "soft": True, "key": num, "room": None,
                        "what": "from the party", "dist": 0})
            ask["party_done"] = True                  # (asked by the step in front)
        for st_ in chain:
            for x in self._expand(st_, ask_party=False):
                out.append(dict(x, key=x.get("key") or num))
        out.append(ask)
        return out

    @staticmethod
    def _an(name):
        return ("an " if (name or "x")[:1].lower() in "aeiou" else "a ") + (name or "?")

    def _get_where(self, i):
        """'drops from the captain of the guard, 8/530' (+ why it won't do) — where item #i comes from, for a reason."""
        w, bot = self.s.world, self.bot
        ob = ((getattr(w, "gear", None) or {}).get(i) or {}).get("obtained") or ""
        bits = []
        for m in re.finditer(r"(Shop|Monster) #(\d+)(?:\(([\d.]+)%\))?", ob):
            n = int(m.group(2))
            if m.group(1) == "Shop":
                sh = w.shops.get(n) or {}
                rm = (sh.get("rooms") or [None])[0]
                bits.append(f"sold at {sh.get('name') or f'shop #{n}'}" + (f", {rm[0]}/{rm[1]}" if rm else ""))
                continue
            mon = w.monsters.get(n) or {}
            nm = mon.get("name") or f"monster #{n}"
            nm = nm if nm[:1].isupper() else f"the {nm}"
            rm = (mon.get("spawn_rooms") or [None])[0]
            b_ = f"drops from {nm}" + (f", {rm[0]}/{rm[1]}" if rm else "") + \
                (f" ({m.group(3)}%)" if m.group(3) and float(m.group(3)) < 100 else "")
            tsf = getattr(bot, "_fight_too_strong", None)
            est = tsf([mon], here=False) if (mon and callable(tsf)) else 0
            if isinstance(est, (int, float)) and est > 0:
                b_ += f" — too strong for you, ~{est:.0f} damage"
            bits.append(b_)
        if not bits:
            a = ((getattr(w, "npc_gives", None) or {}).get(i) or [None])[0]
            if a:
                bits.append(f"'{a['cmd']}' at {a['room'][0]}/{a['room'][1]}")
            elif hasattr(w, "npc_holder") and w.npc_holder(i):
                bits.append(f"{w.npc_holder(i)} has it")
        if not bits:
            return "nowhere known to get one"
        out = "; or ".join(bits[:2])
        if not any("too strong" in b_ for b_ in bits):
            try:
                if not self.source_for(i):
                    out += " — not reachable from here"
            except Exception:
                pass
        return out

    def trade_why(self, num):
        """For an item an NPC trades for items: 'glowing key: ask the sleazy shopkeeper (8/486) with an opal brooch
        (drops from the captain of the guard, 8/530)' — what's missing and where it comes from. None if no such trade."""
        w, bot = self.s.world, self.bot
        held = set(bot.held_items() or set())
        for a in (getattr(w, "npc_gives", None) or {}).get(num) or []:
            items = list(dict.fromkeys((a.get("req") or {}).get("items") or []))
            if not items or num in items:
                continue
            mon = w.monsters.get(a.get("monster")) or {}
            who = mon.get("name") or "the NPC"
            who = who if who[:1].isupper() else f"the {who}"
            rm = a.get("room") or ("?", "?")
            need = [i for i in items if i not in held] or items
            parts = [f"{self._an(w.item_name(i))} ({self._get_where(i)})" for i in need]
            return f"{w.item_name(num)}: ask {who} ({rm[0]}/{rm[1]}) with " + " and ".join(parts)
        return None

    def _npc_left(self, num):
        """(seconds till NPC #num is back — None if not known, how often it respawns — 0 if not known)."""
        bt = getattr(self.s, "bosses", None)
        mon = self.s.world.monsters.get(num) or {}
        regen = 0.0
        try:
            regen = float(bt.respawn_secs(num)) if bt else 0.0
        except Exception:
            regen = 0.0
        regen = regen or float(mon.get("regen_h") or 0) * 3600
        r = ((getattr(bt, "data", None) or {}).get(str(num)) or {}) if bt else {}
        dead = r.get("dead_since") or r.get("last_kill")
        if dead and regen and dead + regen > time.time():
            return dead + regen - time.time(), regen
        return None, regen

    def _trade_ready(self, cur, now) -> bool:
        """At the trading NPC's room: the items in hand and the NPC here? True = holding (waiting / gave up)."""
        bot, st, w = self.bot, self.bot.st, self.s.world
        have = bot.held_items() or set()
        missing = [i for i in cur.get("trade") or [] if i not in have]
        r = w.room(cur["room"])
        where = f"{r.name if r else 'the room'} ({cur['room'][0]}/{cur['room'][1]})"
        if missing:
            t0 = cur.setdefault("trade_inv", now)
            if t0 == now:
                bot.send("i")
            if now - t0 < 6:
                bot.status = f"Checking the pack for the {', '.join(w.item_name(i) for i in missing)}"
                return True
            return self._give_up(f"Stopped: '{cur['cmd']}' at {where} needs the "
                                 f"{', '.join(w.item_name(i) for i in missing)}, and it isn't in your pack")
        npc = w.monsters.get(cur.get("npc")) or {}
        name = (npc.get("name") or "").lower()
        v = st.view
        if not name or v is None or getattr(v, "name", "") in ("(dark)", "(blind)"):
            return False                              # (can't tell who's here: just ask)
        if now - ((self.active or {}).get("at") or now) < 1.5 and not cur.get("npc_gone"):
            return True                               # (just arrived: the room's 'Also here' first)
        if any(name == (sh or "").lower() or name in (sh or "").lower() or (rec or {}).get("num") == cur.get("npc")
               for sh, rec in (v.monsters or [])):
            if cur.pop("npc_gone", None):
                bot.log(f"The {npc.get('name')} is back — trading")
            return False
        left, regen = self._npc_left(cur.get("npc"))
        every = f"he respawns every ~{max(1, round(regen / 60))} min" if regen else "when he respawns isn't known"
        if regen >= 3600:
            every = f"he respawns every ~{regen / 3600:.0f} h"
        due = time.strftime("%H:%M", time.localtime(now + left)) if left is not None else None
        nm = npc.get("name") or "NPC"
        nm = nm if nm[:1].isupper() else f"the {nm}"
        t0 = cur.setdefault("npc_gone", now)
        cap = min(self.NPC_WAIT_MINS * 60, left + 90) if left is not None else self.NPC_WAIT_MINS * 60
        if t0 == now:
            bot.send("")                              # (look again first: he may just not be in the old view)
            if left is not None and left > self.NPC_WAIT_MINS * 60:
                return self._give_up(f"Stopped: {nm} isn't at {where} — killed earlier, back about {due} ({every}). "
                                     f"Go to again then: the {w.item_name(cur['num'])} comes from '{cur['cmd']}'")
            bot.log(f"{nm[:1].upper() + nm[1:]} isn't at {where} — waiting up to {max(1, round(cap / 60))} min for him"
                    f" ({every}{', due back about ' + due if due else ''})")
        if now - t0 > cap:
            return self._give_up(f"Stopped: {nm} didn't turn up at {where} in {max(1, round(cap / 60))} min ({every}"
                                 f"{', due back about ' + due if due else ''}) — Go to again later for the "
                                 f"{w.item_name(cur['num'])} ('{cur['cmd']}')")
        if bot.ready("errand_npc_look", 60) and now - t0 > 5:
            bot.send("")
        bot.status = (f"Waiting at {where} for {nm} — not here"
                      + (f", back about {due}" if due else f" ({every})") + f", for the {w.item_name(cur['num'])}")
        return True

    def _near_lairs(self, rooms, ref, here, num, extra=(), without=()):
        """The 12 rooms of a dropper to weigh: nearest by room number on ref's map — the ones you can walk to first
        (2026-12-06 hunt: from Silvermere the 12 lowest-numbered magma golem lairs, 16/1902-1945, are all behind the
        magma key's own doors; 'can't fetch magma key' with 100+ reachable lairs at 16/1983-16/9936)."""
        key = lambda k: (k[0] != ref[0], abs(k[1] - ref[1]))
        rooms = sorted(rooms, key=key)
        if len(rooms) <= 12 or not here:
            return rooms[:12]
        try:
            st, bot, w = self.s.settings, self.bot, self.s.world
            avoid = bot.avoid_set() or None
            if avoid and tuple(here) in avoid:
                avoid = None
            # (the same maps _rank searches — memoised: with what you carry, else as if you had every other key)
            haves = [set(bot.held_items() or set()) | set(extra)]
            if st.auto_get_items or st.bash_key_doors:
                haves.append((set(bot.every_item()) | set(extra)) - set(without) - {num})
            for have in haves:
                d = w.dist_map(tuple(here), level=bot.route_level(), have=have, avoid=avoid)
                if any(k in d for k in rooms):
                    # (Dan, 12-21, Omni 13:08 from the Blue Tower 1/2327: the 12 nearest by room NUMBER were the Dark
                    #  Cavern cultist lairs 1/1467-1629 — dark, shared with worse monsters, past the Stone Tunnels — and
                    #  the Slum's four by the Black House door 1/1137-1224, a short walk away, never got weighed. By
                    #  the walk when it's known)
                    return sorted(rooms, key=lambda k: (k not in d, d.get(k, 0)) + key(k))[:12]
        except Exception:
            pass
        return rooms[:12]

    PRICE_PCT_ROOM = 2       # a shop that asks more: one room of walking for every 2% over the cheapest one...
    PRICE_ROOMS_MAX = 60     # ...up to this many (a dearer shop next door still beats a cheap one far off)
    PRICE_BROKE_ROOMS = 100  # dearer than the cash you carry while a cheaper one isn't: a bank run saved

    def _price_rooms(self, cands):
        """{room: extra rooms} for the dearer shops among cands (p:errands, 2026-11-29: the shop was picked by distance
        only — a cheaper one a little farther off is worth the walk, as source_for weighs detours). Differences
        under a gold piece don't count."""
        prices = [x.get("price") for k, _r, _w, x in cands if k == "shop" and x.get("price")]
        if len(prices) < 2:
            return {}
        low = min(prices)
        cash = getattr(self.bot.st, "wealth", None)
        out = {}
        for k, r, _w, x in cands:
            p = x.get("price") if k == "shop" else None
            if not p or p - low < 100:
                continue
            pen = min(self.PRICE_ROOMS_MAX, int(round(100.0 * (p - low) / max(low, 1) / self.PRICE_PCT_ROOM)))
            if cash is not None and low <= cash < p:
                pen += self.PRICE_BROKE_ROOMS
            out[r] = max(out.get(r, 0), pen)
        return out

    def _rank(self, cands, here, toward, num, lvl, avoid, have):
        """The nearest source by the walk there and on (shops and asks before monsters; a dearer shop counts as a
        longer walk): (score, kind, room, what, extra, walk) or None if none can be reached."""
        w = self.s.world
        best = None
        dear = self._price_rooms(cands)
        # two searches for all of them (how far each is from here, and on to where we're going), not two each
        d_here = w.dist_map(tuple(here), level=lvl, have=have, avoid=avoid) if here and len(cands) > 1 else None
        d_on = w.dist_map(tuple(toward), level=lvl, have=set(have) | {num}, avoid=avoid, reverse=True) \
            if here and toward and len(cands) > 1 else None
        for kind, room, what, extra in cands:
            dist = 0
            if extra.get("pre_dist") is not None:
                # an NPC trade with items to fetch first (12-21, the glowing key): the walk round its sources to the
                # NPC is already counted — here only the way on from the NPC
                dist = extra["pre_dist"]
                if toward and tuple(toward) != room:
                    if d_on is not None:
                        dist += d_on.get(room, 500)
                    else:
                        on = w.route(room, tuple(toward), level=lvl, have=set(have) | {num}, avoid=avoid)
                        dist += len(on) if on is not None else 500
            elif here and d_here is not None:
                if room not in d_here:
                    continue
                dist = d_here[room]
                if toward and tuple(toward) != room:
                    dist += d_on.get(room, 500) if d_on is not None else 500
            elif here:
                rt = w.route(here, room, level=lvl, have=have, avoid=avoid)
                if rt is None:
                    continue
                dist = len(rt)
                if toward and tuple(toward) != room:
                    on = w.route(room, tuple(toward), level=lvl, have=set(have) | {num}, avoid=avoid)
                    dist += len(on) if on is not None else 500
            # no fighting first (shop / ask), then by the walk
            score = (0 if kind in ("shop", "ask", "stash") and not extra.get("fight") else 1,
                     dist + (dear.get(room, 0) if kind == "shop" else 0))
            if kind == "stash":
                score = (0, max(0, dist - 60))       # yours already: worth a longer walk than a shop
            if best is None or score < best[0]:
                best = (score, kind, room, what, extra, dist)
        return best

    COPPER = (1, 10, 100, 10000, 1000000)         # copper, silver, gold, platinum, runic

    def _bank_for(self, cur, a) -> bool:
        """Bought nothing after a few tries — short of cash (Dan, 2026-11-03: the boatman's log raft is 15 gold;
        no cash, get it at the Bank of Godfrey next to the pier). To the nearest bank for plenty (shops mark the
        price up — 3 gold in MME, 15 at the boatman), then the walk starts over and buys it. False = no bank run."""
        w, st = self.s.world, self.bot.st
        it = w.items.get(cur["num"]) or {}
        base = int(it.get("price") or 0) * self.COPPER[min(int(it.get("currency") or 0), 4)]
        need = max(base * 10, 2000)
        cash = st.wealth or 0
        mp, loop = a["then"]
        if mp is None:
            return False
        # (0.8.201, realm walk: read where the Go to was going BEFORE withdraw_for — its own goto(bank) sets
        #  _goto_target to the bank, so the walk back went to the bank and the real target was forgotten. The
        #  errand's own target first: _goto_target is only the leg to the shop by now)
        tgt = a.get("target") or getattr(self.bot, "_goto_target", None)
        if not self.s.trips.withdraw_for(mp, loop, max(need - cash, need // 2), why=f"a {w.item_name(cur['num'])}"):
            return False
        t = self.s.trips.trip
        if t is not None:
            t["recheck"] = True                    # back from the bank through the item check: it buys it this time
            if mp.title.startswith("Go to ") and tgt and not isinstance(tgt, (set, frozenset)):
                t["goto"] = tuple(tgt)
        self.active = None                         # the bank first
        return True

    def _toward(self, mp):
        """Where the walk goes after the errand: the Go to's target, else the path's first room."""
        t = getattr(self.bot, "_goto_target", None) if mp.title.startswith("Go to ") else None
        if t:
            return tuple(t)
        return next((x.room for x in mp.steps if x.room), None)

    def _detour_note(self, todo, mp):
        """Dan: say where it's going and why — 'Detouring to the Pier (1/1813) for a log raft, then on to …'."""
        w = self.s.world
        bits = []
        for t in todo:
            if t["kind"] == "party":
                bits.append(f"asking the party for the {w.item_name(t['num'])}")
                continue
            if t.get("party_has"):
                # (a member carries it — party sync / '@have': handed over first, its own source only if that fails)
                bits.append(f"asking the party for the {w.item_name(t['num'])} (a member has one)")
                continue
            if t["kind"] in ("farm", "recipe"):
                bits.append(t["what"])
                continue
            r = w.room(t["room"])
            where = f"{r.name if r else 'there'} ({t['room'][0]}/{t['room'][1]})"
            bits.append(f"{where} for {'a ' if t['kind'] == 'shop' else 'the '}{w.item_name(t['num'])}"
                        + (f" ({t['cmd']})" if t.get("cmd") else "") + (f" for {t['for']}" if t.get("for") else ""))
        dest = self._toward(mp)
        dr = w.room(dest) if dest else None
        on = mp.title[6:] if mp.title.startswith("Go to ") else f"'{mp.title}'"
        if dr and not mp.title.startswith("Go to "):
            on += f" (starts {dest[0]}/{dest[1]})"
        if all(t["kind"] in ("party", "farm", "recipe") for t in todo):
            return ", ".join(bits).capitalize() + f" — then on to {on}"
        return "Detouring to " + ", then ".join(bits) + f" — then on to {on}"

    def _one_source(self, num) -> bool:
        """Sold somewhere, or dropped by a single monster that has its own room (a boss)."""
        w = self.s.world
        ob = ((getattr(w, "gear", None) or {}).get(num) or {}).get("obtained") or ""
        if re.search(r"Shop #\d+", ob):
            return True
        mons = re.findall(r"Monster #(\d+)", ob)
        return len(mons) == 1 and bool((w.monsters.get(int(mons[0])) or {}).get("spawn_rooms"))

    def _recipe_todo(self, num, have):
        """The dragon key's way: its parts first (anything you don't carry — the party is asked for each, then their
        droppers' rooms are farmed, looping, Dan: "looping the couple rooms by the prismatic dragon including its
        room is the best way"), then the room's commands in order."""
        w = self.s.world
        rc = w.recipe_for(num) if hasattr(w, "recipe_for") else None
        if not rc:
            return None
        out = []
        me = (self.s.settings.my_name or "").lower()
        if [n for n in (self.s.state.party or {}) if n.lower() != me]:
            # someone may already have the key itself: ask before farming
            out.append({"num": num, "kind": "party", "soft": True, "key": num, "room": None,
                        "what": "from the party", "dist": 0})
        # one boss drops it (the dark bishop's cross key, the wizard's runed key, the assassin's skull key) or a
        # shop sells it: go and get it like any other key, nearest first — farming is for the fangs' many droppers
        direct, at = [], tuple(self.bot.st.room) if self.bot.st.room else None
        left = [n for n in rc["needs"] if n not in have and self._one_source(n)]
        while left:
            srcs = [(s_["dist"], i, n, s_) for i, n in enumerate(left)
                    for s_ in [self.source_for(n, None, set(direct_n["num"] for direct_n in direct), at)] if s_]
            if not srcs:
                break
            _d, _i, n, s_ = min(srcs)
            direct += [dict(x_, key=x_.get("key") or num) for x_ in self._expand(s_, ask_party=False)]
            left.remove(n)
            at = s_["room"]
        got_ = {t["num"] for t in direct}
        for need in rc["needs"]:
            ob_ = ((getattr(w, "gear", None) or {}).get(need) or {}).get("obtained") or ""
            if need not in have and need not in got_ and not re.search(r"Monster #\d+", ob_):
                # nothing drops it and no source we use sells it (the parchment deeds, MME 'Shop(nogen) #300'): it
                # can't be farmed — 0.8.221, bug hunt: Go to the Iron House Room stood 'farming' in 6/569 for 45 min
                return []
        rooms = []
        for need in [n for n in rc["needs"] if n not in got_]:
            g = (getattr(w, "gear", None) or {}).get(need) or {}
            for m in re.finditer(r"Monster #(\d+)", g.get("obtained") or ""):
                mon = w.monsters.get(int(m.group(1))) or {}
                # a boss: its own room; the rest: their lairs (the dragon serpents' six round the prismatic dragon)
                for rm in list(mon.get("spawn_rooms") or []) or list(w.lair_rooms(int(m.group(1)))):
                    if tuple(rm) not in rooms and w.room(tuple(rm)):
                        rooms.append(tuple(rm))
        boss = next((tuple(rm) for n_ in rc["needs"] if n_ not in got_
                     for m in re.finditer(r"Monster #(\d+)", ((getattr(w, "gear", None) or {}).get(n_) or {}).get("obtained") or "")
                     for rm in ((w.monsters.get(int(m.group(1))) or {}).get("spawn_rooms") or [])), None)
        if boss and hasattr(w, "dist_map"):
            # the few rooms round the boss that drops them all (Dan: "the couple rooms by the prismatic dragon,
            # including its room") — not every lair on the map
            near_ = w.dist_map(boss) or {}
            close = [k for k in rooms if near_.get(k, 99) <= 6]
            if len(close) >= 2:
                rooms = close
        if rooms:
            # walk them as a loop: nearest next, not in list order
            dm = w.dist_map(rooms[0]) if hasattr(w, "dist_map") else {}
            tour, left = [rooms[0]], rooms[1:]
            while left:
                d_ = w.dist_map(tour[-1]) if hasattr(w, "dist_map") else dm
                nxt = min(left, key=lambda k: (d_ or {}).get(k, 10 ** 6))
                tour.append(nxt)
                left.remove(nxt)
            rooms = tour
        out += direct
        for need in rc["needs"]:
            if need not in have and need not in got_:
                out.append({"num": need, "kind": "farm", "key": num, "room": rooms[0] if rooms else rc["room"], "rooms": rooms,
                            "what": f"farm the {w.item_name(need)} ({len(rooms)} rooms)", "dist": 0})
        names = ", ".join(w.item_name(n) for n in rc["needs"])
        at_ = f"{w.room(rc['room']).name} ({rc['room'][0]}/{rc['room'][1]})"
        # (0.8.201, realm walk: a recipe with no parts — the golden idol comes from the room's commands — read
        #  "put the  in at …")
        what_ = f"put the {names} in at {at_}" if names else f"get it at {at_}"
        out.append({"num": num, "kind": "recipe", "key": None, "room": rc["room"], "cmds": rc["cmds"], "needs": rc["needs"],
                    "nomonsters": rc["nomonsters"], "dist": 0, "what": what_})
        return out

    def _hp_wall_why(self, nums, near=None):
        """Why an item can't be fetched when it's only the HP wall (a trap or room that can do your whole max HP —
        0.8.222): "can't fetch X: the way to it crosses …". None when that isn't it."""
        w, b = self.s.world, self.bot
        c = getattr(w, "char", None)
        hp = int((c or {}).get("max_hp") or 0)
        here = b.st.room
        if hp <= 0 or not here or not nums:
            return None
        from .worlddb import DIR_WORDS
        for num in nums:
            c["max_hp"] = 0                          # (no max HP known = no HP wall: is that all that's in the way?)
            try:
                src = self.source_for(num, None, set(), None, near=near)
                rt = w.route(tuple(here), src["room"], level=b.route_level(),
                             have=(set(b.every_item()) - {num})) if src else None
            except Exception:
                src = rt = None
            finally:
                c["max_hp"] = hp
            cur = tuple(here)
            for ex in rt or []:
                dmg = w.hp_wall(ex)
                if dmg:
                    return (f"can't fetch {w.item_name(num)}: the way to it ({src['what']}) crosses the "
                            f"{DIR_WORDS.get(ex.dir, ex.dir).lower()} exit of {cur[0]}/{cur[1]}, which can do {dmg} "
                            f"damage — your whole max HP ({hp})")
                cur = tuple(ex.to)
        return None

    def _ask_why(self, num):
        """(item name, "'ask alchemist potion' at 6/645 gives the potion of levitation, but needs quest flag 133 ≥ 3
        (yours: 0), 10,000 copper") for an item an NPC gives that couldn't be got — or None."""
        w, b = self.s.world, self.bot
        for a in ((getattr(w, "npc_gives", None) or {}).get(num) or [])[:1]:
            q = a.get("req") or {}
            have, lvl, cash = set(b.held_items() or ()), int(b.st.level or 0), b.st.wealth
            bits = [f"level {q['level']}+"] if q.get("level") and lvl < q["level"] else []
            bits += [f"{self._an(w.item_name(i))} ({self._get_where(i)})" for i in q.get("items") or [] if i not in have]
            for ab, v in q.get("abil") or []:
                yv = b.st.abil_value(ab, "total")
                bits.append(f"quest flag {ab} ≥ {v} (yours: {yv[0] if yv else 'not known'})")
            if q.get("price") and (cash is None or cash < q["price"]):
                bits.append(f"{q['price']:,} copper" + (f" (you have {cash:,})" if cash is not None else ""))
            try:
                bits += w.req_who_bits(q)
            except Exception:
                pass
            if q.get("items") and len(bits) == len([i for i in q.get("items") or [] if i not in have]):
                tw = self.trade_why(num)
                if tw:
                    # (only items lacking — 12-21, the glowing key: say what's missing and where it comes from)
                    return w.item_name(num), tw
            rm = a.get("room") or ("?", "?")
            who = w.npc_holder(num) if hasattr(w, "npc_holder") else ""
            return (w.item_name(num), f"'{a.get('cmd')}' at {rm[0]}/{rm[1]} gives the {w.item_name(num)}, but "
                    + (f"needs {', '.join(bits)}" if bits else "it can't be reached from here")
                    + (f" ({who} has it — MudPilot won't kill an NPC for it)" if who else ""))
        return None

    def plan(self, mp, loop, missing: list, near=None, for_members=None, counts=None) -> tuple[bool, str]:
        """for_members: {item: [member, …]} — one bought / asked for each of them at the same shop and handed over
        there; counts: {item: n} — farm till you carry n (12-24, the quest runner: a saracen head or a dwarven ale for
        each of four, in one trip, not four)."""
        w = self.s.world
        todo, bad = [], []
        self.too_strong = {}                          # (item droppers source_for left out this time: too strong)
        have_ = self.bot.held_items() or set()
        for num in list(missing):
            if self.source_for(num, None, set(), None, near=near):
                continue
            rt = self._recipe_todo(num, have_)
            if rt:
                todo += rt                            # (the parts and the slot: done in order, before the rest)
                missing = [n for n in missing if n != num]
        toward = self._toward(mp)
        got, left, at = set(), list(missing), None
        while left:
            # nearest next (from where the last one was got), so the run doesn't zig-zag; one that's only
            # reachable with another's item (the statue past the orb's door) waits its turn
            # (the every-key fallback mustn't count on the others still to get: 0.8.189, realm walk sweep — the gate
            #  key's statue went first, through the orb's door, before the orb)
            srcs = [(n, self.source_for(n, None, got, at, near=near, without=set(left) - {n})) for n in left]
            ok_ = [(x[1]["dist"], i, x) for i, x in enumerate(srcs) if x[1]]
            if not ok_:
                bad += [w.item_name(n) for n in left]
                break
            num = min(ok_)[2][0]
            # standing in what the item keeps off (the desert without a waterskin): the nearest one, not one on the
            # way (Dan, 2026-11-04: the General Store at Khazarad, 204 steps, over Nekojin's 50 or so)
            hurting = num in w.spell_items(self.s.world.room_spells.get(self.s.state.room))                 if self.s.state.room and (getattr(self.s.world, "room_spells", {}) or {}).get(self.s.state.room) else False
            src = self.source_for(num, toward if len(left) == 1 and not hurting else None, got, at, near=near,
                                  without=set(left) - {num})
            steps_ = self._expand(src)               # (a trade: its items' fetches first — 12-21, the glowing key)
            if counts and counts.get(num, 1) > 1:
                steps_ = [dict(x, count=counts[num]) if x.get("num") == num else x for x in steps_]
            todo += steps_
            if for_members and for_members.get(num) and src.get("kind") in ("shop", "ask") and not src.get("chain"):
                todo += [dict(src, **{"for": m}) for m in for_members[num]]
            got.add(num)
            left.remove(num)
            at = src["room"]
        me = (self.s.settings.my_name or "").lower()
        if bad and [n for n in (self.s.state.party or {}) if n.lower() != me]:
            # nowhere we know of to get it — but someone in the party may carry one (Dan, 2026-11-01: Buddy's Go to
            # the Iceforge stopped dead at "can't fetch dragon key" without asking Revolution or Evolution)
            for n in [n for n in missing if w.item_name(n) in bad]:
                todo.insert(0, {"num": n, "kind": "party", "room": None, "what": "from the party", "dist": 0})   # (asked first: partyA #2)
            bad = []
        if bad:
            # an NPC carries it (the moldy key: the sleazy shopkeeper, 8/486 — m58 #2): say who; MudPilot never kills
            # an NPC for it (Dan, 0.8.223)
            # (2026-11-29, HUNT_1129_realm #3: an NPC that GIVES it — 'ask alchemist potion' behind quest flag 133 — isn't
            #  "won't kill an NPC for it": say what the ask needs)
            gives = [self._ask_why(n) for n in missing if w.item_name(n) in bad
                     and (getattr(w, "npc_gives", None) or {}).get(n)]
            gives = [g_ for g_ in gives if g_]
            gave = {g_[0] for g_ in gives}
            npc = [(w.item_name(n), w.npc_holder(n)) for n in missing if w.item_name(n) in bad
                   and w.item_name(n) not in gave and hasattr(w, "npc_holder") and w.npc_holder(n)]
            rest = [b_ for b_ in bad if b_ not in {x[0] for x in npc} and b_ not in gave]
            ts_ = getattr(self, "too_strong", None) or {}
            strong = [(w.item_name(n), ts_[n]) for n in missing if n in ts_ and w.item_name(n) in rest]
            rest = [b_ for b_ in rest if b_ not in {x[0] for x in strong}]
            # (2026-11-29, path_refusals sweep: below a rope climb with no rope, 135 of an L30's refusals blamed "the crazed
            #  magus, too strong" — 19 shops sell a rope and grapple, none reachable from there without one. Say that)
            sold = {w.item_name(n) for n in missing if n in ts_ and "Shop #" in ((w.gear.get(n) or {}) if getattr(
                w, "gear", None) else {}).get("obtained", "")}
            parts = [g_[1] for g_ in gives] +                 ([", ".join(f"{who} has the {nm}" for nm, who in npc) + " — MudPilot won't kill an NPC for it; "
                      "get it yourself, then Go to again"] if npc else []) + \
                ([", ".join(f"the {nm} drops off the {m_}, too strong for you (~{e_:.0f} damage to you)"
                            + (", and none of the shops that sell one can be reached from here" if nm in sold else "")
                            for nm, (m_, e_) in strong) + " — not going to fight it for that"] if strong else []) + \
                ([self._hp_wall_why([n for n in missing if w.item_name(n) in rest], near) or
                  f"can't fetch {', '.join(rest)} automatically (quest item, or no known source you can walk to)"]
                 if rest else [])
            # (the HP wall alone in the way — a trap / room that can do your whole max HP: say that, not "quest item";
            #  m14c M14C-3, the large brass key past 14/8542 W's 400-damage trap at 390 HP)
            return False, "; ".join(parts)
        outer = self.active
        if outer and outer.get("todo") and self._is_leg(outer, mp):
            # (0.8.201, realm walk: the errand's own walk to its item room needs something too — the bloodstone orb
            #  on the way to the bracelet, a key door on the way to the black star key. Replacing `active` lost the
            #  first item and the real Go to: it got the orb, "on to 'Go to 8/689'", arrived and stood there. Now the
            #  new items go in front and the errand keeps its own then/target)
            have_nums = {t_["num"] for t_ in outer["todo"]}
            todo = [t_ for t_ in todo if t_["num"] not in have_nums]
            if not todo:
                return False, "it's the item this errand is already getting"
            outer["todo"] = todo + outer["todo"]
            outer["at"], outer["tries"] = None, 0
            names = "; ".join(f"{w.item_name(t['num'])} ({t['what']})" for t in todo)
            self.bot.log(f"'{mp.title}' needs {names} too — getting {'it' if len(todo) == 1 else 'them'} first, then "
                         f"on with the errand")
            return True, ""
        self._unhunt()                                # (an errand this one replaces: its dropper isn't hunted any more)
        self.active = {"todo": todo, "then": (mp, loop), "started": time.time(), "at": None, "tries": 0,
                       "after": self.bot.after_goto, "target": getattr(self.bot, "_goto_target", None)
                       if mp.title.startswith("Go to ") else None}
        bf = self._bank_first(todo, mp, loop)
        if isinstance(bf, str):
            self.active = None
            return False, bf
        if bf:
            return True, ""
        names = "; ".join(f"{w.item_name(t['num'])} ({t['what']})" for t in todo)
        self.bot.log(f"'{mp.title}' needs {names} — getting {'it' if len(todo) == 1 else 'them'} first")
        note = self._detour_note(todo, mp)
        self.bot.log(note)
        self.active["note"] = note                    # @status tells whoever asks (Dan: not to the whole gang)
        return True, ""

    def _bank_first(self, todo, mp, loop) -> bool:
        """2026-11-29 (HUNT_1129_realm #4): what the shops on this errand ask comes to more than the cash you carry — the
        bank first, not after the walk (an L10 with 5,000 copper walked 193 rooms to the Miner's Guild, then was told
        it was 95,000 short for a mine pass). True = off to the bank; the item check runs again when back. A string = not
        half the price on you and no bank trip: why the walk can't go."""
        cash = self.bot.st.wealth
        if cash is None or mp is None:
            return False
        try:
            from .hazards import shop_price
            need = sum(int(shop_price(self.bot, t["num"]) or 0) for t in todo if t.get("kind") == "shop")
        except Exception:
            return False
        if need <= cash:
            return False
        w = self.s.world
        what = ", ".join(w.item_name(t["num"]) for t in todo if t.get("kind") == "shop")
        tgt = getattr(self.bot, "_goto_target", None) if mp.title.startswith("Go to ") else None
        if not self.s.trips.withdraw_for(mp, loop, need - cash, why=f"{what} ({need:,} copper, you have {cash:,})"):
            if cash < need // 2:
                # (errands_sim 2026-12-01: with no bank trip — the bank was empty, or bank runs are off — it walked to
                #  the shop with 0 copper, failed 3 buys and stopped "(enough cash?)". Not half the price: don't go)
                return (f"it costs about {need:,} copper and you carry {cash:,} — no bank trip (the bank had too "
                        "little, or bank runs for tolls are off in Settings)")
            self.bot.log(f"'{mp.title}': {what} costs {need:,} copper and you carry {cash:,} — no bank trip "
                         "(Settings: bank runs for tolls are off, or one was just tried); going to the shop anyway")
            return False
        t = self.s.trips.trip
        if t is not None:
            t["recheck"] = True                      # (as _bank_for: back from the bank through the item check)
            if tgt and not isinstance(tgt, (set, frozenset)):
                t["goto"] = tuple(tgt)
        self.active = None
        return True

    def _is_leg(self, a, mp) -> bool:
        """Is `mp` this errand's own walk to the room of its current item (the Go to errands.tick started)?"""
        if not mp.title.startswith("Go to "):
            return False
        tgt = getattr(self.bot, "_goto_target", None)
        if not tgt or isinstance(tgt, (set, frozenset)):
            return False
        cur = a["todo"][0]
        rooms = {tuple(cur["room"])} if cur.get("room") else set()
        rooms |= {tuple(r_) for r_ in cur.get("rooms") or []}
        return tuple(tgt) in rooms

    def wanted(self) -> set:
        """Item names to pick up while on an errand (lower case)."""
        if not self.active:
            return set()
        w = self.s.world
        out = {w.item_name(t["num"]).lower() for t in self.active["todo"]}
        for t in self.active["todo"]:
            out |= {w.item_name(n).lower() for n in t.get("needs") or []}
        return out

    def _unhunt(self):
        if self.active and self.active.get("hunt") and self.bot.hunt_target is self.active["hunt"]:
            self.bot.hunt_target = None
        if self.active and self.active.pop("combat_on", False) and self.s.settings.auto_combat:
            # path_loops 2026-11-29 (newplayer hunt D2): the errand turned combat on to get the item — back off now
            # it's over (got it, gave up or stopped), as it was before
            self.s.settings.auto_combat = False
            try:
                self.s.on_settings_changed()
            except Exception:
                pass
            self.bot.log("Combat off again (it was off before the errand)")

    # ------------------------------------------------------------ the party's own rafts / idols
    def party_check(self, mp, loop, carry, leg=False) -> bool:
        """Leading a party down a path where each walker needs their own item (a raft for the river, the golden
        idol): ask everyone '@have <item>' and buy one for whoever hasn't. True = holding the walk for it.
        leg: `mp` is an errand's own walk (party3 #2) — what's bought goes in front of the errand, which carries on,
        and a give-up names the errand's walk, not the leg."""
        bot, w = self.bot, self.s.world
        me = (self.s.settings.my_name or "").lower()
        cb = self.s.comeback
        # (a member who logged off isn't asked: live 12-20 10:37, omniv1 asked Tommy '@have log raft' after his
        #  "just disconnected!!!", heard nothing and detoured 26 rooms to buy him one)
        members = [n for n in (self.s.state.party or {}) if n.lower() != me and not cb.offline(n)]
        if not members or not cb.leading():
            return False
        n, t = self._rounds.get(mp.title, (0, 0))
        if time.time() - t > 600:
            n = 0
        picks = [bot.carry_pick(c, own=False) for c in carry]   # (the members' own: they buy, not our stash)
        sets = [frozenset(c) for c in carry]
        self._carry_all = (frozenset(i for c in sets for i in c), time.time())
        ea = self.active if (leg and self.active) else None
        g_mp = (ea.get("then") or (mp, loop))[0] if ea else mp
        g_after = ea.get("after") if ea else bot.after_goto
        g_target = ea.get("target") if ea else (getattr(bot, "_goto_target", None) if mp.title.startswith("Go to ")
                                                else None)
        try:
            info_ = {k.lower(): v for k, v in self.s.partysync.info().items()}
        except Exception:
            info_ = {}

        def _gv(m, i):
            # handed one by us lately — or their MudPilot's party sync 'kit=' lists it (report 12-25: the follower
            # carried a log raft, was asked only '@have wooden skiff', said no, and the Go to was refused for good)
            if time.time() - self.given_to.get((m.lower(), i), 0) < GIVEN_HAVE_SECS:
                return True
            kit = (info_.get(m.lower()) or {}).get("kit")
            return isinstance(kit, (list, tuple, set, frozenset)) and i in kit

        def _has(m, i):
            # handed one by us lately / their kit, or said '{yes: …}' to @have lately
            if _gv(m, i):
                return True
            kh = self.known_have.get((m.lower(), i))
            return bool(kh and kh[0] and time.time() - kh[1] < RECENT_HAVE_SECS)

        def _all_given(m):
            return all(any(_has(m, i) for i in c) for c in sets)
        if n >= 1 and all(_all_given(m) for m in members):
            # (Dan 12-13: "after we handed them one we'd just assume they had it" — we just gave every member
            #  what this walk needs: walk, no third round, no giving up. 12-14: a member's own '{yes: log raft}'
            #  counts too — Dimebag said yes, Tommy got one from us, and it gave up 'asked the party twice')
            self._rounds.pop(mp.title, None)
            bot.log(f"Party items: everyone has what '{g_mp.title}' needs (theirs or handed over) — walking")
            return False
        if n >= 2:
            # not 'walking on' without them (Evolution, 2026-11-09: to the Ancient Ruin with no rafts for the
            # party after two rounds of hand-overs that never happened): don't go, say why — a boss hunt or a Go to
            # off a loop goes back to the loop (next tick: start_path holds the walk when this returns True)
            what = "; ".join(" or ".join(w.item_name(i) for i in [p] + sorted(c - {p})) for p, c in zip(picks, sets))
            self.giving_up = (f"Not walking '{g_mp.title}': asked the party twice for {what} and someone still has "
                              f"none", g_mp, g_after, g_target)
            bot.status = "Not walking — the party is missing what the way needs"
            return True
        # (a round counts only once it comes back short — _asking_tick: a round everyone passed, or one you
        # stopped before the answers came in, isn't 'asked twice' (Dan, 2026-11-19: Pavilion of Hides, all three
        # said yes, Stop mid-ask, the next Go to refused without asking))
        # ask about everything that would do, not just the one we'd buy: Revolution wears the sunstone wristband
        # and got a waterskin bought for him (Dan, 2026-11-04)
        # ...except boats (Dan 12-22: "lets just ask for log rafts, nobody really carries or buys skiffs or anything
        # else for boats") — the one we'd buy is the only boat asked about
        def _boat(i):
            return bool(re.search(r"\b(?:raft|skiff|canoe|boat)\b", (w.item_name(i) or "").lower()))
        asks = list(picks) + sorted({i for c in sets for i in c} - set(picks) - {i for i in
                                                                                  {j for c in sets for j in c}
                                                                                  if _boat(i)})

        def given(m):
            # handed one by us lately, for every set this walk needs: no need to ask (they may not answer @have)
            return all(any(_gv(m, i) for i in c) for c in sets)
        handed = [m for m in members if given(m)]
        if handed and len(handed) == len(members):
            # we handed every member what this walk needs, lately: nobody to ask. (Hunt 12-20, pathing3: a round with
            # no questions came straight back "everyone has", started the walk again, and the errand check before
            # it ('_party_cant_buy') asked again — "got theirs from us just now" ×1000s, the party stood 150 s+)
            self._rounds.pop(mp.title, None)
            bot.log(f"Party items: everyone has what '{g_mp.title}' needs (theirs or handed over) — walking")
            return False
        ans0 = {(m, i): True for m in handed for c in sets for i in c if _gv(m, i)}
        # a 'yes' they gave a few minutes ago still counts if this round's answer gets lost (12-13: Dimebag's
        # '{yes: potion of levitation}' never arrived the second time, 22 s after the first — 'Not walking: the party
        # needs potion of levitation for Dimebag', with the potion in his pack)
        self._recent_yes = {(m, i) for m in members for c in sets for i in c
                            if (self.known_have.get((m.lower(), i)) or (False, 0))[0]
                            and time.time() - self.known_have[(m.lower(), i)][1] < RECENT_HAVE_SECS}
        # per item too (12-13, Dan: the leader gave Dimebag a raft 2 s earlier, then asked '@have log raft' again —
        # only the potion was still unknown): a set we handed them lately isn't asked about
        def covered(m, c):
            return any(_gv(m, i) for i in c)
        for m in members:
            for c in sets:
                if covered(m, c):
                    ans0.update({(m, i): True for i in c if _gv(m, i)})
        qs = {m: ([] if m in handed else [i for i in asks if not any(i in c and covered(m, c) for c in sets)])
              for m in members}
        self.asking = {"mp": mp, "loop": loop, "picks": picks, "sets": sets, "t": time.time(), "ans": ans0,
                       "q": qs, "after": g_after,
                       "target": g_target, "leg": ea is not None, "gmp": g_mp}
        if handed:
            bot.log(f"Party items: {', '.join(handed)} carry theirs (handed over just now, or their MudPilot says "
                    f"so) — not asking them")
        members = [m for m in members if m not in handed]
        names = "; ".join(" or ".join(w.item_name(i) for i in [p] + sorted(c - {p}) if i == p or not _boat(i))
                          for p, c in zip(picks, sets))
        for m in members:
            for p in qs[m]:
                bot.send(f"/{m} @have {w.item_name(p)}")
        bot.log(f"'{mp.title}' needs everyone to carry: {names} — asking {', '.join(members)} (@have)")
        bot.status = "Asking the party what they carry…"
        return True

    def note_line(self, text):
        """'Evolution cannot accept your offer.' — the raft we just handed over: they're too heavy for it."""
        gm = GAVE_LINE_RE.search(text or "")
        if gm:
            self._note_gave(gm.group(1), gm.group(2))
        a = self.active
        if not a or not a.get("todo"):
            return
        cur = a["todo"][0]
        t = text.strip()
        if cur.get("kind") != "shop" and not (cur.get("kind") == "ask" and cur.get("for")):
            return
        if AFFORD_RE.search(t):
            if (cur.get("bought") and not cur.get("given")) or not cur.get("for"):
                cur["broke"] = True                   # 'You cannot afford log raft.' (our own buy too: 0.8.201)
            return
        if not cur.get("for") or not cur.get("given"):
            return
        if NOGIVE_RE.search(t):
            cur["nogive"] = True                      # "You don't have log raft to give!": the buy never happened
            return
        m = GAVE_RE.search(t)
        if m and m.group(2).lower() == cur["for"].lower():
            cur["gave_ok"] = True                     # 'You give log raft to Buddy.'
            return
        # (the prompt can come first on the same line: search, not match)
        if not cur.get("refused") and re.search(rf"\b{re.escape(cur['for'])}\b.*\bcannot (?:accept your offer|"
                                                r"carry)", t, re.I):
            cur["refused"] = True

    def _note_gave(self, what, who):
        """'You just gave log raft to Hog.' — handed over by us or typed by hand: they have one now (12-19: the player
        gave Hog his raft during the '@have' round; Hog doesn't answer @have, so the round ended "Hog didn't answer —
        getting them one anyway" and went to buy him a second raft, 2,980 copper short — off to the bank)."""
        w, now = self.s.world, time.time()
        what = re.sub(r"^(?:an?|the|some)\s+", "", what.strip().rstrip(".!"), flags=re.I).lower()
        ak = self.asking
        nums = set((getattr(self, "_carry_all", None) or (frozenset(), 0))[0])
        if ak:
            nums |= {i for c in ak.get("sets") or [] for i in c}
        hit = {n for n in nums if (w.item_name(n) or "").lower() == what}
        rec = (getattr(w, "item_names", None) or {}).get(what)
        if not hit and isinstance(rec, dict) and rec.get("num") is not None:
            hit = {rec["num"]}
        if not hit:
            return
        for n in hit:
            self.given_to[(who.lower(), n)] = now
        if not ak:
            return
        for m, q in ak["q"].items():
            if m.lower() != who.lower():
                continue
            for c in ak.get("sets") or []:
                if c & hit:
                    q[:] = [i for i in q if i not in c]
                    for i in c & hit:
                        ak["ans"][(m, i)] = True

    def have_answer(self, sender, msg) -> bool:
        """'{yes: log raft}' / '{no log raft}' back from a member we asked @have (MegaMUD or MudPilot)."""
        ak = getattr(self, "asking_key", None)
        cur_ = ((self.active or {}).get("todo") or [None])[0]
        if ak and not (cur_ and cur_.get("num") == ak["num"] and not cur_.get("party_done")
                       and not (cur_.get("party") or {}).get("given")):
            # (0.8.227.19, errands bug hunt: the key's ask is over — handed over, given up, cancelled. A stale one ate
            #  every later '{no}' / '{yes: 1}' from those members: the raft round never heard them and bought rafts
            #  they had, and known_have filed the raft answer under the key)
            self.asking_key = ak = None
        if ak and any(m.lower() == sender.lower() for m in ak["members"]):
            body = msg.strip().strip("{}").strip()
            name = self.s.world.item_name(ak["num"]).lower()
            if name in body.lower() or re.match(r"(?:yes|no)\b", body, re.I):
                who = next(m for m in ak["members"] if m.lower() == sender.lower())
                ak["ans"][who] = not NO_RE.search(body)
                self.known_have[(who.lower(), ak["num"])] = (ak["ans"][who], time.time())
                return True
        a = self.asking
        if not a:
            return False
        who = next((m for m in a["q"] if m.lower() == sender.lower()), None)
        q = a["q"].get(who) if who else None
        if not q:
            return False
        w = self.s.world
        body = msg.strip().strip("{}").strip()
        num = next((n for n in q if w.item_name(n).lower() in body.lower()), None)
        if num is None:
            if not re.match(r"(?:yes|no)\b", body, re.I):
                return False                         # something else they said (a quest flag note)
            num = q[0]
        q.remove(num)
        a.setdefault("heard", set()).add(who)
        a["ans"][(who, num)] = not NO_RE.search(body)
        self.known_have[(who.lower(), num)] = (a["ans"][(who, num)], time.time())
        return True

    def _asking_tick(self) -> bool:
        a, bot, w = self.asking, self.bot, self.s.world
        if any(a["q"].values()) and time.time() - a["t"] < ASK_SECS:
            bot.status = "Asking the party what they carry…"
            return True
        for m, q in a["q"].items():
            for i in list(q):
                if (m, i) in getattr(self, "_recent_yes", set()):
                    q.remove(i)                  # (said yes a few minutes ago: the game lost this answer)
                    a["ans"][(m, i)] = True
        lost = {m: q for m, q in a["q"].items() if q and m in a.get("heard", set())}
        if lost and a.get("reasks", 0) < REASKS:
            # lost telepaths (the game drops some of a burst): a member who answered some questions but not all —
            # ask the rest again before deciding. (One who answered nothing isn't a MudPilot / MegaMUD: no wait)
            a["reasks"] = a.get("reasks", 0) + 1
            a["t"] = time.time()
            for m, q in lost.items():
                for i in q:
                    bot.send(f"/{m} @have {w.item_name(i)}")
            bot.log("Party items: no answer from " + ", ".join(lost)
                    + " about " + ", ".join(sorted({w.item_name(i) for q in lost.values() for i in q}))
                    + " — asking again")
            return True
        self.asking = None
        mp, loop = a["mp"], a["loop"]
        quiet = [m for m, q in a["q"].items() if q]
        sets = a.get("sets") or [frozenset([p]) for p in a["picks"]]
        if any(c & bot.stash.boats() for c in sets):
            self.party_boats = True              # they have rafts now (or get them bought): stashed on the loop
        short = [(m, p) for m in a["q"] for p, c in zip(a["picks"], sets)
                 if not any(a["ans"].get((m, i)) for i in c)]
        if not short:
            self._rounds.pop(mp.title, None)
            bot.log("Party items: everyone has " + "; ".join(" or ".join(w.item_name(i) for i in [p] + sorted(c - {p}))
                                                             for p, c in zip(a["picks"], sets)))
            # (asked before your own errand — the idol, party3 #4: plan the walk again, the errand comes next)
            if not a.get("recheck") and bot.partyflags.check(mp, loop):
                return True                      # (0.8.224 — wparty W2: 'checked' skipped the party's quest-flag check;
                                                 #  the pyramid walk left Revolution at the 12/1189 gate)
            bot.start_path(mp, loop, checked=not a.get("recheck"))
            return True
        n, t = self._rounds.get(mp.title, (0, 0))
        self._rounds[mp.title] = ((0 if time.time() - t > 600 else n) + 1, time.time())
        if quiet:
            bot.log(f"Party items: {', '.join(quiet)} didn't answer @have — getting them one anyway")
        todo, bad = [], []
        for m, p in short:
            src = self.source_for(p, self._toward(mp))
            if src and (src["kind"] == "shop" or (src["kind"] == "ask" and src.get("cmd") and not src.get("chain"))):
                # (12-13: an NPC that hands it over — 'ask alchemist potion' for the levitation potion — works for a
                #  member too: we ask, then give it to them. It said "no shop sells it" and the party stood)
                todo.append({**src, "for": m})
            else:
                bad.append(f"{w.item_name(p)} for {m}")
        if bad:
            # not stood there idle (Evolution, 2026-11-09, 06:02: after the crimson mist, on the way back): a Go to
            # with a loop after goes back to it, a boss hunt is given up; nothing to go back to — stop and say why
            gmp = a.get("gmp") or mp
            bot.give_up(f"Not walking '{gmp.title}': the party needs {', '.join(bad)} — no shop we can get to sells "
                        f"it, get it by hand", gmp, a.get("after"), a.get("target"))
            return True
        if a.get("recheck") and not a.get("leg"):
            # asked before our own errand (_party_cant_buy): the leader's own one on the same shopping trip, not a
            # second walk to the shop after this one (report 12-21, rope and grapple)
            have_ = bot.held_items()
            if have_ is not None:
                mine = []
                for c in sets:
                    if c & have_:
                        continue
                    src = self.source_for(bot.carry_pick(c), self._toward(mp))
                    if src and src["kind"] == "shop":
                        mine.append(src)
                todo = mine + todo
        outer = self.active
        if a.get("leg") and outer and outer.get("todo"):
            # an errand's own leg (party3 #2): buy theirs first, then on with the errand — it keeps its then / target
            outer["todo"] = todo + outer["todo"]
            outer["at"], outer["tries"] = None, 0
            bot.log("Party items: buying " + "; ".join(f"{w.item_name(t['num'])} for {t['for']} ({t['what']})"
                                                      for t in todo) + " — then on with the errand")
            bot.set_mode("auto")
            return True
        self.active = {"todo": todo, "then": (mp, loop), "started": time.time(), "at": None, "tries": 0,
                       "after": a["after"], "target": a["target"]}
        bot.log("Party items: buying " + "; ".join(f"{w.item_name(t['num'])} for {t.get('for') or 'you'} "
                                                  f"({t['what']})" for t in todo))
        a_note = self._detour_note(todo, mp)
        bot.log(a_note)
        self.active["note"] = a_note
        bot.set_mode("auto")
        return True

    def member_picked_up(self, who: str, item_text: str) -> bool:
        """'Tommy picks up runed key.' — a party member got the item this errand is after before our 'get' did
        (12-19, Dan: Tommy took the runed key and Dimebag the skull key; the errand had already asked the party,
        so it stood in the Spartan Bedroom checking its own pack for 3 min). Ask them to hand it over now; a later
        item on the list gets asked for when its turn comes. True = it was one of ours."""
        a = self.active
        if not a or not a.get("todo"):
            return False
        w, now = self.s.world, time.time()
        txt = (item_text or "").strip().lower()
        for i, t in enumerate(a["todo"]):
            if t.get("for") or t["kind"] in ("shop", "recipe", "stash"):
                continue
            name = w.item_name(t["num"]).lower()
            if not name or txt != name:
                continue
            self.known_have[(who.lower(), t["num"])] = (True, now)
            self.given_to.pop((who.lower(), t["num"]), None)
            if i == 0:
                t.pop("party_done", None)
                t["party"] = {"t": now, "ans": {who: True}, "asked": True, "given": None, "members": [who]}
                self.bot.log(f"{who} picked up the {name} — asking them to hand it over")
            else:
                t.pop("party_done", None)
                t.pop("party", None)                  # (asked again when its turn comes: they'll say yes)
            return True
        return False

    def _from_party(self, cur, now) -> bool:
        """Before going after a key: does someone in the party carry one? ('@have black star key' →
        '@do give black star key to Miserable'.) True = waiting on them."""
        bot, w = self.bot, self.s.world
        if cur.get("for") or cur.get("party_done") or cur["kind"] in ("shop", "recipe", "stash") or \
                cur.get("count", 1) > 1:
            return False                              # (one each for the party: the quest runner asked them already)
        me = (self.s.settings.my_name or "").lower()
        members = [n for n in (self.s.state.party or {}) if n.lower() != me]
        ca = getattr(self, "_carry_all", None)
        if ca and now - ca[1] < 1800 and cur["num"] in ca[0]:
            return False      # (Dan 12-13: everyone needs their own for this walk — gave Tommy a levitation potion,
                              #  then asked him to hand one back 6 s later and he went without) — buy our own
        members = [m for m in members if now - self.given_to.get((m.lower(), cur["num"]), 0) >= GIVEN_HAVE_SECS]
        try:
            qr = self.s.questrun
            run = qr.run
            if run and run.get("party") and cur["num"] in set(((run.get("step") or {}).get("req") or {}).get("items") or ()):
                # (12-24, sunstone run: the Go to the guard sergeant took Tank's saracen head for the leader — Tank then
                #  had none for his own ask) — a member the quest step is for keeps the one they carry
                need = {n.lower() for n in (run.get("who") or [])}
                members = [m for m in members if m.lower() not in need]
        except Exception:
            pass
        if not members:
            return False
        name = w.item_name(cur["num"])
        pa = cur.setdefault("party", {"t": now, "ans": {}, "asked": False, "given": None})
        if not pa["asked"]:
            pa["asked"], pa["members"] = True, list(members)
            self.asking_key = {"num": cur["num"], "ans": pa["ans"], "members": members}
            for m in members:
                bot.send(f"/{m} @have {name}")
            bot.log(f"Asking the party for a {name} first ({', '.join(members)})")
            bot.status = f"Asking the party for a {name}"
            return True
        yes = next((m for m, v in pa["ans"].items() if v), None)
        if yes and not pa["given"]:
            pa["given"] = now
            self.asking_key = None                # (the ask is over: later answers are someone else's round)
            bot.send(f"/{yes} @do give {name} to {self.s.settings.my_name}")
            self.given_to.pop((yes.lower(), cur["num"]), None)     # (theirs is ours now)
            self.known_have.pop((yes.lower(), cur["num"]), None)
            bot.log(f"{yes} has a {name} — asking them to hand it over")
            return True
        if pa["given"]:
            if now - pa["given"] < 15:
                if bot.ready("errand_inv_give", 5):
                    bot.send("i")
                return True
            cur["party_done"] = True              # didn't arrive: go and get one
            return False
        if now - pa["t"] < ASK_SECS and len(pa["ans"]) < len(pa.get("members") or members):
            bot.status = f"Asking the party for a {name}"
            return True
        cur["party_done"] = True
        self.asking_key = None
        bot.log(f"Nobody in the party has a {name} — going to get one")
        return False

    FARM_MINS = 45
    LAIR_HOP = 25            # a lair farther than this from the last one isn't part of the round

    def _farm(self, cur, now) -> bool:
        """Loop the droppers' rooms, fighting whatever's there and picking up the parts (wanted() has them all),
        till this one's in the pack."""
        bot, st, w = self.bot, self.bot.st, self.s.world
        a = self.active
        cur.setdefault("t0", now)
        if now - cur["t0"] > self.FARM_MINS * 60 * max(1, cur.get("count", 1)):
            return self._give_up(f"Stopped: no {w.item_name(cur['num'])} after {self.FARM_MINS} min farming")
        cfg = self.s.settings
        if not cfg.auto_combat:
            cfg.auto_combat = True
            a["combat_on"] = True                     # (put back off when the errand ends — _unhunt)
            self.s.on_settings_changed()
        if cur.get("mon") and not bot.hunt_target:
            bot.hunt_target = a["hunt"] = cur["mon"]   # the dropper is fought even where Eco would walk past it
        # (2026-11-30 sim walk: any monster in view held it — a banker or shopkeeper nobody fights, or one the mob
        #  range skips, stood the errand there for good. Only what the bot would fight, and not for ever)
        foes = bot.attackable() if st.view else []
        if not foes or st.in_combat:
            cur.pop("foes_at", None)
        if st.in_combat or bot.walking or (foes and now - cur.setdefault("foes_at", now) < 8):
            return False                              # fight it / loot it / let the walk go on
        if bot.ready("errand_inv", 20):
            bot.send("i")
        rooms = cur.get("rooms") or [cur["room"]]
        if not bot.ready("farm_step", 3):
            return True
        i = cur.get("i", -1)
        if i < 0 and st.room in rooms:
            i = rooms.index(st.room)                 # (standing in one: on to the next, not this one again)
        nxt = rooms[(i + 1) % len(rooms)] if st.room in rooms or i >= 0 else \
            min(rooms, key=lambda k: (k[0] != (st.room or k)[0], abs(k[1] - (st.room or k)[1])))
        cur["i"] = rooms.index(nxt)
        cnt = f" ({bot.held_count(cur['num'])} of {cur['count']})" if cur.get("count", 1) > 1 else ""
        bot.status = f"Farming for the {w.item_name(cur['num'])}{cnt} — {nxt[0]}/{nxt[1]} next"
        if st.room != nxt:
            def done(ok, cur=cur):
                if not ok:
                    cur["i"] = cur["i"] + 1           # can't get there: the next one
            bot.goto_bg(nxt, done=done)               # (off the window's thread — HUNT_1123 #24)
        return True

    def _recipe(self, cur, now) -> bool:
        """At the room: wait till it's clear (MME: 'nomonsters'), then the commands in order — the five fangs."""
        bot, st, w = self.bot, self.bot.st, self.s.world
        a = self.active
        if st.room != cur["room"]:
            if self._walk_too_long(cur, now):
                return True
            if not bot.walking and bot.ready("errand_go", 5):
                def done(ok, a=a, cur=cur):
                    # (0.8.225: a Go to refused for an item already said why — no second give-up)
                    if not ok and self.active is a and time.time() - getattr(bot, "_goto_refused_at", 0) > 2:
                        self._give_up(f"Stopped: no way to {w.room(cur['room']).name} for the "
                                      f"{w.item_name(cur['num'])}")
                bot.goto_bg(cur["room"], done=done)   # (off the window's thread — HUNT_1123 #24)
            return True
        if st.in_combat or (cur.get("nomonsters") and st.view and st.view.monsters):
            bot.status = f"Clearing the room before the {w.item_name(cur['num'])}"
            return False                              # fight first: the slot only works with nobody else here
        have = bot.held_items() or set()
        missing = [n for n in cur["needs"] if n not in have] if cur.get("step", 0) == 0 else []
        if missing:
            return self._give_up(f"Stopped: need {', '.join(w.item_name(n) for n in missing)} for the "
                                 f"{w.item_name(cur['num'])}")
        k = cur.setdefault("step", 0)
        if k < len(cur["cmds"]):
            if bot.ready("recipe_step", 1.5):
                bot.send(cur["cmds"][k])
                cur["step"] = k + 1
                if k == 0:
                    bot.log(f"{', '.join(cur['cmds'])} — for the {w.item_name(cur['num'])}")
            bot.status = f"Making the {w.item_name(cur['num'])} ({k + 1}/{len(cur['cmds'])})"
            return True
        if not cur.get("checked"):
            cur["checked"] = now
            bot.send("i")
            return True
        if now - cur["checked"] > 8:
            self._give_up(f"Stopped: the {w.item_name(cur['num'])} didn't come (the commands went in at "
                          f"{w.room(cur['room']).name})")
        return True

    def _walk_too_long(self, cur, now) -> bool:
        """p:errands (2026-11-29): no overall limit on the walk to the item room — every walk there that stopped short
        was tried again every 5 s, for good. After WALK_MINS: log it and give the errand up. True = gave up."""
        t0 = cur.setdefault("walk_t0", now)
        if now - t0 <= WALK_MINS * 60:
            return False
        w = self.s.world
        r = w.room(cur["room"]) if cur.get("room") else None
        where = f"{r.name if r else 'the room'} ({cur['room'][0]}/{cur['room'][1]})" if cur.get("room") else "it"
        self.bot.log(f"Errand: still not at {where} for the {w.item_name(cur['num'])} after {WALK_MINS} min — "
                     "giving the errand up")
        self._give_up(f"Stopped: couldn't get to {where} for the {w.item_name(cur['num'])} in {WALK_MINS} min")
        return True

    def _give_up(self, why):
        """The errand can't be done: the walk it was for doesn't go (bot.give_up: back to the loop if there is
        one, else stop with the reason)."""
        a = self.active or {}
        mp = (a.get("then") or (None, None))[0]
        self.bot.give_up(why, mp, a.get("after"), a.get("target"))
        return True

    def cancel(self, why=""):
        self.asking = None
        self.asking_key = None
        self.giving_up = None
        if self.active:
            self._unhunt()
            self.active = None
            if why:
                self.bot.log(why)

    def _carry_on(self, a) -> bool:
        """Done with the errand (or it has to start over): on with the walk it was for."""
        bot = self.bot
        mp, loop = a["then"]
        self._unhunt()
        self.active = None
        here = bot.st.room
        if a.get("target"):                       # it was a Go to: route again, now with the keys
            bot.goto_bg(a["target"], then=a.get("after"))
        elif mp.steps and mp.steps[0].room and here and not any(x.room == here for x in mp.steps):
            bot.goto_bg(mp.steps[0].room, then=mp)
        else:
            bot.start_path(mp, loop)
        return True

    # ------------------------------------------------------------ running
    def tick(self) -> bool:
        """Called when the bot isn't walking. True = took the tick."""
        if self.giving_up:
            g, self.giving_up = self.giving_up, None
            self.bot.give_up(*g)
            return True
        if self.asking:
            return self._asking_tick()
        a = self.active
        if not a:
            return False
        bot, st, w, cfg = self.bot, self.bot.st, self.s.world, self.s.settings
        now = time.time()
        have = bot.held_items() or set()
        if any(t.get("key") in have and t.get("count", 1) <= 1 for t in a["todo"]):
            # the key turned up (the party handed one over, or it dropped): no farming or slot for it
            a["todo"] = [t for t in a["todo"] if t.get("key") not in have or t.get("count", 1) > 1]
        while a["todo"] and not a["todo"][0].get("for") and a["todo"][0]["num"] in have and (
                a["todo"][0].get("count", 1) <= 1 or bot.held_count(a["todo"][0]["num"]) >= a["todo"][0]["count"]) \
                and not (
                a["todo"][0]["kind"] == "stash" and (self.bot.stash.busy() or now - a["todo"][0].get("started", 0) < 6)):
            got = a["todo"].pop(0)
            bot.log(f"Got the {w.item_name(got['num'])}")
            a["at"], a["tries"] = None, 0
            self._unhunt()                            # (0.8.227.19: the next item's dropper gets hunted, not this one's)
            a.pop("hunt", None)
        if not a["todo"]:
            bot.log(f"Have everything — on to '{a['then'][0].title}'")
            return self._carry_on(a)
        cur = a["todo"][0]
        if self._from_party(cur, now):
            return True
        # (before the farm: the black star key lying in the room was walked past to farm cultists for it —
        # tests/test_black_house_door.py; the farm branch returned before this check)
        floor = " ".join(n for _q, n in (st.view.items if st.view else [])).lower()
        if w.item_name(cur["num"]).lower() in floor and not cur.get("for") and cur.get("floor_gets", 0) < SHOP_TRIES + cur.get("count", 1):
            # (0.8.227.19, errands bug hunt: capped — one it can't pick up (too heavy, or a longer name with ours in
            #  it) sent 'get' every 3 s for good; after that the errand goes on as if it weren't there)
            if bot.ready("errand_floor", 3):
                cur["floor_gets"] = cur.get("floor_gets", 0) + 1
                bot.send(f"get {w.item_name(cur['num'])}")      # lying right here (the black star key was)
                bot.send("i")
            return True
        if cur["kind"] == "farm":
            return self._farm(cur, now)
        if cur["kind"] == "recipe":
            return self._recipe(cur, now)
        if cur["kind"] == "party" and cur.get("soft"):
            a["todo"].pop(0)                          # nobody had it: on to making it
            a["at"], a["tries"] = None, 0
            return True
        if cur["kind"] == "party":
            # only the party could have had it, and nobody does
            mp, _loop = a["then"]
            name = w.item_name(cur["num"])
            tw = self.trade_why(cur["num"])
            if tw:
                # (12-21: "you need a glowing key … (quest item?)" — the shopkeeper's trade for the brooch was known; say
                #  what's missing and where it comes from)
                return self._give_up(f"Not walking '{mp.title}': you need {self._an(name)} — nobody in the party has "
                                     f"one. {tw}")
            who = w.npc_holder(cur["num"]) if hasattr(w, "npc_holder") else ""
            return self._give_up(f"Not walking '{mp.title}': you need {self._an(name)} — nobody in the party has one, "
                                 + (f"and {who} has it (MudPilot won't kill an NPC for it)" if who else
                                    f"and there's nowhere known to get one ({self._get_where(cur['num'])})"))
        if st.in_combat:
            return False
        if st.room != cur["room"]:
            if self._walk_too_long(cur, now):
                return True
            if bot.ready("errand_go", 5):
                def done(ok, a=a, cur=cur):
                    if not ok and self.active is a and time.time() - getattr(bot, "_goto_refused_at", 0) > 2:
                        mp_ = a["then"][0]
                        self._give_up(f"Not walking '{getattr(mp_, 'title', '?')}': no way from here to "
                                      f"{cur['what']} for the {w.item_name(cur['num'])}")
                bot.goto_bg(cur["room"], done=done)   # (off the window's thread — HUNT_1123 #24)
                return True
            return False
        # in the room
        cur.pop("walk_t0", None)
        if a["at"] is None:
            a["at"] = now
        if cur["kind"] == "stash":
            # search, get it, and the party picks up theirs too (they're following, so they're here)
            stash = self.bot.stash
            if not cur.get("started"):
                if stash.get_here(tell_party=True):
                    cur["started"] = now
                    bot.status = f"Picking up the stashed {w.item_name(cur['num'])}"
                    return True
                cur["started"] = now                 # nothing recorded any more: buy one (below)
            if stash.busy():
                return True
            if now - cur["started"] < 6:
                return True                          # the party's '@unstash' too, before '@have' asks them
            if cur["num"] not in have:
                # gone (cleared, or taken): the shop after all — the walk it was for again, which finds it missing
                # (0.8.227.19, errands bug hunt: start_path(the old Go to) went to the stash room — the leg's
                #  target by then — and the real Go to and its loop were forgotten)
                return self._carry_on(a)
            a["todo"].pop(0)
            a["at"], a["tries"] = None, 0
            return True
        if cur["kind"] in ("shop", "ask") and cur.get("for"):
            # one for a party member: buy it (or ask the NPC for it), hand it over (they're following, so they're
            # in the shop too)
            name = w.item_name(cur["num"])
            title = getattr(a["then"][0], "title", "?")
            if cur.get("broke"):
                # 'You cannot afford log raft.' — the bank (if there's one near and money in it), else don't go
                cur["broke"] = False
                if self._bank_for(cur, a):
                    bot.log(f"Can't afford a {name} for {cur['for']} — to the bank first")
                    return True
                return self._give_up(f"Not walking '{title}': can't afford a {name} for {cur['for']} (not enough "
                                     f"cash on you, and no bank run)")
            if not cur.get("bought"):
                if bot.ready("errand_buy", 3):
                    cur["bought"] = now
                    bot.send(cur["cmd"] if cur["kind"] == "ask" else f"buy {name}")
            elif not cur.get("given"):
                if now - cur["bought"] >= 2:
                    cur.update(given=now, refused=False, nogive=False, gave_ok=False)
                    bot.send(f"give {name} to {cur['for']}")
            elif cur.get("nogive"):
                # "You don't have log raft to give!": the buy didn't happen — buy again, a couple of times
                n = cur.get("rebuys", 0)
                if n >= SHOP_TRIES - 1:
                    return self._give_up(f"Not walking '{title}': couldn't buy a {name} for {cur['for']} (the game "
                                         f"says there's none to give)")
                cur.update(bought=None, given=None, nogive=False, rebuys=n + 1)
                bot.log(f"The {name} for {cur['for']} wasn't bought — buying it again")
            elif cur.get("refused"):
                # "Evolution cannot accept your offer.": too heavy — they drop coins (@makeroom), then again
                n = cur.get("regives", 0)
                if n >= GIVE_TRIES:
                    bot.note_no_room(cur["num"])         # (0.8.227.2: plan dry ways for a while)
                    return self._give_up(f"Not walking '{title}': {cur['for']} can't carry the {name} — too heavy "
                                         f"even after dropping coins. Lighten their pack, then Rego")
                if not cur.get("room_asked"):
                    cur["room_asked"] = now
                    bot.send(f"/{cur['for']} @makeroom {name}")
                    bot.log(f"{cur['for']} couldn't take the {name} (too heavy) — asking them to drop coins for it")
                elif now - cur["room_asked"] >= ROOM_SECS:
                    cur.update(given=None, refused=False, room_asked=None, regives=n + 1)
            elif cur.get("gave_ok") or now - cur["given"] >= 3:
                bot.log(f"Gave a {name} to {cur['for']}" + ("" if cur.get("gave_ok") else
                                                           " (the game didn't say so — the @have round checks)"))
                if cur.get("gave_ok"):
                    # (Dan, 12-11: a raft bought and handed to a player without MudPilot, then asked '@have' again —
                    #  no answer, so another raft and the long way round. The game said they got it: they have it)
                    self.known_have[(cur["for"].lower(), cur["num"])] = (True, time.time())
                    self.given_to[(cur["for"].lower(), cur["num"])] = time.time()
                a["todo"].pop(0)
                a["at"], a["tries"] = None, 0
                if not a["todo"]:
                    bot.send("i")
            return True
        if cur["kind"] == "ask" and cur.get("trade") and self._trade_ready(cur, now):
            return True                               # (the items in hand, the NPC here — else waiting / gave up)
        if cur["kind"] == "ask":
            # 'ask commander orb' — the gnome commander hands over the bloodstone orb
            if bot.ready("errand_ask", 6):
                if a["tries"] >= SHOP_TRIES:
                    return self._give_up(f"Stopped: '{cur['cmd']}' didn't give the {w.item_name(cur['num'])}")
                a["tries"] += 1
                bot.send(cur["cmd"])
                bot.send("i")
            bot.status = f"Asking for the {w.item_name(cur['num'])}"
            return True
        if cur["kind"] == "shop":
            rc = self.s.remote
            nm = w.item_name(cur["num"])
            if rc.making_room():
                return True
            if not cur.get("roomed") and rc.needs_room(nm):
                cur["roomed"] = True
                bot.log(f"Too heavy to carry a {nm} — making room first (coins in the shop swapped, then dropped)")
                rc.make_room(nm, shop=True)
                return True
            if cur.get("broke") and a["tries"]:
                # 'You cannot afford …' to our own buy: to the bank now (p:errands, 2026-11-29: it made all 3 tries —
                # ~12 s and two more buys the game had already refused — before going)
                cur["broke"] = False
                if self._bank_for(cur, a):
                    bot.log(f"Can't afford the {nm} — to the bank first")
                    return True
                return self._give_up(f"Stopped: can't afford the {nm} (not enough cash on you, and no bank run)")
            if bot.ready("errand_buy", 6):
                if a["tries"] >= SHOP_TRIES:
                    # 0.8.201, bug hunt: only a bank run when it's money ("You cannot afford", or less cash than the
                    # price) — an empty shop withdrew 2,000+ copper, walked back, failed again, and the next lap
                    # sent us straight back. Out of stock: give up and leave that shop alone for 30 minutes
                    it_ = w.items.get(cur["num"]) or {}
                    base_ = int(it_.get("price") or 0) * self.COPPER[min(int(it_.get("currency") or 0), 4)]
                    st_ = bot.st
                    broke = cur.get("broke") or (st_.wealth is not None and st_.wealth < base_)
                    if broke and self._bank_for(cur, a):
                        return True
                    if not broke and cur.get("room"):
                        self._empty_shops = {**getattr(self, "_empty_shops", {}),
                                             (cur["num"], tuple(cur["room"])): now}
                        return self._give_up(f"Stopped: couldn't buy the {w.item_name(cur['num'])} — the shop seems "
                                             "to be out of them (not trying it again for 30 min)")
                    return self._give_up(f"Stopped: couldn't buy the {w.item_name(cur['num'])} (enough cash?)")
                a["tries"] += 1
                bot.send(f"buy {w.item_name(cur['num'])}")
                bot.send("i")
            return True
        # monster room: fight what's here (combat on) and pick the item up; re-read inventory now and then.
        # The monster that drops it is always fought, even if it's one you'd normally leave alone.
        if not bot.hunt_target:
            nm = re.sub(r"^drop:\s*|\s+[\d.]+%$", "", cur["what"]).strip().lower()
            mon = w.monster_names.get(nm)
            if mon:
                bot.hunt_target = a["hunt"] = mon
        if not cfg.auto_combat:
            cfg.auto_combat = True
            a["combat_on"] = True
            self.s.on_settings_changed()
            bot.log("Combat on — to get the item")
        if cur.get("summon") and bot.ready("errand_summon", 30):
            bot.send(cur["summon"])                  # 'touch statue': the obsidian statue comes out (gate key)
        if bot.ready("errand_inv", 20):
            bot.send("i")
        if now - a["at"] > WAIT_MINS * 60:
            return self._give_up(f"Stopped: no {w.item_name(cur['num'])} after {WAIT_MINS} min at {cur['what']}")
        bot.status = f"Waiting for {cur['what'].replace('drop: ', '')} — need its {w.item_name(cur['num'])}"
        return False
