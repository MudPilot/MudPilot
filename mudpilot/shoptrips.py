"""Bank and shop trips: deposit cash, sell loot, restock supplies — then back to the loop.

Like pMUD's Auto Deposit / Auto Sell / Auto Buy. Checked at the end of each lap (never mid-fight):
  * Deposit: carrying at least N copper worth → walk to the bank (yours, or the nearest one MME
    knows), deposit, come back.
  * Sell: carrying something on the sell list → the nearest shop that trades in it, sell, back.
  * Buy: fewer than "keep" of a supply (potions, scrolls, light sources…) → the nearest shop that
    sells it, buy up to "up to", back.
One trip per lap; each trip has a step limit so it never wanders across the realm.
"""
from __future__ import annotations

import re
import time

from .gamestate import parse_item_list

STEP_GAP = 1.3          # seconds between commands at the counter
# the counter saying no: the rest of that buy / sell list would only get the same answer (shop_bank hunt, 2026-12-06:
# 'buy rope and grapple' ×10 with cash for 5 sent five more after "You cannot afford", 1.3 s each; up to 20 buys /
# 40 sells after the first refusal). Wording: the game's (errands / scrolls), the sell ones from the practice server.
REFUSED_RE = re.compile(r"^(?:You cannot afford\b|You cannot (?:buy|sell) .+ here\b|You cannot (BUY|SELL) if you are not "
                        r"in a shop|The shopkeeper won't buy\b)", re.I)


def buy_rules(text: str) -> list:
    """'healing potion 3-10; torch 2-5' → [('healing potion', 3, 10), ('torch', 2, 5)]."""
    out = []
    for part in re.split(r"[;\n]", text or ""):
        m = re.match(r"^\s*(.+?)\s+(\d+)\s*-\s*(\d+)\s*$", part)
        if m:
            out.append((m.group(1).strip(), int(m.group(2)), max(int(m.group(2)), int(m.group(3)))))
    return out


def _norm(s):
    return re.sub(r"\s+", " ", (s or "").strip().lower())


def _count(have: dict, item: str) -> int:
    """How many of `item` a carried() dict holds. The game writes a stack in the plural ('6 runed stone cudgels'),
    the sell / restock lists in the singular — 0.8.227.7: Auto Sell counted 0 cudgels and never went."""
    n = _norm(item)
    for k in (n, n + "s", n + "es", n[:-1] if n.endswith("s") else None):
        if k and have.get(k):
            return have[k]
    return 0


# 'bal' (works anywhere): one block per bank — Buddy's trace 2026-12-07:
#   Your balance at Bank of Godfrey is:
#   On deposit: 6074766 copper farthings [60,747.66 gold crowns]
BAL_HEAD_RE = re.compile(r"^Your balance at (.+?) is:\s*$", re.I)
BAL_AMT_RE = re.compile(r"^On deposit:\s*([\d,]+) copper", re.I)

#  "You do not have enough to cover the toll of 5 gold crowns." — the gate says the amount every
#  time it turns us back, so this works whether or not MME's map knows the exit is a toll.
TOLL_SHORT_RE = re.compile(
    r"You do not have enough to cover the toll of\s+([\d,]+)\s+"
    r"(copper|silver|gold|platinum|runic)\b", re.I)

#  Same ladder as ShopTrips.COPPER, by name: the realm writes the coin, the map writes the index.
COIN_COPPER = {"copper": 1, "silver": 10, "gold": 100, "platinum": 10000, "runic": 1000000}


class _TollSpot:
    """Stands in for a path, so withdraw_for() can key its once-per-10-minutes guard on this gate
    and _back() has something to unpack. The return trip is the `after` hook, not a path."""

    def __init__(self, title):
        self.title = title
BAL_FRESH = 1800        # a 'bal' reading this old is still good enough to plan a training trip on

