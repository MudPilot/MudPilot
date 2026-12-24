"""Gear modes: different gear for walking, fighting, resting, meditating and PvP, swapped by itself.

Like pMUD's gear profiles. Capture what you're wearing as a mode (Settings → Loot → Gear modes):
e.g. put your mana-regen ring and robe on, sit down to meditate, Capture → Meditate. From then
on, MudPilot swaps them in when you meditate and back to your Base gear when you stand up.
A slot a mode doesn't mention keeps its Base item. Swaps are best-effort: an item you no longer
carry is skipped (and said once); a swap never holds up walking or fighting. Gear changes in a fight
cost a round in MajorMUD, so Combat gear goes on as the fight starts, not round by round.
"""
from __future__ import annotations

import time

from .gamestate import worn_list, WIELD_SLOTS

MODES = ("base", "combat", "rest", "meditate", "pvp")
LABEL = {"base": "Base (walking)", "combat": "Combat", "rest": "Rest", "meditate": "Meditate", "pvp": "PvP"}
SLOTS = {"finger": 2, "wrist": 2, "worn": 2}    # slots that hold two items
SETTLE = 1.5          # a mode has to hold this long before swapping (no flapping)
GIVE_UP_TRIES = 2     # sent this many times and still not on: the game won't take it —
GIVE_UP_SECS = 1800   # leave it alone this long (and say so once)


