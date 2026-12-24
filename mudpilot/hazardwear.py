"""Wear the item that stops a room's spell only where it's needed (Dan, 12-24 — an idea from mudengine): swamp boots
on for the swamp poison, a sapphire ring or fur cape for the freezing cold… then off again and what you had on back.

Only items you already carry, only armour / jewellery (never a weapon or off-hand: a swap mid-walk mustn't take your
weapon away), only for room spells that do damage (world.room_spells + world.negates, MME NegateSpell). The item
goes on a step before the room that hurts (the walk's next rooms) and comes off once neither this room nor the next
couple need it. Settings → Health: 'Put on what stops a room's damage there' (on by default)."""
from __future__ import annotations

import time

from .gamestate import worn_list
from .gearswap import parse_carrying
from .gearcalc import WORN_SLOT

LOOK_AHEAD = 2           # rooms of the walk ahead it looks at
CHECK_SECS = 1.5         # between looks
ANSWER_SECS = 4.0        # an 'eq' / 'remove' this long for the 'i' to show it


class HazardWear:
    def __init__(self, bot):
        self.bot = bot
        self.on = None           # {"item", "spells", "old", "t"} — what we put on, for what, what it replaced
        self._sent = 0.0

    def _rooms(self):
        b, st = self.bot, self.bot.st
        out = [tuple(st.room)] if st.room else []
        try:
            out += b.lights.upcoming(LOOK_AHEAD)
        except Exception:
            pass
        return out

    def _hurting(self, rooms) -> set:
        w = self.bot.s.world
        rs = getattr(w, "room_spells", {}) or {}
        out = set()
        for r in rooms:
            sp = rs.get(tuple(r))
            if sp and w.spell_damage(int(sp)) > 0 and not w.spell_items(int(sp)):
                out.add(int(sp))
        return out

    def _wearable(self, num):
        g = (getattr(self.bot.s.world, "gear", {}) or {}).get(int(num)) or {}
        worn = int(g.get("Worn") or 0)
        if int(g.get("ItemType") or 0) == 1 or worn <= 0 or worn == 12:
            return None                                # a weapon, an off-hand, or nothing you wear
        return WORN_SLOT.get(worn, "").lower() or None

    def tick(self) -> bool:
        b = self.bot
        st, cfg = b.st, b.cfg
        if not getattr(cfg, "hazard_wear", True) or st.in_combat or st.resting or not st.carrying:
            return False
        now = time.time()
        if now - self._sent < ANSWER_SECS or not b.ready("hazard_wear", CHECK_SECS):
            return False
        w = b.s.world
        need = self._hurting(self._rooms())
        worn = {n.lower() for n, _sl in worn_list(st.carrying)}
        if self.on:
            if self.on["item"].lower() not in worn:
                self.on = None                         # taken off (by hand, or a gear swap): not ours any more
            elif not (self.on["spells"] & need):
                item, old = self.on["item"], self.on["old"]
                self.on = None
                b.send(f"remove {item}")
                if old:
                    b.send(f"eq {old}")
                b.send("i")
                self._sent = now
                b.log(f"Taking off the {item} — past the rooms it was for" + (f"; the {old} back on" if old else ""))
                return True
            return False
        if not need:
            return False
        _worn, pack = parse_carrying(st.carrying)
        from .hazards import counters
        for sp in sorted(need):
            cands = [n for n in counters(w, sp) if self._wearable(n)]
            names = {n: w.item_name(n).lower() for n in cands}
            if any(nm in worn for nm in names.values()):
                continue                               # already wearing one
            have = [n for n in cands if names[n] in pack]
            if not have:
                continue
            num = have[0]
            item, slot = w.item_name(num), self._wearable(num)
            old = None
            if slot not in ("finger", "wrist"):        # (two of those: putting one on takes nothing off)
                old = next((n for n, sl in worn_list(st.carrying) if (sl or "").lower() == slot), None)
            covers = {s for s in need if num in counters(w, s)}
            self.on = {"item": item, "spells": covers, "old": old, "t": now}
            b.send(f"eq {item}")
            b.send("i")
            self._sent = now
            spn = (w.spells.get(sp) or {}).get("Name") or "the room's spell"
            b.log(f"Putting on the {item} for the {spn} ahead" + (f" (the {old} goes back on after)" if old else ""))
            return True
        return False