class ShopTrips:
    def __init__(self, session):
        self.s = session
        self.trip = None          # {"kind", "room", "cmds", "back", "t", "phase", "next_at", "why"}

    # ------------------------------------------------------------ where
    def banks(self) -> list:
        # MME ShopType 7 is a bank (older imports: go by the name)
        return [tuple(r) for sh in self.s.world.shops.values()
                if sh.get("type") == 7 or "bank" in (sh.get("name") or "").lower()
                for r in sh.get("rooms") or []]

    def bank_choices(self) -> list:
        """[(friendly name, (map, room))] for the bank dropdown: the room's own name ('Bank of Arlysia'), with the
        town the shop is named for when the room doesn't say it ('Bank of Delanon (Shadowmere)')."""
        w, out = self.s.world, []
        for sh in w.shops.values():
            name = (sh.get("name") or "").strip()
            if not (sh.get("type") == 7 or "bank" in name.lower()):
                continue
            town = " ".join(re.sub(r"(?i)\b(bank|of|the)\b", " ", name).split())
            for r in sh.get("rooms") or []:
                rm = w.room(tuple(r))
                label = (getattr(rm, "name", "") or "").strip()
                if not label or label.lower() == "bank":
                    label = name or f"Bank {r[0]}/{r[1]}"
                elif town and town.lower() not in label.lower():
                    label = f"{label} ({town})"
                out.append((label, (int(r[0]), int(r[1]))))
        return sorted(dict.fromkeys(out), key=lambda x: x[0].lower())

    def shop_ok(self, sh) -> bool:
        """A guild shop only serves its class; a shop MME marks not in game is skipped."""
        if not sh or sh.get("in_game") == 0:
            return False
        cls = int(sh.get("class") or 0)
        if cls:
            mine = (self.s.world.char or {}).get("class") if getattr(self.s.world, "char", None) else None
            if mine is not None and int(mine) != cls:
                return False
        return True

    def shops_for(self, item: str) -> list:
        """Rooms of shops MME says sell this item (they buy it too)."""
        w, n = self.s.world, _norm(item)
        rooms = []
        for src in (getattr(w, "gear", None) or {}, getattr(w, "items", None) or {}):
            for g in src.values():
                if _norm((g or {}).get("name")) != n:
                    continue
                for num in re.findall(r"Shop #(\d+)", (g or {}).get("obtained", "") or ""):
                    if not self.shop_ok(w.shops.get(int(num))):
                        continue
                    for r in (w.shops.get(int(num)) or {}).get("rooms") or []:
                        rooms.append(tuple(r))
        return list(dict.fromkeys(rooms))

    def sell_shops(self, item: str) -> list:
        """Rooms of shops that buy this item: the ones that sell it, and any whose stock list holds it, restocking or
        not (0.8.227.7: runed stone cudgels have no 'Obtained From' — Exquisite Blunt, 14/1782, lists them with Max
        300 and no restock, so the cudgel sell trip found no shop). Not for buying: those shops never have one."""
        w, n = self.s.world, _norm(item)
        rooms = self.shops_for(item)
        nums = {k for k, it in (getattr(w, "items", None) or {}).items() if _norm((it or {}).get("name")) == n}
        if nums:
            for sh in (getattr(w, "shops", None) or {}).values():
                if self.shop_ok(sh) and any(int(sl[0]) in nums for sl in (sh.get("stock") or [])):
                    rooms += [tuple(r) for r in sh.get("rooms") or []]
        return list(dict.fromkeys(rooms))

    COPPER =(1, 10, 100, 10000, 1000000)         # copper, silver, gold, platinum, runic

    def price(self, num, markup=0) -> int:
        """What a shop asks for item #num, in copper: MME's price plus the shop's markup, then the Charm discount
        (MudPlay's formula: base + Fix(base*Markup/100), then ×(1 − (Fix(Charm/5) − 10)/100))."""
        it = (getattr(self.s.world, "items", None) or {}).get(int(num)) or {}
        base = int(it.get("price") or 0) * self.COPPER[min(max(int(it.get("currency") or 0), 0), 4)]
        p = base + int(base * int(markup or 0) / 100)
        charm = int(getattr(self.s.state, "charm", 0) or 0)
        if charm:
            p = int(p * (1 - ((charm // 5) - 10) / 100))
        return max(p, 0)

    def stocked_at(self, num) -> list:
        """[(room, shop number, price)] of shops whose stock slots hold item #num (0.8.200, from the MudPlay
        review: the shop's own stock list beats the item's 'Obtained From' text). A slot that never restocks
        (Max or % of 0) doesn't count, nor does a guild shop for another class. Older imports without stock
        lists fall back to 'Obtained From'."""
        w, out = self.s.world, []
        any_stock = False
        for sn, sh in (getattr(w, "shops", None) or {}).items():
            stock = sh.get("stock")
            if stock is None:
                continue
            any_stock = True
            if not self.shop_ok(sh):
                continue
            for slot in stock:
                if int(slot[0]) != int(num):
                    continue
                mx, pct = (int(slot[1]), int(slot[4])) if len(slot) > 4 else (1, 1)
                if mx <= 0 or pct <= 0:
                    continue
                for r in sh.get("rooms") or []:
                    out.append((tuple(r), sn, self.price(num, sh.get("markup"))))
                break
        if not any_stock:
            name = (getattr(self.s.world, "items", None) or {}).get(int(num), {}).get("name")
            out = [(r, 0, self.price(num)) for r in self.shops_for(name or "")]
        return list(dict.fromkeys(out))

    def _nearest(self, rooms, limit):
        b, here = self.s.bot, self.s.state.room
        if not here:
            return None, None
        best = None
        # (errands_sim 2026-12-01: weighing every bank wrote "Go to: careful — … 8 dangerous lair(s), e.g. Dirt Path
        #  17/4" for a bank 5 rooms away, and used up that note's 2 minutes for the real walk)
        # (goto_sweep 2026-12-06: a whole Go to plan for every bank — 8 on Paradigm — took 2-5 s here, 12-20 s cold,
        #  at every lap end while 'deposit' was due and no bank was within reach (Tidepool 13/503: none is), on the
        #  window's thread. A room more than `limit` exits away by any exit at all can't be within `limit`: not planned)
        near = self._within(here, limit)
        rooms = [r for r in rooms if r == here or near is None or tuple(r) in near]
        b._quiet_plan = True
        try:
            for r in rooms:
                rt = b.plan_route(here, r) if r != here else []
                if rt is None or len(rt) > limit:
                    continue
                if best is None or len(rt) < best[1]:
                    best = (r, len(rt))
        finally:
            b._quiet_plan = False
        return best if best else (None, None)

    def _within(self, here, limit) -> set | None:
        """Rooms at most `limit` exits from here over every exit the map has (any door, gate, item teleport or random
        drop counted as open) — no route can take fewer steps than this. None = no limit worth checking."""
        w = self.s.world
        rooms = getattr(w, "rooms", None)
        r0 = rooms.get(tuple(here)) if rooms else None
        if not r0 or not r0.exits or limit is None or limit >= 5000:
            return None                              # (a room the map has no way out of: leave it to the planner)
        extra = {}
        for d_ in (getattr(w, "item_casts", None) or {}, getattr(w, "scatter", None) or {}):
            for cur, pairs in d_.items():
                extra.setdefault(cur, []).extend(ex.to for ex, _x in pairs)
        seen, front = {tuple(here)}, [tuple(here)]
        for _ in range(int(limit)):
            nxt = []
            for cur in front:
                r = rooms.get(cur)
                for to in [ex.to for ex in (r.exits.values() if r else ())] + extra.get(cur, []):
                    to = tuple(to)
                    if to not in seen:
                        seen.add(to)
                        nxt.append(to)
            if not nxt:
                break
            front = nxt
        return seen

    # ------------------------------------------------------------ what's needed
    def carried(self) -> dict:
        """What's in your pack, by name. Worn gear doesn't count (0.8.201, bug hunt: a worn "platinum ring"
        counted toward 'sell' above keep 1, so the equipped one went up for sale too)."""
        from .gamestate import WORN_PART_RE
        out = {}
        for qty, name in parse_item_list(self.s.state.carrying or ""):
            if WORN_PART_RE.match(name.strip()):
                continue
            name = re.sub(r"\s*\([^)]*\)\s*$", "", name)
            out[_norm(name)] = out.get(_norm(name), 0) + qty
        return out

    FAIL_COOLDOWN = 1800      # a buy / sell / deposit that changed nothing: not again for 30 minutes

    def failed_lately(self, kind, item) -> bool:
        t = (getattr(self, "_failed", None) or {}).get((kind, _norm(item)))
        return bool(t) and time.time() - t < self.FAIL_COOLDOWN

    def price_of(self, item) -> int:
        """Cheapest price of one `item` in copper (0 = unknown)."""
        n = _norm(item)
        num = next((k for k, it in ((getattr(self.s.world, "items", None) or {}).items())
                    if _norm((it or {}).get("name")) == n), None)
        if num is None:
            return 0
        try:
            return min((p for _r, _s, p in self.stocked_at(num) if p), default=0) or self.price(num)
        except Exception:
            return 0

    def _note_result(self, t):
        """0.8.201, bug hunt: out of cash, out of stock, or the shop won't take it — the trip changed nothing, and
        the next lap went straight back for the same thing, forever. Remember it for FAIL_COOLDOWN."""
        if not t.get("checked") or t.get("kind") not in ("buy", "sell", "deposit", "withdraw"):
            return
        st, now = self.s.state, time.time()
        if t["kind"] == "withdraw":
            # (errands_sim 2026-12-01: an empty account read "withdraw done" and the walk went on to the shop broke)
            if st.wealth is not None and t.get("wealth0") is not None and st.wealth <= t["wealth0"]:
                self.s.log("Trip: the bank gave nothing — not enough in the account?")
            return
        failed = self._failed = {k: v for k, v in (getattr(self, "_failed", None) or {}).items()
                                 if now - v < self.FAIL_COOLDOWN}
        if t["kind"] == "deposit":
            if st.wealth is not None and st.wealth >= (t.get("wealth0") or 0) > 0:
                failed[("deposit", "")] = now
                self.s.log("Trip: the deposit didn't take — not trying again for 30 minutes")
            return
        have, before = self.carried(), t.get("have0") or {}
        for c in t.get("items") or []:
            k = _norm(c)
            if _count(have, k) == _count(before, k):
                failed[(t["kind"], k)] = now
                self.s.log(f"Trip: couldn't {t['kind']} the {c} — not trying again for 30 minutes")

    def next_trip(self):
        """(kind, room, [commands], why) or None."""
        cfg, st = self.s.settings, self.s.state
        lim = int(cfg.trip_max_steps or 60)
        # (report 12-29: coins picked up since the last 'i' count — st.wealth alone went stale after a login)
        wealth = st.wealth_now() if hasattr(st, "wealth_now") else st.wealth
        if cfg.auto_deposit_on and wealth and wealth >= int(cfg.deposit_at_copper or 0) > 0 \
                and not self.failed_lately("deposit", ""):
            bank = tuple(int(x) for x in cfg.bank_room.split("/")) if re.match(r"^\d+/\d+$", cfg.bank_room or "") else None
            room, n = (bank, 0) if bank else self._nearest(self.banks(), lim)
            if room:
                cmd = (cfg.deposit_cmd or "deposit {copper}").replace("{copper}", str(wealth))
                return "deposit", room, [cmd], f"carrying {wealth:,} copper worth"
        have = self.carried()
        party_full = bool(cfg.auto_sell_on and getattr(cfg, "auto_sell_party_full", False))
        if party_full and not self.party_full():
            pass                                     # still room in someone's pack: keep piling up
        elif cfg.auto_sell_on:
            # 0.8.201 (Dan): with Drop cheap loot on, what a shop pays next to nothing for isn't worth the walk, and
            # the valuable things chests gave (chestloot.py) go along — never more than the chests gave
            cl = getattr(self.s, "chestloot", None)
            chest = cl.to_sell(have) if cl is not None else {}
            cheap = lambda i: bool(cfg.loot_drop_cheap and cl is not None and cl.value(i) is not None
                                   and not cl.worth_selling(i))
            sell = [i for i in (cfg.auto_sell_items or []) if _count(have, i)
                    and _count(have, i) > int(self.s.bot.item_rule(i).get("keep") or 0)
                    and not self.failed_lately("sell", i) and not cheap(i)]
            listed = {_norm(i) for i in sell}
            sell += [k for k in chest if k not in listed and not self.failed_lately("sell", k)]
            for item in sell:
                # a 'party's full' trip goes whatever the distance: the walk is the point (Exquisite Weaponry is ~220
                # rooms from the cudgel loop)
                room, _n = self._nearest(self.sell_shops(item), 100000 if party_full else lim)
                if room:
                    group = [i for i in sell if room in self.sell_shops(i)]
                    cmds = []
                    for i in group:
                        n = ((_count(have, i) or 1) - int(self.s.bot.item_rule(i).get("keep") or 0)
                             if _norm(i) in listed else chest.get(_norm(i), 0))
                        cmds += [f"sell {i}"] * max(n, 0)
                    if party_full:
                        return "sell", room, cmds[:40], "the party's full — selling " + ", ".join(group)
                    return "sell", room, cmds[:40], "selling " + ", ".join(group)
        if cfg.auto_buy_on:
            for item, keep, upto in buy_rules(cfg.auto_buy):
                if not item or _count(have, item) >= keep or self.failed_lately("buy", item):
                    continue
                p = self.price_of(item)
                if p and st.wealth is not None and st.wealth < p:
                    continue                          # can't afford even one: not a walk there and back every lap
                room, _n = self._nearest(self.shops_for(item), lim)
                if room:
                    n = max(1, upto - _count(have, item))
                    return "buy", room, [f"buy {item}"] * min(n, 20), f"only {_count(have, item)} {item} left"
        return None

    # ------------------------------------------------------------ sell when the party's full (0.8.227.7)
    PARTY_ARRIVE_SECS = 30     # at the shop: how long to wait for a follower to walk in
    PARTY_SELL_SECS = 150      # …and for everyone told to sell to say they're done

    def party_full(self) -> bool:
        """Nobody in the party has room for another of the sell list: me (my encumbrance) and each MudPilot member
        (their 'free=' in party sync). Dan, 2026-11-25: Miserable and Revolution pile up runed stone cudgels and walk
        to Exquisite Weaponry once both are full. An older MudPilot that doesn't tell its room doesn't count."""
        cfg, st, b = self.s.settings, self.s.state, self.s.bot
        ws = [b.item_weight(i) for i in (cfg.auto_sell_items or [])]
        need = min((w for w in ws if w > 0), default=50)
        if not st.enc:
            return False
        if st.enc[1] - st.enc[0] >= need:
            return False
        try:
            room = self.s.partysync.free_room() if st.party else {}
        except Exception:
            room = {}
        for n, f in room.items():
            if f is not None and f >= need:
                if b.ready("sell_party_room", 600):
                    self.s.log(f"Auto Sell: my pack's full — waiting till {n}'s is too ({f} free, a "
                               f"{need}-weight item fits)")
                return False
        return True

    def sell_here(self, items, who) -> bool:
        """A follower at the shop on the leader's 'party's full' trip: read the pack, sell `items` down to my own
        'keep', then tell `who` we're done."""
        st = self.s.state
        if self.trip:
            self.s.log(f"Trip: {who} asked me to sell, but I'm on a trip already")
            return False
        self.trip = {"kind": "sell", "room": st.room, "cmds": [], "back": None, "t": time.time(),
                     "phase": "count", "next_at": time.time() + 2.5, "why": f"{who}'s party sell",
                     "sell_list": list(items), "tell": who, "items": [], "have0": {}, "wealth0": st.wealth}
        self.s.log(f"Trip: {who} is selling at the shop — selling my {', '.join(items)} too")
        self.s.send("i", from_bot=True)
        return True

    def _count_sells(self, t):
        have, b = self.carried(), self.s.bot
        cmds = []
        for i in t.get("sell_list") or []:
            n = _count(have, i) - int(b.item_rule(i).get("keep") or 0)
            cmds += [f"sell {i}"] * max(n, 0)
        t["cmds"], t["have0"] = cmds[:40], have
        t["items"] = [i for i in t.get("sell_list") or [] if f"sell {i}" in cmds]
        t["phase"] = "doing"
        if not cmds:
            self.s.log("Trip: nothing of those to sell")

    def _party_sell(self, t, now) -> bool:
        """Leader, own selling done: tell each MudPilot follower here to sell theirs, wait for their 'sold'.
        True = still waiting."""
        ps, st = self.s.partysync, self.s.state
        if "party_t" not in t:
            t["party_t"], t["told"] = now, {}
            t["sell_list"] = list(t.get("items") or [])
        here = {p.split()[0].strip(".,").lower() for p in ((st.view.players if st.view else []) or []) if p.split()}
        members = [n for n in ps.peers if n.lower() in {m.lower() for m in ps.members()}]
        if now - t["party_t"] < self.PARTY_ARRIVE_SECS:
            for n in members:
                if n.lower() in here and n.lower() not in t["told"]:
                    t["told"][n.lower()] = now
                    self.s.send(f"/{n} @mpsync sell {';'.join(t['sell_list'])}", from_bot=True)
                    self.s.log(f"Trip: told {n} to sell theirs")
            if len(t["told"]) < len(members):
                return True
        waiting = [n for n in members if n.lower() in t["told"]
                   and ps.peers[n].get("sold_t", 0) < t["told"][n.lower()]]
        if waiting and now - t["party_t"] < self.PARTY_SELL_SECS:
            return True
        if waiting:
            self.s.log(f"Trip: {', '.join(waiting)} didn't say they'd sold — going back anyway")
        return False

    # ------------------------------------------------------------ bank balances
    def note_bal_line(self, text):
        """Read 'bal': which bank holds how much (accounts are per bank — Godfrey's gold isn't at Silvermere)."""
        t = (text or "").strip()
        m = BAL_HEAD_RE.match(t)
        if m:
            if time.time() - getattr(self, "bal_at", 0) > 5:
                self.balances = {}                   # a new listing
            self._bal_name = m.group(1).strip()
            self.bal_at = time.time()
            return
        m = BAL_AMT_RE.match(t)
        if m and getattr(self, "_bal_name", None):
            self.balances = getattr(self, "balances", {})
            self.balances[self._bal_name] = int(m.group(1).replace(",", ""))
            self.bal_at = time.time()
            self._bal_name = None

    def bal_fresh(self, secs=BAL_FRESH) -> bool:
        return time.time() - getattr(self, "bal_at", 0) < secs

    def ask_bal(self, every=300) -> bool:
        """Send 'bal' (at most every `every` s). True = sent."""
        if time.time() - getattr(self, "_bal_asked", 0) < every:
            return False
        self._bal_asked = time.time()
        self.s.bot.send("bal")
        return True

    def bank_balance(self, room):
        """What's in our account at the bank in this room (0 = no account there), None = never read."""
        if not getattr(self, "bal_at", 0):
            return None
        names = [(sh.get("name") or "") for sh in self.s.world.shops.values()
                 if tuple(room) in {tuple(r) for r in sh.get("rooms") or []}]
        r = self.s.world.room(tuple(room))
        names += [r.name] if r else []
        norm = lambda x: re.sub(r"[^a-z ]", "", x.lower()).replace("the ", "").strip()
        best = 0
        for bank, amt in (getattr(self, "balances", {}) or {}).items():
            b = norm(bank)
            if b and any(n and (b == norm(n) or b in norm(n) or norm(n) in b) for n in names):
                best = max(best, amt)
        return best

    def near_bank_with(self, need, limit=None):
        """The nearest bank within `limit` steps (default: the trip limit) holding at least `need` copper for us."""
        lim = int(limit or self.s.settings.trip_max_steps or 60)
        rooms = [r for r in self.banks() if (self.bank_balance(r) or 0) >= need]
        if not rooms:
            return None
        room, _n = self._nearest(rooms, lim)
        return room

    def near_bank_balance(self, limit=None) -> int:
        """Most we could take out at a bank within `limit` steps (0 if none, or never read)."""
        lim = int(limit or self.s.settings.trip_max_steps or 60)
        rooms = [r for r in self.banks() if (self.bank_balance(r) or 0) > 0]
        best = 0
        for r in sorted(rooms, key=lambda r: -(self.bank_balance(r) or 0)):
            room, _n = self._nearest([r], lim)
            if room:
                best = max(best, self.bank_balance(r) or 0)
                break
        return best

    def withdraw_for(self, mp, loop, short, why="the toll", after=None, room=None) -> bool:
        """pMUD: short of a toll (or a boat fare) → the nearest bank, withdraw what's missing (plus a little),
        then on with the path. Once per path per 10 minutes, so an empty account can't loop.
        after: called instead of going back to the path (0.8.200: auto-train's fee — back to the trainer, not the
        loop; it doesn't need the toll setting, it's part of auto-train)."""
        cfg = self.s.settings
        if self.trip or (not cfg.toll_bank_run and after is None):
            return False
        key = getattr(mp, "title", "") if after is None else f"training:{getattr(mp, 'title', '')}"
        last = getattr(self, "_withdrew", {})
        if time.time() - last.get(key, 0) < 600:
            return False
        if room is None:
            room, _n = self._nearest(self.banks(), int(cfg.trip_max_steps or 60) * 2)
        if not room:
            return False
        amt = int(short * 1.1) + 100
        self.bal_at = 0                               # (the balance changes: read it again before the next plan)
        self._withdrew = {**last, key: time.time()}
        cmd = (cfg.withdraw_cmd or "withdraw {copper}").replace("{copper}", str(amt))
        self.trip = {"kind": "withdraw", "room": room, "cmds": [cmd], "back": (mp, loop), "t": time.time(),
                     "phase": "going", "next_at": 0, "why": f"{short:,} copper short for {why}", "after": after,
                     "wealth0": self.s.state.wealth}
        r = self.s.world.room(room)
        self.s.log(f"Trip: {short:,} copper short for {why} on {key} — to the bank at "
                   f"{r.name if r else ''} ({room[0]}/{room[1]}) first")
        if self.s.state.room == room:
            self.trip["phase"] = "doing"
            return True
        if not self.s.bot.goto(room):
            self.trip = None
            return False
        return True

    # ------------------------------------------------------------ running
    def lap_end(self, mp) -> bool:
        """End of a lap on a loop: go on a trip if one is due. True = we're off."""
        if self.trip or not (self.s.settings.auto_deposit_on or self.s.settings.auto_sell_on or self.s.settings.auto_buy_on):
            return False
        t = self.next_trip()
        if not t:
            return False
        kind, room, cmds, why = t
        return self.start_trip(mp, kind, room, cmds, why)

    def start_trip(self, mp, kind, room, cmds, why) -> bool:
        """Off to `room`, send `cmds` there, read the pack, back to the loop `mp`. Also how auto-light buys its
        lights (0.8.200). True = we're off."""
        if self.trip:
            return False
        b = self.s.bot
        if kind == "deposit":
            self.bal_at = 0                           # (the balance changes: read it again before the next plan)
        self.trip = {"kind": kind, "room": room, "cmds": list(cmds), "back": (mp, True), "t": time.time(),
                     "phase": "going", "next_at": 0, "why": why,
                     # 'sell when the party's full': the MudPilot followers sell theirs at the shop too
                     "party": bool(kind == "sell" and getattr(self.s.settings, "auto_sell_party_full", False)
                                   and self.s.state.party),
                     # what to compare after the closing 'i' (a trip that changed nothing goes on a cooldown)
                     "items": list(dict.fromkeys(c.split(" ", 1)[1] for c in cmds
                                                 if c.startswith(("buy ", "sell ")) and " " in c)),
                     "have0": self.carried(), "wealth0": self.s.state.wealth}
        r = self.s.world.room(room)
        self.s.log(f"Trip: {kind} at {r.name if r else ''} ({room[0]}/{room[1]}) — {why}; back to {mp.title} after")
        if self.s.state.room == room:
            self.trip["phase"] = "doing"
            b.walking = False
            return True
        if not b.goto(room):
            self.s.log("Trip: no route — carrying on with the loop")
            self.trip = None
            return False
        return True

    def tick(self):
        t = self.trip
        if not t:
            return
        s, b, st = self.s, self.s.bot, self.s.state
        now = time.time()
        if not s.telnet.connected or st.dead:
            self.trip = None
            return
        if st.in_combat or st.resting:
            return
        if t["phase"] == "going":
            if st.room == t["room"] and not b.walking:
                t["phase"], t["next_at"] = "doing", now + 1.0
            elif not b.walking and now - t["t"] > 5:
                if str(b.status).startswith(("Stopped by you", "Hung up")):
                    s.log("Trip: cancelled (you stopped it)")
                    self.trip = None
                elif now - t["t"] > 30:
                    self._back("the walk there stopped")
            elif now - t["t"] > (3600 if t.get("party") else 900):    # a party's-full trip can be ~220 rooms
                self._back("took too long")
            return
        if t["phase"] == "count":
            if now >= t["next_at"]:
                self._count_sells(t)
            return
        if t["phase"] == "doing" and now >= t["next_at"]:
            if t["cmds"]:
                t["last"] = t["cmds"].pop(0)
                s.send(t["last"], from_bot=True)
                t["next_at"] = now + STEP_GAP
            elif not t.get("checked"):
                t["checked"] = True                   # see what you're carrying now (cash for the toll)
                s.send("i", from_bot=True)
                t["next_at"] = now + 2.5
            elif t.get("party") and t.get("back") and self._party_sell(t, now):
                t["next_at"] = now + 1.0
            else:
                self._back(f"{t['kind']} done")

    def note_line(self, text):
        """At the counter: a refusal of the last buy / sell drops the rest of the same — they'd only be refused too.
        Not being in a shop at all drops every one."""
        if self.toll_short(text):
            return                             # (12-17) turned back at a toll gate: off to the bank
        t = self.trip
        if not t or t.get("phase") != "doing" or not t.get("cmds") or t.get("checked"):
            return
        m = REFUSED_RE.match((text or "").strip())
        if not m:
            return
        if m.group(1):
            left = [c for c in t["cmds"] if not c.lower().startswith(("buy ", "sell "))]
        else:
            left = [c for c in t["cmds"] if c != t.get("last")]     # (a sell list can hold other things this shop takes)
        if len(left) < len(t["cmds"]):
            self.s.log(f"Trip: {text.strip()} — not sending the other {len(t['cmds']) - len(left)}")
            t["cmds"] = left

    def toll_short(self, text) -> bool:
        """The gate turned us back for want of money: to the bank, draw the difference, come back.

        True = a trip started. Carried copper is st.wealth; if we have not read it yet, treat the
        whole toll as missing — drawing a little too much costs nothing, standing at a gate we
        cannot pay costs the walk."""
        m = TOLL_SHORT_RE.search(text or "")
        if not m:
            return False
        try:
            toll = int(m.group(1).replace(",", "")) * COIN_COPPER[m.group(2).lower()]
        except Exception:
            return False
        s, cfg = self.s, self.s.settings
        if self.trip:
            return False                       # already off on one
        if not getattr(cfg, "toll_bank_run", True):
            # withdraw_for skips its own check when `after` is set, so ask here: the box is off,
            # and that is the owner's answer, not something to route around
            if getattr(self, "_toll_off_said", 0) < time.time() - 300:
                self._toll_off_said = time.time()
                s.log(f"The gate wants {toll:,} copper and we are short — "
                      "'Short for a toll: go to the bank and withdraw it first' is off")
            return False
        have = int(getattr(s.state, "wealth", 0) or 0)
        short = max(toll - have, 0) or toll
        room = s.state.room
        if not room:
            return False
        spot = _TollSpot("the toll gate at %s/%s" % (room[0], room[1]))
        s.log(f"Toll gate: {toll:,} copper to pass and we have {have:,} — going to the bank for the rest")
        return self.withdraw_for(spot, False, short, why="the toll",
                                 after=lambda r=room: s.bot.goto(r))

    def _back(self, why):
        t, self.trip = self.trip, None
        try:
            self._note_result(t)
        except Exception:
            pass
        if t.get("back") is None:
            # a follower's sell on the leader's 'party's full' trip: say we're done — the leader walks us back
            self.s.log(f"Trip: {why}")
            if t.get("tell"):
                self.s.send(f"/{t['tell']} @mpsync sold", from_bot=True)
            return
        mp, loop = t["back"]
        if t.get("after"):
            self.s.log(f"Trip: {why}")
            t["after"]()                               # (auto-train: back to the trainer)
            return
        self.s.log(f"Trip: {why} — back to {mp.title}")
        if t.get("goto"):
            self.s.bot.goto_bg(t["goto"], then=t.get("then"))   # cash for an item: plan it again — the item check buys it
            return
        self.s.bot.start_path(mp, loop=loop, checked=not t.get("recheck"))

    def reset(self, why=""):
        self.trip = None