class GearModes:
    def __init__(self, session):
        self.s = session
        self.current = "base"
        self._want = None
        self._since = 0.0
        self._applied = None
        self._missing_said: set = set()
        self._sent_at = 0.0
        # 0.8.227.14 (Revolution's trace: 'wield runed petrified staff' + 'i' 209 times in 20 min, every one answered
        # "Your command had no effect." — the game won't let him wield it): item → [times sent, last sent]; cleared
        # when it's seen on, skipped for GIVE_UP_SECS after GIVE_UP_TRIES that didn't stick
        self._tried: dict = {}

    # ------------------------------------------------------------ which mode
    def mode_now(self) -> str:
        st, x = self.s.state, self.s.bot.x
        if getattr(x, "pvp_target", None):
            return "pvp"
        if st.in_combat:
            return "combat"
        if st.resting:
            return "meditate" if st.meditating else "rest"
        return "base"

    def sets(self) -> dict:
        return dict(self.s.settings.gear_modes or {})

    def capture(self, mode: str) -> dict:
        """What you're wearing now becomes that mode's gear."""
        worn = worn_list(self.s.state.carrying)
        gm = self.sets()
        got: dict = {}
        for item, slot in worn:
            got.setdefault(slot, []).append(item)
        gm[mode] = {slot: items[0] if len(items) == 1 else items for slot, items in got.items()}
        self.s.settings.gear_modes = gm
        self.s.settings.save()
        self.s.log(f"Gear modes: captured {LABEL.get(mode, mode)} — {len(worn)} items")
        return gm[mode]

    def clear(self, mode: str):
        gm = self.sets()
        gm.pop(mode, None)
        self.s.settings.gear_modes = gm
        self.s.settings.save()

    def wanted(self, mode: str) -> dict:
        """slot → item, or [items] for a slot that holds two (Base filled in for slots the mode doesn't set).
        Hunt 12-20: a stock board shows a two-hander as "(Two handed)" and a one-hander as "(Weapon Hand)" — two
        weapon slots, so Base's sword and Combat's two-hander were both 'wanted' and each plan wielded the other one.
        Every weapon slot is one slot here; a mode whose own weapon takes both hands doesn't get Base's off-hand item."""
        gm = self.sets()
        out = _canon_set(gm.get("base"))
        if mode != "base":
            mine = _canon_set(gm.get(mode))
            if WEAPON in mine and not any(_is_off(k) for k in mine) and self._two_handed(mine[WEAPON], mode):
                out = {k: v for k, v in out.items() if not _is_off(k)}
            out.update(mine)
        return out

    def _two_handed(self, item, mode=None) -> bool:
        """MME says it's a two-hander, or the mode was captured with it in a two-handed slot."""
        items = _items(item)
        if not items:
            return False
        nm = items[0].lower()
        if mode is not None:
            raw = (self.sets().get(mode) or {})
            if any(k.lower() in TWO_HAND_SLOTS and nm in [i.lower() for i in _items(v)] for k, v in raw.items()):
                return True
        gear = getattr(getattr(self.s, "world", None), "gear", None) or {}
        g = next((x for x in gear.values() if (x.get("name") or "").lower() == nm), None)
        return bool(g) and int(g.get("WeaponType") or 0) in (1, 3)

    # ------------------------------------------------------------ swapping
    def plan(self, mode: str) -> list:
        """Commands to go from what's worn to what the mode wants. Finger, Wrist and Worn hold two: an item comes
        off only if another mode put it on (it's in another mode's set for that slot, not this one's) or a wanted
        item needs its place — never to leave a slot empty. Revolution (2026-11-06): Base kept one item per slot,
        so the second wrist/Worn item looked wrong — the sunstone wristband and the sash of the arch-mage came
        off and 'wear diamond emblem' went to an emblem already on."""
        worn: dict = {}
        for item, slot in worn_list(self.s.state.carrying):
            worn.setdefault(_canon(slot), []).append(item)
        want = self.wanted(mode)
        if not want:
            return []
        # the weapon first (an off-hand item won't go on beside the two-hander still in hand), and an off-hand item
        # the mode doesn't want off before a two-hander goes on
        want = dict(sorted(want.items(), key=lambda kv: kv[0] != WEAPON))
        free_hand = []
        wpn = _items(want.get(WEAPON))
        if wpn and wpn[0].lower() not in [h.lower() for h in worn.get(WEAPON, [])] and self._two_handed(wpn[0]):
            keep_off = {i.lower() for k, v in want.items() if _is_off(k) for i in _items(v)}
            free_hand = [h for k, hs in worn.items() if _is_off(k) for h in hs if h.lower() not in keep_off]
        cmds = []
        carried = (self.s.state.carrying or "").lower()
        now = time.time()
        for _slot, _have in worn.items():
            for h in _have:
                self._tried.pop(h.lower(), None)         # it's on: it can be worn after all
        # 0.8.227.10 (Dan: Combat gear swapped the phoenix feather off for the rainbow stone in the Temple of Fire): a
        # slot holding what stops this room's spell is left alone
        try:
            keep = self.s.bot.kept_worn()            # (and what you put on yourself, 10 min)
        except Exception:
            keep = set()
        planned: set = set()
        for slot, items in want.items():
            items = _items(items)
            have = list(worn.get(slot, []))
            if keep and any(h.lower() in keep for h in have):
                continue
            low = [h.lower() for h in have]
            need = []
            # (2026-11-29, Revolution: his Meditate set had the faded shawl under Worn, Base under Back — 'wear faded
            #  shawl' ~640 times a day, the give-up never came as it's always on. An item has one slot in the game:
            #  on in another slot = on)
            elsewhere = {h.lower() for s_, hs in worn.items() if s_.lower() != slot.lower() for h in hs}
            for item in items:
                if item.lower() in low:
                    low.remove(item.lower())
                    continue
                if item.lower() in elsewhere or item.lower() in planned:
                    continue                             # (or already going on for another slot)
                if item.lower() not in carried:
                    if item not in self._missing_said:
                        self._missing_said.add(item)
                        self.s.log(f"Gear modes: {item} isn't in your inventory — skipped")
                    continue
                tr = self._tried.get(item.lower())
                if tr and tr[0] >= GIVE_UP_TRIES:
                    if now - tr[1] < GIVE_UP_SECS:
                        if len(tr) < 3:
                            tr.append(True)
                            self.s.log(f"Gear modes: {item} didn't go on after {tr[0]} tries (the game won't take "
                                       f"it?) — leaving it for {GIVE_UP_SECS // 60} min")
                        continue
                    self._tried.pop(item.lower(), None)  # time's up: try again
                need.append(item)
            planned.update(i.lower() for i in need)
            if not need:
                continue
            mine = {i.lower() for i in items}
            others = {i.lower() for m, g in self.sets().items() if m != mode
                      for i in _items(_canon_set(g).get(slot))}
            # spare = worn here and not wanted; mode gear (another mode's) goes first
            spare = sorted((h for h in have if h.lower() not in mine), key=lambda h: h.lower() not in others)
            room = max(SLOTS.get(slot.lower(), 1), len(have)) - len(have)
            off = [h for h in spare if h.lower() in others]
            off += spare[len(off):len(off) + max(0, len(need) - room - len(off))]
            verb = "wield" if slot.lower() in WIELD_SLOTS else "wear"
            if slot == WEAPON:
                # 'wield' swaps the weapon in hand by itself: a 'remove' first only left us bare-handed whenever the
                # new one wouldn't go on ("Your command had no effect.", a two-hander beside a shield) — hunt 12-20
                cmds += [f"remove {h}" for h in free_hand]
                off, room = [], max(room, len(need))
            for k, item in enumerate(need):
                if k < len(off):
                    cmds.append(f"remove {off[k]}")
                elif room <= 0:
                    break                                # nothing we may take off: leave it
                else:
                    room -= 1
                cmds.append(f"{verb} {item}")
        return cmds

    def tick(self):
        s, cfg = self.s, self.s.settings
        if not cfg.gear_modes_on or not s.telnet.connected or not s._entered or not self.sets():
            return
        now = time.time()
        mode = self.mode_now()
        if mode != self._want:
            self._want, self._since = mode, now
            return
        if mode == self._applied or now - self._since < (0.2 if mode in ("combat", "pvp") else SETTLE):
            return
        if now - self._sent_at < 3 or not s.state.carrying:
            return
        cmds = self.plan(mode)
        hw = getattr(getattr(s, "bot", None), "hazard_wear", None)
        hon = getattr(hw, "on", None) if hw is not None else None
        if hon and cmds:
            # (12-24) the swamp boots on for the swamp (hazardwear): a mode change doesn't swap them back mid-swamp
            keep = {(hon.get("item") or "").lower(), (hon.get("old") or "").lower()} - {""}
            cmds = [c for c in cmds if c.partition(" ")[2].strip().lower() not in keep]
        self._applied = mode
        if not cmds:
            return
        s.log(f"Gear modes: {LABEL.get(mode, mode)} gear — " + "; ".join(cmds))
        s.bot._gear_cmd_at = time.time()             # (its HP drop isn't a hit: automation tick, hunt 12-01)
        for c in cmds:
            s.send(c, from_bot=True)
            verb, _, item = c.partition(" ")
            if verb in ("wear", "wield") and item:
                tr = self._tried.setdefault(item.lower(), [0, 0.0])
                tr[0] += 1
                tr[1] = now
        s.send("i", from_bot=True)                 # see what's really on now
        self._sent_at = now
        if mode in ("combat", "pvp") and s.state.in_combat:
            # 2026-11-29 spam hunt (PVE): the swap goes on just after *Combat Engaged* and any eq/wear/remove stops the
            # attack (*Combat Off*) — nothing swung for ~3 s. Put the attack straight back, as a bless does
            bot = s.bot
            bot._cool["cast"] = 0
            ac = getattr(bot, "_attack_cmd", None)
            if ac and now - ac[1] < 60 and bot._bot_attack_ok() and not bot._broke_off(now):
                bot.send(ac[0])
                bot._cast_sent_at = now
                bot._attack_cmd = (ac[0], now)   # (its *Combat Off* is this re-send, not the fight ending — review 12-20 b)


WEAPON = "Weapon Hand"                 # every weapon slot the game shows is this one slot here
TWO_HAND_SLOTS = {"two hands", "two-handed", "two handed", "both hands"}


def _canon(slot: str) -> str:
    return WEAPON if (slot or "").lower() in WIELD_SLOTS else slot


def _is_off(slot: str) -> bool:
    return "off" in (slot or "").lower()


def _canon_set(g) -> dict:
    """A mode's {slot: item} with "(Two handed)" / "(Wielded)" / "(Weapon Hand)" as one weapon slot."""
    out: dict = {}
    for k, v in (g or {}).items():
        out[_canon(k)] = v
    return out


def _items(v) -> list:
    """A mode's slot entry as a list: one item (str) or two ([str, str])."""
    if not v:
        return []
    return [v] if isinstance(v, str) else [x for x in v if x]
