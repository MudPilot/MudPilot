"""The bot: decides what to send each tick. Priority order mirrors MegaMUD:
run > heal > fight > loot > rest > walk. Walking follows MegaMUD paths/loops that
have been resolved to exact MME rooms, and re-routes itself if it gets lost."""
from __future__ import annotations

import math
import os
import re
import sys
import threading
import time

from .gamestate import GameState, coin_kind, COIN_VALUE, COINS, FRIENDLY_VERBS, NPC_REPLY_RE, FOLLOW_RE
from .gamestate import wielded as wielded_
from .megamud_files import MPath, path_from_route, anchor_path, step_exit
from .worlddb import REVERSE, DIRS, DIR_WORDS, norm_dir
SEARCH_CMD_RE = re.compile(r"^\s*sea(?:r(?:c(?:h)?)?)?\s+\S", re.I)    # search / sear / sea <dir>


def cfg_auto_get(cfg) -> bool:
    return bool(getattr(cfg, "auto_get_items", True))


_ITEM_NUM_RE = re.compile(r"(?<=[A-Za-z'])\((\d{1,5})\)")


def path_text(cmd: str) -> str:
    """A path command as the game takes it: MegaMud loop files write key steps 'use chiseled key(1264) SW' — the item
    number in brackets is MegaMud's own note, not part of the name (m1617c K1b) → 'use chiseled key SW'."""
    return _ITEM_NUM_RE.sub("", cmd) if "(" in (cmd or "") else cmd


# a step down the spell ladder has to kill the monster for this much less mana, or the harder spell stays (Dan,
# 2026-11-03: Miserable PVE flipping magma blast / sphere of implosion / forked lightning — a 500 HP monster is 6 magma
# blasts, 30 mana, one round; 2 spheres, 50 mana, two rounds. A quick spell stops when the monster dies.)
STEP_DOWN_GAIN = 1.15

# first words of commands that fight rather than walk: their "Your command had no effect." isn't the path's
COMBAT_WORDS = {"a", "at", "att", "atta", "attack", "k", "ki", "kil", "kill", "bs", "backstab", "brea", "break",
                "bash", "pu", "punch", "kick", "ki", "jumpkick", "jk", "smash", "sm", "c", "cast"}



def _callers(skip, n):
    """[(file basename, function)] for the n frames above the caller, skipping skip more — what inspect.stack() gave,
    without reading every source file on the stack (a Go to spent ~1.3 s of 7 in it on its first plan: 2026-12-01)."""
    out = []
    f = sys._getframe(skip + 1)
    while f is not None and len(out) < n:
        out.append((os.path.basename(f.f_code.co_filename), f.f_code.co_name))
        f = f.f_back
    return out

class Automation:
    def __init__(self, session):
        self.s = session
        self.path: MPath | None = None
        self.idx = 0
        self.laps = 0
        self.stop_after_lap = ""            # phone page: "" / "lap" (stop at the loop's end) / "clear" (then out of a lair)
        self.loop = False
        self.walking = False
        self.detour: list | None = None     # list[Exit] used to get back onto the path
        self.after_goto = None              # path to start once a goto finishes
        self.last_path: MPath | None = None # for @rego / @loop last
        self.last_loop = False
        self.status = "Idle"
        self._cool: dict[str, float] = {}
        self._party_engaged_at = 0.0  # a party member started a fight (attack last)
        self._mobs_since = 0.0
        self._pheal_at: dict = {}
        from .extras import Extras
        self.x = Extras(self)
        from .errands import Errands
        self.errands = Errands(self)
        from .peruse import Peruse
        self.peruse = Peruse(self)
        from .partyflags import PartyFlags
        self.partyflags = PartyFlags(self)
        from .stash import Stash
        self.stash = Stash(self)
        from .manualfight import ManualFight
        self.manual = ManualFight(self)
        from .doorhelp import DoorHelp
        self.doorhelp = DoorHelp(self)       # followers bash a door with the leader by themselves (12-10)
        from .redress import Redress
        self.redress = Redress(self)
        from .lights import AutoLight
        self.lights = AutoLight(self)        # carried torches / lanterns for dark rooms (0.8.200, lights.py)
        from .hazardwear import HazardWear
        self.hazard_wear = HazardWear(self)  # swamp boots on in the swamp, off after (12-24, hazardwear.py)
        self._opening_dir = None
        self._locked_dir = None
        self._lock_tries: dict = {}
        self._lock_room = None
        self._run_left = 0
        self._run_from = None
        self._dim_at = 0.0
        self._search_n: dict = {}
        from .regenclock import RegenClock
        from . import config as _cfgmod
        self.regen = RegenClock(os.path.join(_cfgmod.DATA_DIR, "regen_clock.json")
                                if not os.environ.get("MUDPILOT_NO_RECORD") else None)   # the server's mana beat
        from .fluxroll import FluxRoll
        self.fluxroll = FluxRoll(self, os.path.join(_cfgmod.DATA_DIR, "flux_ticks.json")
                                 if not os.environ.get("MUDPILOT_NO_RECORD") else None)   # stock: roll from the tick
        from .feelout import FeelOut
        self.feelout = FeelOut(self)  # (Dan, 12-23) a Go to that can't tell where it is walks a room or two first
        self._swap = None            # "rest" / "med" while pre-rest gear is on (post commands still owed)
        self._swap_rested = False    # the game confirmed we were resting after the swap
        self._await_seq = None
        self._step_sent_at = 0.0
        self._last_room_seq = -1
        self._last_refresh = 0.0
        self._looted_seq = -1
        self._no_item: dict = {}            # (room, item) -> when a get of it didn't take (too heavy): not again for 5 min
        self._loot_tries = 0
        self._last_hp = None
        self._attacked_at = 0.0
        self._fled = False
        self._last_progress = time.time()
        self._detour_from = None
        self._detour_expect = None
        self._expect_seq = None
        self._expect_fail = 0
        self._resends = (None, 0)            # (room, move) sent again without the room changing, count
        self._last_spell = None
        self._melee_on = False
        self._pre_done = False
        self._pre_tries = 0                 # pre-attack spell sends this fight (a fizzle goes again, up to 3)
        self._pre_sent = 0.0                # when the pre-attack spell went out, until its round shows
        self.hunt_target = None             # monster record an event is hunting
        self._hidden_seq = -1
        self._searched_room = None
        self._mode = "manual"
        self._unsure_since = 0.0
        self._locate_at = 0.0
        self._locate_seen = 0
        self._locate_failed = 0
        self._spells_asked = False
        self._spells_asked_at = 0.0
        self._buff_cast: dict = {}
        self._buff_off: dict = {}
        self._abil_checked_at = 0.0
        self._rule_checked: dict = {}
        self._rerolls: dict = {}
        from .smartrest import SmartRest
        self.smart = SmartRest(self)
        self.buff_note: dict = {}
        self.spell_info = ""
        self.paused = False
        from .pilot import Pilot
        self.pilot = Pilot(self)            # Go to: plans every step from where we really are (pilot.py)

    # ---------------------------------------------------------- helpers
    @property
    def st(self) -> GameState:
        return self.s.state

    @property
    def cfg(self):
        return self.s.settings

    def log(self, msg):
        self.s.log(msg)

    def ready(self, key, secs) -> bool:
        now = time.time()
        if now - self._cool.get(key, 0) >= secs:
            self._cool[key] = now
            return True
        return False

    INFO_CMDS = ("par", "i", "stat", "st", "exp", "abil")

    def _info_gate(self, cmd) -> bool:
        """pMUD's Gather settings: your rules for the bot's own info commands (par, i, stat, exp, abil) — a
        minimum gap, not in combat, not while walking. A blocked one waits and goes out once it's allowed
        (so whatever asked still gets its answer). True = send it now."""
        c = (cmd or "").strip().lower()
        base = c.split()[0] if c else ""
        rules = (getattr(self.cfg, "info_cmd_rules", None) or {}).get(base if base != "st" else "stat")
        stats = self.__dict__.setdefault("info_stats", {})
        rec = stats.setdefault(base, {"sent": 0, "deferred": 0, "last": 0.0})
        if base not in self.INFO_CMDS or not rules:
            rec["sent"] += 1
            rec["last"] = time.time()
            return True
        now = time.time()
        why = None
        if float(rules.get("gap") or 0) and now - rec["last"] < float(rules["gap"]):
            why = "gap"
        elif rules.get("no_combat") and self.st.in_combat:
            why = "combat"
        elif rules.get("no_walking") and self.walking and self._step_sent_at and now - self._step_sent_at < 3:
            why = "walking"
        if why:
            q = self.__dict__.setdefault("_info_q", {})
            if c not in q:
                rec["deferred"] += 1
            q[c] = now
            return False
        rec["sent"] += 1
        rec["last"] = now
        return True

    def _info_flush(self):
        q = getattr(self, "_info_q", None)
        if not q:
            return
        for c in list(q):
            if time.time() - q[c] > 120:
                q.pop(c, None)                     # nobody's waiting for it any more
            elif self._info_gate(c):
                q.pop(c, None)
                self.s.send(c, from_bot=True)

    def _late_round(self, cmd, sp_) -> bool:
        """A partial-round spell (sleep): it lasts only to the end of the round it's cast in, so cast early it wears
        off before the round goes and does nothing (Dan, 2026-10-30). Hold it for the last couple of seconds."""
        late = {x.strip().lower() for x in re.split(r"[,\s]+", self.cfg.late_round_spells or "") if x.strip()}
        w = (cmd or "").split()
        short = (w[0] if w[0].lower() not in ("cast", "c") or len(w) < 2 else w[1]).lower() if w else ""
        if not late or not (short in late or (sp_.get("Name") or "").lower() in late):
            return False
        clock = getattr(self.s, "clock", None)
        left = clock.left() if clock else None
        win = float(self.cfg.late_round_secs or 2.0)
        if not left or left[0] <= win:
            return False
        self._late_q = (cmd, time.time())
        self.status = f"{sp_.get('Name') or short}: casting in the last {win:g} s of the round ({left[0]:.1f} s to go)"
        return True

    def _late_flush(self):
        q = getattr(self, "_late_q", None)
        if not q:
            return
        clock = getattr(self.s, "clock", None)
        left = clock.left() if clock else None
        if time.time() - q[1] > 8 or not self.st.view:
            self._late_q = None                       # the moment's gone (moved on, fight over)
            return
        if not left or left[0] <= float(self.cfg.late_round_secs or 2.0):
            self._late_q = None
            self.send(q[0], late_ok=True)

    COIN_WORD_RE = re.compile(r"\b(?:copper|silver|gold|platinum|runic)\b", re.I)

    def send(self, cmd, late_ok=False):
        if not self._info_gate(cmd):
            return
        w = (cmd or "").split()
        sp_ = self._cmd_spell(cmd, w)
        if (sp_ or (w and w[0].lower() in COMBAT_WORDS)) and not self.BS_RE.match(cmd or "") and self._bs_holds(cmd):
            return
        if w and w[0].lower() in ("eq", "equip", "wear", "wield", "rem", "remove") and self._sneak_holds_gear(cmd):
            return
        if sp_ and not late_ok and self._late_round(cmd, sp_):
            return
        if sp_:
            self._last_spell_at = time.time()          # one spell per round — see may_cast()
            self._last_spell_cmd = cmd                 # (whose 'already cast a spell this round' it is)
            if hasattr(self.s, "combatlog"):
                self.s.combatlog.note_cast(sp_.get("Name") or "")
        if w:
            self._last_cmd = (cmd, bool(sp_) or w[0].lower() in COMBAT_WORDS)
            if w[0].lower() in ("break", "brea", "bre", (self.cfg.break_cmd or "bre").lower()):
                self._break_at = time.time()          # (broke off: no mid-fight cast puts the attack back — _broke_off)
            if w[0].lower() in ("eq", "wear", "remove", "rem", "wield"):
                self._gear_cmd_at = time.time()          # its HP drop isn't a hit (tick: detect being hit)
            if w[0].lower() in ("st", "stat"):
                self._st_tx_at = time.time()          # (a bless cast after this: the answer shows the old one — _st_stale)
            if w[0].lower() in ("get", "g", "drop", "hide", "stash", "deposit", "withdraw") and (
                    self.COIN_WORD_RE.search(cmd) or cmd.strip().lower() in ("g g", "g gold crown")):
                self._coin_cmd_at = time.time()       # coins carried change when it's answered (drop_unwanted waits)
        self.s.send(cmd, from_bot=True)

    def _cmd_spell(self, cmd, w):
        """The spell a command casts, or None. (0.8.201, realm walk: SpellBook.find falls back to any MME spell's
        short name, so the rooftops' 'jump north' was 'jump from shaft', 'dive moat' divine intervention and 'light
        torch' lightning — marked as casts, a failed chance jump then waited out the 10 s step timeout every time.)
        A path/room command is never a spell; a bare word only when it's one of this character's spells."""
        if not w:
            return None
        bk = self.s.spellbook
        if w[0].lower() in ("cast", "c") and len(w) >= 2:
            return bk.find(w[1])
        if w[0].startswith("#"):
            return bk.find(w[0])                      # an item spell ('#etc')
        if self._room_command(cmd):
            return None
        word = w[0].lower()
        mine = self._my_spell_shorts()
        if mine and word not in mine:
            return None                               # (nothing known about our spells yet: as before 0.8.201)
        return bk.find(word)

    def _room_command(self, cmd) -> bool:
        """`cmd` is a text exit / exit action of this room, or the move / pre-command of the step being walked."""
        c = (cmd or "").strip().lower()
        try:
            r = self.s.world.room(self.st.room) if self.st.room else None
            for ex in (r.exits.values() if r else ()):
                if ex.accepts(c) or c in [a.lower() for a in ex.action_cmds()]:
                    return True
            if self.walking and self.path:
                stp = self.path.steps[self.idx] if 0 <= getattr(self, "idx", -1) < len(self.path.steps) else None
                if stp is not None and (c == (stp.move or "").strip().lower()
                                        or c in [p.strip().lower() for p in (stp.pre or [])]):
                    return True
        except Exception:
            pass
        return False

    def _my_spell_shorts(self) -> set:
        """Short names this character casts: the game's spell list (or, until it's read, what the class can learn
        at this level) plus the spells in the settings."""
        cfg, out = self.cfg, set()
        out = {str(x).lower() for x in (getattr(self.st, "known_spells", None) or [])}   # the game's 'spells' list
        out.discard("")
        if not out:
            cls_name = (self.st.char_class or cfg.char_class or "").lower()
            lvl = self.st.level or cfg.char_level
            key = (cls_name, lvl)
            cache = getattr(self, "_class_shorts", None)
            if not cache or cache[0] != key:
                from .spells import class_spells
                w = self.s.world
                cls = next((k for k, v in w.classes.items() if (v.get("Name") or "").lower() == cls_name), 0) \
                    if cls_name else 0
                shorts = {(sp.get("Short") or "").lower() for sp in class_spells(w, cls, lvl)} if cls else set()
                self._class_shorts = cache = (key, shorts)
            out = set(cache[1])
        out |= {str(x).split()[0].lower() for x in (getattr(cfg, "attack_spells", None) or []) if str(x).strip()}
        for k in ("multi_spell", "pre_attack_spell", "danger_opener_spell", "drain_spell"):
            v = str(getattr(cfg, k, "") or "").strip()
            if v:
                out.add(v.split()[0].lower())
        for w_ in re.split(r"[,;\s]+", str(getattr(cfg, "danger_opener_spell", "") or "")):
            if w_:
                out.add(w_.lower())                  # (a list: "mist, stnk")
        return out

    def why(self, what, **info):
        """Record a decision once (not every tick while it holds): Copy diagnostics + the session recording."""
        key = (what, tuple(sorted((k, str(v)) for k, v in info.items() if k != "t")))
        if getattr(self, "_why_last", None) == key:
            return
        self._why_last = key
        try:
            self.s.decide(what, **info)
        except Exception:
            pass

    def just_after_round(self, secs=None) -> bool:
        """Room in this round for a bless or heal mid-fight: not in the last `late_cast_guard` seconds before the
        next round (pMUD's late-cast guard), so the attack is armed again in time and no round is lost.
        False when no round has been seen yet."""
        clock = getattr(self.s, "clock", None)
        left = clock.left() if clock else None
        if not left or self._round_due(clock, left):
            return False
        return left[0] >= float(self.cfg.late_cast_guard or 1.6)

    @staticmethod
    def _round_due(clock, left) -> bool:
        """The predicted beat has passed but its round hasn't landed yet. Bug hunt 2026-11-29: real rounds land
        0.05-0.3 s after the prediction, and left() jumps back to a whole round the instant the beat passes — 66%
        (party) / 43% (PVE) of mid-fight blesses went out just before the round, which then had no attack of ours.
        A beat where nothing lands at all waits 1 s into the round, still well inside the window."""
        since = float(getattr(clock, "period", 5.0) or 5.0) - left[0]       # seconds since the predicted beat
        return since < 1.0 and time.time() - float(getattr(clock, "last_round", 0) or 0) > since + 0.3

    def early_in_round(self) -> bool:
        """The first couple of seconds of a round (heal_window_secs): a heal then, and the attack re-sent with it,
        lands before the next round — later, and the round is lost (Dan, 2026-10-30: Revolution healing at the
        wrong time, missing rounds). False when no round has been seen yet."""
        clock = getattr(self.s, "clock", None)
        left = clock.left() if clock else None
        if not left or self._round_due(clock, left):
            return False
        return left[0] >= float(getattr(clock, "period", 5.0) or 5.0) - float(self.cfg.heal_window_secs or 2.5)

    def slot_free(self) -> bool:
        """One spell a round for everything — heals, cures, party blesses, attacks: nothing goes out in a
        round that already had one, or while the game has just said 'already cast a spell this round'."""
        return self.may_cast() and time.time() >= getattr(self, "_cast_block_until", 0)

    def may_cast(self, gap: float | None = None) -> bool:
        """Never two spells in one round ("You have already cast a spell this round!"). pMUD: once the
        game's round has ticked over since the last spell, the next may go — not a fixed 4 s after it."""
        last = getattr(self, "_last_spell_at", 0)
        now = time.time()
        whole = 0.0
        if gap is None:
            clock = getattr(self.s, "clock", None)
            # (hunt 12-06 combat_spells: the beat carried from a fight minutes ago is a guess — Paradigm's rounds drift
            #  ~1 s every 16 — and with no clock 4.05 s (0.9 × 4.5) is shorter than a 5.06 s round: 'already cast a
            #  spell this round' 92 times in 2 days (party held in the Negative Power Plane: flux rerolls 4.05 s apart;
            #  Buddy's out-of-fight heals). Trust the beat for a minute after a round, else wait a whole round)
            fresh = clock is not None and now - float(getattr(clock, "last_round", 0) or 0) <= 60
            same = clock.same_round(last, now) if fresh else None
            if same is not None and now - last >= 0.6:
                return not same
            whole = float(getattr(clock, "period", 5.0) or 5.0) + 0.1
        gap = float(self.cfg.spell_round_secs if gap is None else gap) * 0.9
        return now - last >= max(gap, whole)

    def send_macro(self, text: str):
        """Send MegaMUD-style text: '^M' separates commands ("eq sparkl^Mremove p")."""
        self._macro_at = time.time()                 # its 'Your command had no effect.' isn't the path's
        for part in (text or "").replace("^m", "^M").split("^M"):
            if part.strip():
                self.send(part.strip())

    # ---------------------------------------------------------- gear swaps around rest / meditate
    def _swap_cmds(self, kind):
        cfg = self.cfg
        if kind == "med":
            return (cfg.pre_med_cmd, cfg.post_med_cmd) if cfg.med_swap_on else ("", "")
        return (cfg.pre_rest_cmd, cfg.post_rest_cmd) if cfg.rest_swap_on else ("", "")

    def _regen_gear(self, kind):
        """Auto regen gear: (on, back) commands for the best HP / mana regen set in your pack for this rest."""
        cfg, st = self.cfg, self.st
        if not cfg.auto_regen_gear:
            return [], []
        if not st.carrying or getattr(self, "_inv_stale", False):
            if self.ready("regen_noinv", 300):
                self.log("Regen gear: inventory not read since the last gear change — resting in what's on this time")
            return [], []
        if kind == "med":
            w_hp, w_mana = 0.0, 1.0
        else:
            # a rest gets you up when HP is back (rest-until HP): HP regen is what you're waiting on, even with mana
            # at 9% — weighting by what's short left the faded shawl's −100 HP regen on for a 233 s rest. Mana only
            # breaks ties.
            w_hp, w_mana = 1.0, 0.1
        # 0.8.227.8 (Dan, Miserable PVE nearly died in the Volcanic Chamber): the rest set swapped the phoenix feather
        # off for the sparkling pendant, and the room seared him for 40-60 a tick through the whole rest. Whatever
        # stops this room's spell stays on; a room that hurt us mid-rest gets no swap at all
        hurt = (getattr(self, "_hurt_rest_rooms", None) or {}).get(st.room)
        if hurt and time.time() - hurt < 3600:
            if self.ready("regen_hurtroom", 300):
                self.log("Regen gear: this room hurt us while resting in the regen set — resting in what's on here")
            return [], []
        keep = set()
        try:
            w_ = self.s.world
            sp = (getattr(w_, "room_spells", None) or {}).get(tuple(st.room)) if st.room else None
            if sp:
                keep = {w_.item_name(i).lower() for i in w_._spell_rel(int(sp))}
        except Exception:
            keep = set()
        keep |= self.manual_kept()                   # (0.8.227.10: what you put on yourself stays on 10 min)
        # (hunt 12-06 evening_logs: never take +max HP gear off when it would leave us near 0 HP — PVE died at 38 HP
        #  of its own rest swap — nor, resting up for a dangerous lair / to full, more of it than that target allows)
        hp_room = max_loss = None
        if st.max_hp and st.hp is not None:
            hp_room = st.hp - max(50, st.max_hp // 10)
            dh = getattr(self, "_danger_hp", 0) if self.walking else 0
            full = getattr(self, "_rest_full", False) or time.time() - getattr(self, "_msg_rest_full", 0) < 600
            if kind != "med" and (dh or full):
                target = 100 if full else max(float(cfg.rest_until_hp or 0), float(dh))
                max_loss = st.max_hp * (100 - min(100.0, target)) / 100
        from . import gearswap
        try:
            from .scrolls import class_num
            w_ = self.s.world
            cls = class_num(w_, st.char_class or cfg.char_class)
            rn = (getattr(st, "race", "") or "").lower()
            race = next((k for k, v in (getattr(w_, "races", None) or {}).items()
                         if rn and (v.get("Name") or "").lower() == rn), 0)
            on, back, notes = gearswap.plan(w_, st.carrying, w_hp, w_mana, st.level or cfg.char_level,
                                            keep=keep, hp_room=hp_room, max_loss=max_loss, cls=cls, race=race)
        except Exception as ex:
            self.log(f"Regen gear: {ex}")
            return [], []
        if notes:
            self.log(f"Regen gear ({'meditate' if kind == 'med' else 'rest'}): " + "; ".join(notes))
        return on, back

    def _sick(self) -> bool:
        """Nauseous, confused, blind: commands getting eaten ('You retch uncontrollably!')."""
        st = self.st
        return bool(getattr(st, "sick", False)) or time.time() - (getattr(st, "confused_fail_at", 0) or 0) < 30

    def _begin_swap(self, kind):
        if self._swap == kind:
            return
        if self._swap and self._sick():
            return              # sick: one swap, then sit in it — not a swap per rest/meditate (Miserable PVE, the beholder)
        if self._swap:
            self.end_swap("switching rest type")
            # (hunt 12-06 gear_items, PVE 12-05 22:34: flux stood a meditate up, it sat back down to rest, and the rest
            #  set was planned from the 'i' still showing the meditate set — 'eq runed cape' / 'eq crimson earrings'
            #  failed and the faded shawl + onyx earrings went back on as the "fighting gear". The fighting set is
            #  only on its way back: no regen plan until the next 'i')
            self._inv_stale = True
        pre, post = self._swap_cmds(kind)
        on, back = self._regen_gear(kind)
        if on:
            self._macro_at = time.time()
        for c in on:
            self.send(c)
        if pre.strip():
            self.send_macro(pre)
            self.log(f"Pre-{'meditate' if kind == 'med' else 'rest'}: {pre.replace('^M', '; ').strip('; ')}")
        self._swap_back = back                       # what goes back on is what we took off now
        self._swap = kind if (pre.strip() or post.strip() or on) else None
        self._swap_rested = False
        self._save_swap_owed(back)                   # survives a restart mid-rest (0.8.201, bug hunt)

    def _save_swap_owed(self, back):
        """Keep the owed 'put the fighting gear back' commands in the settings while the regen set is on, so a
        restart or relog mid-rest still puts them back (Redress sends them at the next login). 0.8.201, bug hunt."""
        cfg = self.cfg
        if list(getattr(cfg, "swap_owed", None) or []) == list(back or []):
            return
        cfg.swap_owed = list(back or [])
        cfg.save_quietly(self.s.log)

    def end_swap(self, why=""):
        """Put the normal gear back (post-rest / post-meditate) before moving or fighting."""
        if not self._swap:
            return False
        kind, self._swap = self._swap, None
        _pre, post = self._swap_cmds(kind)
        back, self._swap_back = getattr(self, "_swap_back", []), []
        self._save_swap_owed([])
        mk = self.manual_kept()
        if mk and back:
            # (0.8.227.10) you put something on yourself mid-rest: the fighting set doesn't go back over that slot
            from . import gearswap
            code = lambda n: (gearswap._abils(self.s.world, n.strip().lower()) or {}).get("Worn")
            mine = {code(n) for n in mk} - {None}
            kept = [c for c in back if code(c.split(" ", 1)[-1]) not in mine]
            if len(kept) != len(back):
                self.log("Leaving on what you put on yourself — not swapping that slot back")
            back = kept
        if back:
            self._macro_at = time.time()
        for c in back:
            self.send(c)
        if post.strip():
            self.send_macro(post)
            self.log(f"Post-{'meditate' if kind == 'med' else 'rest'}{f' ({why})' if why else ''}: "
                     f"{post.replace('^M', '; ').strip('; ')}")
        if back:
            if not post.strip():
                self.log(f"Fighting gear back on{f' ({why})' if why else ''}: " + ", ".join(
                    c[3:] for c in back if c.startswith("eq ")))
            self.send("i")                           # the next rest plans from what's really on now
        return True

    def _swap_tick(self, mobs, in_range):
        """Call each tick: owe the post commands once resting is over for any reason."""
        if not self._swap:
            return False
        st, cfg = self.st, self.cfg
        if st.resting:
            self._swap_rested = True
            if cfg.auto_combat and mobs and in_range:
                return self.end_swap("monsters")
            return False
        if st.in_combat:
            return self.end_swap("combat")
        since = time.time() - (getattr(self, "_last_spell_at", 0) or 0)
        if self._swap_rested and not mobs and (since < 3 or (since < 8 and time.time() - self._cool.get("rest", 0) < 4.5)):
            # (hunt 12-06 gear_items: 3 s wasn't enough — the sit-down waits out its own 4 s gate, so 48 of PVE's 156
            #  broken rests in 30 h took the set off at +3.0 s and sat straight back down in the fighting set
            #  ("inventory not read"); Buddy 6 of 6. Hold until the sit-down may go again)
            # (hunt 12-01 gear_flap: mid-loop too. 'walking' is on for the whole loop, so a flux reroll / mihe mid-rest
            #  swapped the whole set off and on again: Buddy 150 times in 20 h, Miserable PVE ~100. The step itself
            #  takes the regen gear off before moving)
            # 0.8.224 (Dan, logEVO C): our own spell (a self-mend mid-rest) stood us up — keep the regen gear on, we
            # sit straight back down (11 ring swaps in one 60 s rest, each 'remove' costing HP)
            return False
        if self._swap_rested and self._sick() and not self.walking:
            # retching broke the rest: stay in the regen gear and rest again — swapping it all off and back on with
            # every retch was a wall of eq lines (Miserable PVE, 2026-11-06, the rotting beholder's stench)
            return False
        if self._swap_rested:
            return self.end_swap()        # rest was broken (moved, attacked, stood up)
        return False

    # ---------------------------------------------------------- control
    # ---------------------------------------------------------- needed items (keys, rope and grapple…)
    def picked_items(self) -> set:
        """Items picked up since the last full inventory read. (0.8.221, bug hunt: these were kept for good, so a key
        that crumbled or an item stashed / sold still counted as carried and was never fetched again — the Stock
        walk stood at 16/287 without the king crab claw.) A fresh 'i' lists what's really carried."""
        if getattr(self, "_picked_seq", None) != self.st.inv_seq:
            return set()
        return set(getattr(self, "_picked_items", set()))

    def held_items(self) -> set | None:
        """MME item numbers you carry or have on your keyring; None = inventory not read yet."""
        st, w = self.st, self.s.world
        picked = self.picked_items()
        if not st.carrying and not st.keys:
            return picked or None
        text = f"{st.carrying or ''}, {st.keys or ''}".lower()
        ck = (text, len(w.items))
        hc = getattr(self, "_held_cache", None)
        if hc is not None and hc[0] == ck and hc[2] is w.items:   # (the dict itself: a reloaded board's can reuse an id)
            return set(hc[1]) | picked               # (2026-12-01: a Go to asked this 534 times, ~1 s of matching names)
        names = set()
        for part in re.split(r",\s*", text):        # commas only: "rope and grapple" is one item
            n = re.sub(r"\s*\([^)]*\)\s*$", "", part.strip().rstrip("."))
            many = re.match(r"^\d+\s+", n) and not re.match(r"^1\s+", n)
            n = re.sub(r"^(?:\d+\s+|an?\s+|the\s+|some\s+)", "", n).strip()
            if n:
                names.add(n)
                if many and n.endswith("s"):
                    # (12-11: "You have the following keys: … 2 green metal keys …" — the Go to to the Guardian Golem
                    #  said nobody had a green metal key) a count makes the name plural: try the singular too
                    names.add(n[:-1])
                    if n.endswith("es"):
                        names.add(n[:-2])
                    if n.endswith("ies"):
                        names.add(n[:-3] + "y")
        nums = frozenset(num for num, it in w.items.items() if it.get("name") and it["name"].lower() in names)
        self._held_cache = (ck, nums, w.items)
        return set(nums) | picked

    def held_count(self, num) -> int:
        """How many of item #num you carry ('2 saracen heads' → 2; 12-24, the quest runner farming one for each
        member). 0 = none, or the pack not read yet."""
        st, w = self.st, self.s.world
        name = (w.item_name(num) or "").lower()
        if not name:
            return 0
        n = 0
        for part in re.split(r",\s*", f"{st.carrying or ''}, {st.keys or ''}".lower()):
            p = re.sub(r"\s*\([^)]*\)\s*$", "", part.strip().rstrip("."))
            m = re.match(r"^(\d+)\s+(.*)$", p)
            k, p = (int(m.group(1)), m.group(2)) if m else (1, p)
            p = re.sub(r"^(?:an?\s+|the\s+|some\s+)", "", p).strip()
            if p in (name, name + "s", name + "es") or (name.endswith("y") and p == name[:-1] + "ies"):
                n += k
        if not n and num in (self.picked_items() or ()):
            n = 1
        return n

    def path_needs(self, mp: MPath) -> list:
        """[(item number, soft)] the exits on this path need, in order, no repeats."""
        w, out, seen = self.s.world, [], set()
        for stp in mp.steps:
            ex = step_exit(w, stp)                  # (0.8.201, walk check: room-command exits too — 'dig grave')
            need = w.exit_need(ex) if ex else None
            if need and ex.kind == "key":
                ok = self.door_doable(ex)
                if ok is None and not self.DOOR_NEED_RE.search(ex.etype or ""):
                    # '(Key: 476)', no '[or N picklocks/strength]': no bash opens it — fetch the key first (2026-12-06
                    # hunt: the large iron key door 1/1794 E took 20 bashes, -41 HP, then the werewolf run anyway). Good
                    # picklocks still pick it (PVE, test_pick_not_key); no key to be had: 'Bash key doors' still walks
                    # and tries it (start_path)
                    ok = self.can_pick_doors()
                if ok is None:                  # your picklocks / strength aren't known yet: the old rules
                    ok = need[1] or self.cfg.bash_key_doors or self.can_pick_doors()
                    # (a locked door: no key → pick/bash it; good picklocks: pick it — PVE guardian golem)
                need = (need[0], bool(ok))      # soft = you can pick or bash it yourself: no key run
            if not need and ex is not None:
                need = self._twin_need(ex, set(self.held_items() or ()))
            if need and need[0] not in seen:
                seen.add(need[0])
                out.append(need)
            for n in self._opener_items(ex):
                if n not in seen:                    # rub the bloodstone orb to open 8/398 S (Dark-Elf City)
                    seen.add(n)
                    out.append((n, False))
        if (mp.needed_item or "").strip().isdigit() and int(mp.needed_item) > 0 and int(mp.needed_item) not in seen:
            out.append((int(mp.needed_item), False))
        for n in getattr(mp, "out_items", None) or ():
            if n not in seen:                        # (0.8.223: the way back out needs it — a rope out of the Large Hole)
                seen.add(n)
                out.append((n, False))
        return out

    @staticmethod
    def _opener_items(ex) -> list:
        """Items a hidden exit's action or a room command uses (not keys): the bloodstone orb."""
        if ex is None:
            return []
        out = list(ex.action_items() or []) if ex.kind in ("hidden", "door") else []   # (+ the signet ring's gates)
        out += [i for i in ((getattr(ex, "req", None) or {}).get("items") or []) if i not in out]
        return out

    def _twin_need(self, ex, held):
        """0.8.224 (w1617 #2): the inside of a key door MME types as a plain locked door — its key, (num, soft), when
        you don't hold it; soft only if your picklocks / strength open it. Started in the Fiery Lair (16/2118)
        without the key, Go to planned out and stopped at 'the door east is locked'."""
        w = self.s.world
        if ex is None or ex.kind != "door":
            return None
        try:
            tw = w.key_twin(ex)
            tn = w.exit_need(tw) if tw is not None else None
        except Exception:
            return None
        if not tn or tn[0] in held:
            return None
        ok = w.door_beaten(ex, set(held) - {tn[0]})
        return (tn[0], ok is not False)

    def _route_items(self, here, route, have) -> set:
        """Items (not soft keys) a route's exits need that you don't carry."""
        w, out = self.s.world, set()
        for ex in route:
            need = w.exit_need(ex)
            hard = need and (not need[1] or (ex.kind == "key" and self.door_doable(ex) is False))
            if hard and need[0] not in have:
                out.add(need[0])
            tn = self._twin_need(ex, set(have)) if not need else None
            if tn and not tn[1]:
                out.add(tn[0])
            out |= {n for n in self._opener_items(ex) if n not in have}
        return out

    OPENER_MAX = (1.5, 40)   # fetching an opener may cost up to 1.5× the way through the avoided area + 40 before you're asked

    def _opener_route(self, here, target, lvl, avoid, have, scenic, direct=None):
        """The short way crosses a prompt area (Negative Power Plane): is there a normal way in once you fetch
        an item that opens it (bloodstone orb → Dark-Elf City)? MegaMUD grabs the orb and walks in. The route
        (its items get fetched by the path's needed-items check) or None. direct (someone's there to ask): None too
        when the fetching costs much more than the way through, so you're asked first."""
        if not (self.cfg.auto_get_items and self.cfg.check_needed_items) or isinstance(target, (set, frozenset)):
            return None
        w = self.s.world
        every = set(self.plan_items(target))
        for _ in range(4):
            keyed = w.route(here, target, level=lvl, avoid=avoid, have=every)
            if keyed is None or (scenic is not None and len(keyed) >= len(scenic)):
                return None
            if scenic is not None and self.way_cost(here, keyed, target, have) >= len(scenic):
                return None                         # (a 10% black star key farm to save 34 rooms on a 452-room way round)
            need = self._route_items(here, keyed, have)
            carry = self._carry_unheld(here, keyed, have) if not need else set()
            if not need and not carry:
                # only keys you can do without (the gate key: '[or 101 picklocks]'): the path's needed-items check
                # fetches it or the door gets picked — PVE stood in the Commander's Office with the orb, told "only
                # way is through Black Wasteland", one picklock door from Dark-Elf City
                if self.ready("opener_note", 60):
                    self.log("Go to: the normal way in only needs doors picked / keys fetched on the way — "
                             "going that way rather than through the avoided area")
                return keyed
            ck = (tuple(target), frozenset(need))
            cache = getattr(self, "_opener_ok", {})
            hit = cache.get(ck)
            if hit and time.time() - hit[0] < 600:
                missing = hit[1]
            else:
                # (12-24, Omni: Tommy carried the dragon key for the Unholy Temple door — MME has nowhere to get one,
                #  so the way in was thrown out and the crimson mist hunt stopped at "only through Black Wasteland".
                #  With party members, a key MME can't place is still asked for: errands.plan's party step)
                mates = [m for m in (self.st.party or {}) if m.lower() != (self.cfg.my_name or "").lower()]
                missing = frozenset(n for n in need if not self.errands.source_for(n) and not mates)
                self._opener_ok = {**cache, ck: (time.time(), missing)}
            if not missing:
                # (goto_sweep 2026-12-06: only "over the limit?" matters — stop adding up once it is; a 14-room Go to
                #  from the Pillaged Museum vortex into the NPP spent 12 s pricing a 403-room opener errand)
                cap = min(len(scenic) if scenic is not None else float("inf"),
                          len(direct) * self.OPENER_MAX[0] + self.OPENER_MAX[1] if direct else float("inf"))
                cost = (self._opener_cost(here, keyed, need, have, target, cap=cap)
                        if (direct or scenic is not None) else 0)
                if scenic is not None and cost > len(scenic):
                    return None                     # (the way round is shorter than fetching it: 242 vs ~342, realm #2)
                if direct:
                    # (2026-11-29, HUNT_1129_realm #2: an L30 thief at 3/180 → 1/1 Town Gates fetched a log raft and the
                    #  king crab claw — 319 rooms and a boss — instead of being asked about the 117-room way with 16
                    #  Black Wasteland rooms in it)
                    if cost > len(direct) * self.OPENER_MAX[0] + self.OPENER_MAX[1]:
                        self.log(f"Go to: fetching {', '.join(w.item_name(n) for n in sorted(need or carry))} for the normal way "
                                 f"in comes to {cost:.0f}+ rooms, the way through is {len(direct)} — asking first")
                        return None
                if self.ready("opener_note", 60):
                    self.log("Go to: the normal way in needs " + ", ".join(w.item_name(n) for n in sorted(need or carry))
                             + " — fetching it rather than going through the avoided area")
                return keyed
            # 0.8.189 (realm walk sweep): an item nobody can get (MME has nowhere the amber talisman comes from) on
            # the way in isn't the end of it — the way without it (the Fungus Tunnel, with the orb). Solo, Silvermere
            # → Dark-Elf City said "the only way is through Black Wasteland" though there's a 250-room way round.
            every -= set(missing)
        return None

    def _carry_unheld(self, here, keyed, have) -> set:
        """What a route's rivers need carried (a log raft) that you don't have: {item picked for each}. (12-20,
        old_fails: since 0.8.289's danger detours the thief's 3/180 → 1/1 opener way needs only a raft — taken as
        "only doors picked on the way", no cost check, then a 245-room walk to the pier vs 117 through.)"""
        w, prev, sets = self.s.world, here, set()
        try:
            for ex in keyed:
                for c in w.carry_needs([(prev, ex)]):
                    if not (set(c) & set(have)):
                        sets.add(frozenset(c))      # (each river once — carry_pick's shop search is the slow part)
                prev = ex.to
            return {n for n in (self.carry_pick(c, own=False) for c in sets) if n}
        except Exception:
            return set()

    def _opener_cost(self, here, keyed, need, have, target=None, cap=float("inf")) -> float:
        """Rooms for the opener's way: here → where each item it needs comes from (the opener and anything carried for
        it — the log raft to reach the king crab), nearest first, then on to the target (HUNT_1129_realm #2: 319 rooms
        walked where way_cost said 128). cap: stop counting once over it (the answer is then only 'over cap')."""
        w = self.s.world
        items, prev, sets = set(need), here, set()
        try:
            for ex in keyed:
                for c in w.carry_needs([(prev, ex)]):
                    if not (set(c) & set(have)):
                        sets.add(frozenset(c))      # (each river once — carry_pick's shop search is the slow part)
                prev = ex.to
            for c in sets:
                items.add(self.carry_pick(c, own=False))
        except Exception:
            pass
        pos, cost = tuple(here), 0.0
        lvl, got = self.route_level(), set(have)
        try:
            avoid = self.avoid_set() or None
        except Exception:
            avoid = None
        while items:
            best = None
            for n in items:
                src = self.errands.source_for(n, frm=pos)
                if src and src.get("room") and (best is None or (src.get("dist") or 0) < best[0]):
                    best = (float(src.get("dist") or 0), n, tuple(src["room"]))
            if best is None:
                break
            # (12-20, old_fails: source_for's dist is the bare shortest walk — 98 rooms from 3/180 to the raft pier;
            #  the errand really walks it round dangerous lairs and avoided areas, 245. Count the walk it takes)
            leg = w.route(pos, best[2], level=lvl, have=got,
                          avoid=avoid if (avoid and pos not in avoid) else None) if best[2] != pos else []
            cost += max(best[0], float(len(leg))) if leg is not None else best[0]
            pos = best[2]
            got.add(best[1])
            items.discard(best[1])
            if cost > cap:
                return cost
        if target is None or pos == tuple(here):
            return cost + len(keyed)
        on = w.route(pos, tuple(target), level=lvl, have=set(self.every_item()))
        return cost + (len(on) if on is not None else len(keyed))

    PICK_GOOD = 100
    DOOR_NEED_RE = re.compile(r"\[(?:or\s+)?(any|\d+)\s+picklocks(/strength)?", re.I)

    def door_doable(self, ex):
        """Can you pick or bash this door yourself? '[or 91 picklocks/strength]' against your picklocks and
        strength (Dan: by the time you're big enough for the Crimson Fortress its door is bashable — no key run).
        None = MME doesn't say, or your stats aren't known yet."""
        m = self.DOOR_NEED_RE.search((ex.etype or "") if ex is not None else "")
        if not m:
            return None
        if m.group(1).lower() == "any":
            # (2026-12-06 hunt: '[or any picklocks]' needs SOME picklocks — party Miserable has 0, so the walk to the
            # guardian golem went 242 rooms "will try picking", met 'The door is locked.' at 1/1789 E and only then went
            # back for the green metal key. The walk only picks it with your own picklocks: the key first otherwise)
            st = self.st
            return True if not (st.picklocks or st.strength) else (st.picklocks or 0) > 0
        n, st = int(m.group(1)), self.st
        if not (st.picklocks or st.strength):
            return True if self.door_hands(ex) else None
        mine = (st.picklocks or 0) >= n or bool(m.group(2) and (st.strength or 0) >= n)
        return mine or bool(self.door_hands(ex))

    def door_hands(self, ex) -> list:
        """Party members (their MudPilots told us their strength / picklocks) who can bash or pick a door you
        can't (Dan, 2026-10-30: the chrome key door in the Ancient Ruin — the leader doesn't need the strength,
        just someone in the party)."""
        m = self.DOOR_NEED_RE.search((ex.etype or "") if ex is not None else "")
        if not m or not m.group(1).isdigit():
            return []
        n = int(m.group(1))
        try:
            info = self.s.partysync.info()
        except Exception:
            info = {}
        me = (self.cfg.my_name or "").lower()
        return [name for name, d in info.items() if name.lower() != me and
                ((m.group(2) and int(d.get("str") or 0) >= n) or int(d.get("pick") or 0) >= n)]

    def door_power(self, leading=False):
        """(best picklocks, best strength) for routing past locked doors: yours, and leading a party the members' whose
        MudPilots told us (party sync). None until your own are known (st) — then doors cost what they always did."""
        st = self.st
        if not (st.picklocks or st.strength):
            return None
        pick, strength = int(st.picklocks or 0), int(st.strength or 0)
        if leading:
            try:
                info = self.s.partysync.info()
            except Exception:
                info = {}
            me = (self.cfg.my_name or "").lower()
            for name, d in info.items():
                if name.lower() != me:
                    pick = max(pick, int(d.get("pick") or 0))
                    strength = max(strength, int(d.get("str") or 0))
        return pick, strength

    def party_carry(self) -> frozenset:
        """Items every follower is known to carry (of the ones each walker needs their own of: the golden idol, a mine
        pass): what their MudPilot told us (party sync 'kit=') or their answer to '@have'. A follower we know nothing
        about carries nothing, as far as routing goes."""
        me = (self.cfg.my_name or "").lower()
        members = [n for n in (self.st.party or {}) if n.lower() != me]
        try:
            info = {k.lower(): v for k, v in self.s.partysync.info().items()}
        except Exception:
            info = {}
        known = getattr(self.errands, "known_have", {}) or {}
        try:
            kit_t = {k.lower(): v for k, v in self.s.partysync.kit_times().items()}
        except Exception:
            kit_t = {}
        now, out = time.time(), None
        for m in members:
            kit = info.get(m.lower(), {}).get("kit")
            mine = set(kit) if isinstance(kit, (list, tuple, set, frozenset)) else set()
            # 0.8.227.6 (Dan: "if i have revolution drop his log raft will mudpilot know?"): their MudPilot's kit,
            # newer than an '@have' yes, wins — the yes was before the drop
            since = kit_t.get(m.lower(), 0) if isinstance(kit, (list, tuple, set, frozenset)) else 0
            mine |= {n for (who, n), (yes, t) in known.items() if who == m.lower() and yes and now - t < 12 * 3600
                     and t > since}
            mine -= {n for (who, n), (yes, t) in known.items() if who == m.lower() and not yes and now - t < 12 * 3600
                     and not (isinstance(kit, (list, tuple)) and n in kit)}
            out = mine if out is None else (out & mine)
        return frozenset(out or ())

    def can_pick_doors(self) -> bool:
        """Picklocks on your stat sheet ('st') good enough to pick the locks a key opens."""
        return (self.st.picklocks or 0) >= self.PICK_GOOD

    def path_toll(self, mp: MPath) -> int:
        """All the tolls (copper) the gates on this path charge, each time it crosses one. 0.8.201, bug hunt: it was
        the biggest one — 450 copper passed two 300 gates, the first took 300 and the walk stopped at the second."""
        w, total = self.s.world, 0
        for stp in mp.steps:
            ex = step_exit(w, stp)                  # (0.8.201, walk check: room-command exits too)
            if ex and ex.kind == "toll":
                m = re.search(r"Toll:\s*(\d+)", ex.etype)
                total += int(m.group(1)) if m else 0
            elif ex is not None and (getattr(ex, "req", None) or {}).get("price"):
                total += int(ex.req["price"])        # a fare ('secure passage', a boat): paid the same way (0.8.222)
        return total

    def carry_sets(self, mp: MPath) -> list:
        """[frozenset] items each walker on this path must carry one of (a raft for the river, the golden idol)."""
        w, steps = self.s.world, []
        for stp in mp.steps:
            ex = step_exit(w, stp)                  # (0.8.201, walk check: room-command exits too)
            steps.append((stp.dest if ex is None else stp.room, ex))
        # already in the desert: the stretch walking out of it can't be helped by fetching a waterskin (that's more
        # desert too) — only desert the way goes back into later counts (Dan, 2026-11-04)
        spells = getattr(w, "room_spells", {}) or {}
        here = (mp.steps[0].room if mp.steps and mp.steps[0].room else None) or self.st.room
        mine, skip = spells.get(here) if here else None, 0
        if mine:
            for room, ex in steps:
                if spells.get(ex.to if ex else room) != mine:
                    break
                skip += 1
        try:
            return w.carry_needs(steps, skip_spell=skip)
        except Exception as ex:
            self.log(f"Needed items: couldn't read the room spells ({ex})")
            return []

    def carry_pick(self, items, own=True) -> int:
        """The one to get out of 'any of these': the cheapest a shop sells (a log raft over a canoe)."""
        w = self.s.world
        # our own, hidden at the loop, first (Dan, 2026-11-16: Miserable's log raft was stashed at the Stonecaps and
        # MudPilot set off to buy a wooden skiff — 'stash' isn't 'shop', so the raft was never in the running)
        st_ = getattr(self, "stash", None)
        mine = [n for n in items if own and st_ is not None and n in st_.stashed()]
        if mine:
            return min(mine)
        shop = [n for n in items if (self.errands.source_for(n) or {}).get("kind") == "shop"]
        return min(shop or items, key=lambda n: ((w.items.get(n) or {}).get("price") or 0, n))

    def missing_items(self, mp: MPath):
        """(missing hard needs, missing soft needs) or None if the inventory isn't known yet."""
        needs = self.path_needs(mp)
        carry = self.carry_sets(mp)
        if not needs and not carry:
            return [], []
        have = self.held_items()
        if have is None:
            return None
        hard = [n for n, soft in needs if not soft and n not in have]
        hard += [p for p in (self.carry_pick(s) for s in carry if not s & have) if p not in hard]
        return hard, [n for n, soft in needs if soft and n not in have]

    def _skip_past_target(self, mp: MPath, hard: list) -> list:
        """0.8.223 (fight3 #4): an item carried against the rooms on the way (a waterskin for the desert) whose
        nearest source is reached only by walking through the Go to's own target isn't fetched — the walk there crosses
        the same rooms anyway (12/1747 → 12/977: through 12/977 to Nekojin's store and 30 rooms back, 112 rooms for
        26). Exit needs (keys, a rope) are always fetched. The items still to fetch."""
        tgt = getattr(self, "_goto_target", None)
        here = self.st.room
        if not tgt or isinstance(tgt, (set, frozenset)) or not here:
            return hard
        tgt = tuple(tgt)
        exit_needs = {n for n, _soft in self.path_needs(mp)}
        carry = set().union(*self.carry_sets(mp)) if hard else set()
        w, out = self.s.world, []
        for n in hard:
            if n in exit_needs or n not in carry:
                out.append(n)
                continue
            src = self.errands.source_for(n, toward=tgt)
            room = tuple(src["room"]) if src and src.get("room") else None
            rt = w.route(tuple(here), room, level=self.route_level(), have=set(self.held_items() or ()),
                         avoid=self.avoid_set() or None) if room and room != tuple(here) else None
            if room == tgt or (rt and any(tuple(e.to) == tgt for e in rt)):
                self.log(f"Not fetching the {w.item_name(n)} first: the way to {src['what']} goes through "
                         f"{tgt[0]}/{tgt[1]} itself — going straight there")
                continue
            out.append(n)
        return out

    def _party_cant_buy(self, mp: MPath, loop, hard=()) -> bool:
        """Leading, before an errand for your own items: what each walker needs that no shop sells (the golden idol)
        is asked of the party first — it did a whole king-crab run, then said nobody could get the idol (party3
        #4). Followers known to carry it (party sync, an earlier '@have') aren't asked. True = holding for answers."""
        if not self.st.party or not self.s.comeback.leading():
            return False
        carry = self.carry_sets(mp)
        if not carry:
            return False
        known, er = self.party_carry(), self.errands
        # one we're off to buy for ourselves anyway is asked about first too (report 12-21: the leader walked 41 rooms
        # to the General Store for its own rope and grapple, back, then asked the party and went again for the
        # member's) — the round's shopping trip then buys ours as well (errands._asking_tick)
        mine = set(hard or ())
        odd = [c for c in carry if not (frozenset(c) & known)
               and (frozenset(c) & mine
                    or not any((er.source_for(i) or {}).get("kind") == "shop" for i in c))]
        if not odd or not er.party_check(mp, loop, odd):
            return False
        if er.asking:
            er.asking["recheck"] = True              # (everyone has it: plan the walk again — the errand comes next)
        return True

    NEVER_AUTO_ON = {"auto_nuke"}

    def switches_on(self, why):
        """A loop starting or a Go to arriving: Combat, Heal (and the rest of 'turn these on') back on, even if you
        switched them off to run there — never Nuke: off stays off (Dan, 2026-11-02: "Combat should be, nuke
        shouldnt... Combat and heal should auto turn on when your looping or arrive at a loop")."""
        cfg = self.cfg
        on = []
        if why == "Looping" and not cfg.auto_combat:
            # a loop always fights, whatever 'turn these on' says (Dan, 2026-11-20: "never does it make sense to
            # loop with combat off" — running TO the loop with it off is fine)
            on.append("auto_combat")
        if cfg.arrive_auto_on:
            # (Dan, 2026-12-09: "auto on after you arrive at a location or start of a loop it should automatically
            #  turn heal/rest/bless/combat on" — bless joins whatever list the profile saved)
            want = list(cfg.arrive_turn_on or []) + ["auto_bless"]
            on += [k for k in want if k not in self.NEVER_AUTO_ON and hasattr(cfg, k)
                   and not getattr(cfg, k) and k not in on]
        for k in on:
            setattr(cfg, k, True)
        if on:
            self.log(f"{why} — turned on " + ", ".join(k.replace("auto_", "") for k in on))
            self.s.on_settings_changed()
        if why == "Looping" and "auto_combat" in on and self.st.party and not self.s.my_leader():
            # leading: a '.@auto-combat off' to run here switched the followers off too — they fight at the loop as well
            self.s.send("@auto-combat on", from_bot=True)

    def _forget_too_strong(self, why: str):
        """You started it yourself (a Go to, Rego, a loop or path you picked): try again past what we ran from.
        (0.8.258, player report "not attacking": after running from a cave worm twice, the worm loop he picked and
        Rego'd twice walked out of the room with the worm in it and never attacked it, for the whole 30 minutes)"""
        d = getattr(self, "_too_strong", None)
        if not d:
            return
        rooms = set(d)
        names = ", ".join(sorted({v[1] for v in d.values()}))
        self._too_strong = {}
        w = self.s.world
        ua = getattr(w, "user_avoid", None)
        if ua:
            w.user_avoid = frozenset(r for r in ua if tuple(r) not in rooms) or None
        self.log(f"{why} — trying the {names} again (you started it yourself)")

    def _user_started(self, n=5) -> bool:
        try:
            return any(f.startswith(("app.", "gotodlg.")) for f, _fn in _callers(2, n))
        except Exception:
            return False

    def start_path(self, mp: MPath, loop: bool | None = None, checked: bool = False):
        if getattr(self, "_too_strong", None) and self._user_started():
            self._forget_too_strong(f"{'Loop' if loop else 'Path'} {mp.title}")
        self._expect_dest = None                     # (a step from the walk before isn't this one's — m1617c E1)
        self.no_route_msg = ""                       # (a walk is going: an old plan's reason isn't @status's answer — flags2 #8)
        self._opening_dir = None                     # (nor the last door opened, on another loop — loopsD D1)
        sn_ = getattr(self, "_stop_norest", 0)
        if sn_:
            # Stop's 'not resting for 2 minutes' was about the rest going on then, not this trip: rests before traps
            # and when hurt work again (0.8.223, m1315 R4 — a Go to a minute after Stop hung up on the lever traps)
            self._stop_norest = 0
            if getattr(self, "_no_rest_until", 0) == sn_:
                self._no_rest_until = 0
        if getattr(mp, "lair_camp", False):
            # (0.8.201, Dan) a stash / train / bank trip that left from Camp lairs comes back to camping — there's no
            # path to walk; camping picks its next lair from wherever the trip ended
            lc = getattr(self.s, "lair_camp", None)
            if lc is not None:
                lc.trip_over()
            return
        if self.dead_blocked(f"walking '{mp.title}'"):
            return
        # walking something now: whatever Rego / a reconnect would have carried on with is history (Evolution,
        # 2026-11-01: a Go to 8/493 left over from an earlier relog sat under the loop it was started on by hand, and
        # a restart's @rego sent the party off on a key errand through a dangerous lair instead of the loop)
        self.resume = None
        if getattr(self.s, "_drop_resume", None) is not None:
            self.s._drop_resume = None
        if self.st.party or getattr(self.s.comeback, "_last_members", None):
            self._cool["par"] = 0                     # a new trip: check who's with us first
        self._expect_seq, self._resends = None, (None, 0)
        self._drift = []
        if checked and mp.resolved and self.st.party:
            # (12-14: the party-items check starts the walk with checked=True, which skipped the toll top-up below —
            #  a follower with no money was left at the Silvermere toll gate while the rest walked on)
            toll_ = self.path_toll(mp)
            if toll_:
                self.s.partysync.pay_tolls(toll_)
        if self.cfg.check_needed_items and not checked and mp.resolved:
            miss = self.missing_items(mp)
            if miss is None:
                self.log("Checking your inventory for the keys/items this path needs…")
                self._await_inv = (mp, loop, self.st.inv_seq, time.time())
                self.send("i")
                return
            hard, soft = miss
            ea = self.errands.active
            if ea:
                # the errand's own walk to get them: they're what it's going for, not a reason to start another
                # errand (Buddy, 2026-11-04: in the desert with no waterskin, 'Go to 6/1335 General Store' needed a
                # waterskin from 6/1335 and detoured there every 5 s without moving)
                fetching = {t_["num"] for t_ in ea.get("todo") or []}
                later = []
                if ea.get("todo") and self.errands._is_leg(ea, mp):
                    # 0.8.223 (m349 #6): on the errand's walk to one item, an item it gets LATER that this walk needs
                    # (the log raft for the Silver River on the way to the fang farm) is got first — not walked
                    # without. Each one moves up once at most (no ping-pong); recipe / farm steps keep their order
                    cur_ = ea["todo"][0]
                    rooms_ = {tuple(cur_["room"])} if cur_.get("room") else set()
                    rooms_ |= {tuple(r_) for r_ in cur_.get("rooms") or []}
                    now_ = {cur_["num"]} | {t_["num"] for t_ in ea["todo"]
                                            if t_.get("room") and tuple(t_["room"]) in rooms_}
                    later = [t_ for t_ in ea["todo"][1:] if t_["num"] in hard and t_["num"] not in now_
                             and not t_.get("moved_up") and t_.get("kind") in ("shop", "monster", "ask", "stash",
                                                                                "party")]
                    # (#22, Dan 12-21: raft → king crab claw → raft, 4 Go tos in 20 s — this item was moved up FOR the
                    #  one this walk now wants first: they need each other, so stop reshuffling and walk it as planned)
                    back_ = [t_ for t_ in later if t_["num"] in (cur_.get("moved_for") or ())]
                    if back_:
                        later = [t_ for t_ in later if t_ not in back_]
                        self.log(f"{self.s.world.item_name(cur_['num'])} and "
                                 f"{', '.join(self.s.world.item_name(t_['num']) for t_ in back_)} each need the other "
                                 f"— not swapping them again, walking it as planned")
                if later:
                    ids_ = {id(t_) for t_ in later}
                    for t_ in later:
                        t_["moved_up"] = True
                        t_["moved_for"] = list(t_.get("moved_for") or ()) + [cur_["num"]]
                    ea["todo"] = later + [t_ for t_ in ea["todo"] if id(t_) not in ids_]
                    ea["at"], ea["tries"] = None, 0
                    names_ = ", ".join(self.s.world.item_name(t_["num"]) for t_ in later)
                    self.log(f"'{mp.title}' needs the {names_} this errand gets later — getting "
                             f"{'it' if len(later) == 1 else 'them'} first")
                    self.walking = False
                    self.set_mode("auto")
                    self.status = f"Getting {names_} first"
                    return
                hard = [n for n in hard if n not in fetching]
                soft = [n for n in soft if n not in fetching]
            elif hard and mp.title.startswith("Go to "):
                hard = self._skip_past_target(mp, hard)
            w = self.s.world
            toll = self.path_toll(mp)
            cash = self.st.wealth
            if toll and self.st.party:
                # a follower short of the tolls gets gold first (0.8.227.6, Dan: PVE Evolution had none)
                self.s.partysync.pay_tolls(toll)
                cash = self.st.wealth
            if toll and cash is not None and cash < toll:
                nrm_ = self.no_route_msg
                if self.s.trips.withdraw_for(mp, loop, toll - cash):
                    self.no_route_msg = nrm_         # (its bank search's own "No route: …" isn't this walk's — regr3 #2)
                    return                           # off to the bank first, then this path
                msg_ = f"Not walking '{mp.title}': the tolls on it come to {toll:,} copper and you have {cash:,}"
                # (goto_sweep 2026-12-06: through give_up like the other refusals here — a plain stop left goto()
                #  saying it went: no popup for your own Go to, @goto answered "walking", a Go to off a loop stood still)
                self.give_up(msg_, mp, self.after_goto,
                             getattr(self, "_goto_target", None) if mp.title.startswith("Go to ") else None)
                return
            if soft and cfg_auto_get(self.cfg):
                # "Key: 475 [or any picklocks]" — the way back is often key-only, so fetch it if we can
                # (not with good picklocks: PVE fetched the green metal and large iron keys at Picklocks 182 —
                # except a key that's right there for the asking or the touching: Dan, the gate key from the
                # statue at Dark-Elf City's gate is how it's done)
                srcs = {n: self.errands.source_for(n, extra=hard) for n in soft}
                picks = self.can_pick_doors() or bool(self.st.picklocks or self.st.strength)   # (soft = doable)
                # 'right there' = on the way or one step off it. Dan, 2026-11-11: the Crimson Fortress gate bashes at
                # ~90 strength; its dirty obsidian key is a witchunter's quest ('ask witchunter' in a town shop on
                # another map) — a Go to sent everyone off to ask for it, when nobody but a witchunter can get one
                on_way = {s.room for s in mp.steps if s.room} | {s.dest for s in mp.steps if getattr(s, "dest", None)}
                near = set(on_way)
                for rm in on_way:
                    r_ = w.room(rm)
                    near |= {tuple(e.to) for e in (r_.exits.values() if r_ else []) if getattr(e, "to", None)}
                fetchable = [n for n in soft if srcs[n] and (not picks or (
                    ((srcs[n]["kind"] == "ask" and not srcs[n].get("chain")) or srcs[n].get("summon"))
                    and tuple(srcs[n].get("room") or ()) in near))]
                hard, soft = hard + fetchable, [n for n in soft if n not in fetchable]
            if getattr(self.cfg, "hazard_counters", False) and not ea:
                # 0.8.201 (Dan): a cheap item that stops the rooms that hurt on the way (hazards.py; capped, off by default)
                from .hazards import extra_buys
                hard += [n for n in extra_buys(self, mp) if n not in hard]
            cb_ = getattr(self, "_counter_buy", None)
            if cb_ and not ea and time.time() - cb_["t"] < 3 * 3600 and mp.title.startswith("Go to ") and \
                    tuple(getattr(self, "_goto_target", None) or ()) == cb_["target"] and \
                    cb_["item"] not in (self.held_items() or set()) and cb_["item"] not in hard:
                hard.append(cb_["item"])             # (0.8.224: the counter you said yes to fetching — _ask_counter)
            if hard and time.time() - (getattr(self.st, "inv_at", 0) or 0) > 10:
                # look in your own pack before asking anyone (Dan, 2026-11-05: Buddy handed Evolution the glowing
                # red amulet, then Evolution asked the party for one and stopped — the pack list was from before)
                self.log("Checking your inventory again before getting " + ", ".join(w.item_name(n) for n in hard))
                self._await_inv = (mp, loop, self.st.inv_seq, time.time())
                self.send("i")
                return
            if soft:
                gk_ = w.ghost_keys()                 # (a door whose 'key' isn't a real item: no "No item #1" — partyA #6)
                real_ = [w.item_name(n) for n in soft if n not in gk_]
                self.log(("No " + ", ".join(real_) + " — will try" if real_ else "Will try") +
                         " picking/bashing " + ("those doors" if len(soft) > 1 else "that door"))
            gh_ = [n for n in hard if n in w.ghost_keys()] if hard else []
            if gh_:
                # (2026-11-29, path_refusals sweep: "you need item #1 — can't fetch item #1 automatically (quest item…)"
                #  for the Dark-elf Town Gates, 8/462 N '(Key: 1 [or 31 picklocks/strength])' at strength 30 — there is
                #  no key to fetch; that door is picked or bashed only)
                at_ = next(((stp.room, ex_) for stp in mp.steps for ex_ in [step_exit(w, stp)]
                            if ex_ and (w.exit_need(ex_) or (None,))[0] in gh_ and stp.room), None)
                where_ = (f"the {DIR_WORDS.get(at_[1].dir, at_[1].dir).lower()} door of {w.room(at_[0]).name} "
                          f"({at_[0][0]}/{at_[0][1]}) {at_[1].etype}") if at_ and w.room(at_[0]) else "a locked door"
                self.give_up(f"Not walking '{mp.title}': {where_} has no key in the game — it's only picked or "
                             "bashed, and your picklocks / strength (or the party's) aren't enough yet",
                             mp, self.after_goto,
                             getattr(self, "_goto_target", None) if mp.title.startswith("Go to ") else None)
                return
            if hard:
                names = ", ".join(w.item_name(n) for n in hard)
                if cfg_auto_get(self.cfg):
                    if not ea and self._party_cant_buy(mp, loop, hard):
                        self.walking = False         # (the party's idol first, then your errand — party3 #4)
                        return
                    ok, why = self.errands.plan(mp, loop, hard)
                    if ok:
                        if self.walking and self.path is not mp and self.errands.active is None and                                 (getattr(self.s.trips, "trip", None) or {}).get("kind") == "withdraw":
                            return                   # off to the bank first and already walking there (live_1201:
                            # Miserable PVE 12-01 — this stopped the bank walk, then it went to the shop with 0 copper)
                        self.walking = False
                        self.set_mode("auto")
                        self.status = f"Getting {names} first"
                        return
                    doors = {n for n, sft in self.path_needs(mp) if sft}
                    doors |= {w.exit_need(e_)[0] for stp in mp.steps for e_ in [step_exit(w, stp)]
                              if e_ is not None and e_.kind == "key" and w.exit_need(e_)
                              and not self.DOOR_NEED_RE.search(e_.etype or "")}   # (key-only doors: as before)
                    if self.cfg.bash_key_doors and all(n in doors for n in hard):
                        self.log(f"Can't fetch {names} ({why}) — walking anyway; the door gets picked/bashed")
                        hard = []
                    else:
                        # a boss hunt / a Go to off a loop: back to the loop, not stood there (give_up)
                        self.give_up(f"Not walking '{mp.title}': you need {names} — {why}", mp, self.after_goto,
                                     getattr(self, "_goto_target", None) if mp.title.startswith("Go to ") else None)
                        return
                if hard and cfg_auto_get(self.cfg):
                    self.s.on_alert(f"Path needs {names}")
                    return
                elif hard:
                    self.stop(f"Not walking '{mp.title}': you need {names}")
                    self.s.on_alert(f"Path needs {names}")
                    return
            # leading a party: everyone needs their own raft / idol, or the party drowns behind you
            # (not on the errand's own walk to the shop for them: asking again there replaced the errand, and its
            # 'then on to' became the shop itself — Buddy stopped dead at the Village Store, 2026-11-04. Every other
            # errand leg asks too, keeping the errand — party3 #2: the leader's raft run walked raftless followers
            # down the Silver River)
            if not mp.title.startswith("Go to "):
                # a loop / imported path led through a level / class / race / alignment gate a member can't pass: a Go
                # to plans round those, a loop just walked them — the member was turned back and left on the near side
                # every lap (cohesion_gates 12-20)
                pg_ = self._party_gate_block(mp)
                if pg_:
                    self.give_up(f"Not walking '{mp.title}': {pg_}", mp, self.after_goto)
                    return
            carry = self.carry_sets(mp)
            ea_ = self.errands.active
            shop_leg = bool(ea_ and (ea_.get("todo") or [{}])[0].get("for"))
            if carry and not shop_leg and self.errands.party_check(mp, loop, carry, leg=bool(ea_)):
                self.walking = False
                return
            # a quest flag decides the way (the pyramid's arches): is everyone's flag one that gets through?
            if self.partyflags.check(mp, loop):
                self.walking = False
                return
        self._await_inv = None
        self._note_loop_spot()
        pf_ = getattr(self, "partyflags", None)
        if pf_ is not None and pf_.asking and pf_.asking.get("mp") is not mp:
            pf_.asking = None                        # (a walk that set off another way: that flag question is moot)
        self.path = mp
        self.loop = mp.is_loop if loop is None else loop
        self.walking = True
        if self.loop and not mp.title.startswith("Go to "):
            self.switches_on("Looping")
            self._sneak_off_for_loop(mp)
        self.paused = False
        self.detour = None
        # a loop left mid-way (a comeback's Go to, Stop, a dropped line) carries on from the copy of this room nearest the
        # step it was on — from step 1 it took the copy nearest the loop's start: Tidepool's 13/420 (steps 64 and 75)
        # skipped the 10-step spur in between, 13/445 (16 and 41) walked 25 steps again (loop_walker 2026-12-06). At
        # the loop's first room (a Go to its start) it starts at step 1, as ever
        ls_ = getattr(self, "_loop_spot", None)
        at_ = ls_[1] if (ls_ and ls_[0] is mp and mp.steps and self.st.room != mp.steps[0].room) else 0
        j_ = self._index_for_current(at_)
        self.idx = j_ if j_ is not None else at_ % max(1, len(mp.steps))
        self.pilot.start(mp)
        self._loop_reset_pending = None
        rotating = getattr(self, "_rotating_to", None) is mp
        if not mp.title.startswith("Go to "):
            self._rotating_to = None
        if not mp.title.startswith("Go to ") and getattr(self, "_lap_path", None) is not mp:
            self._lap_path, self.laps = mp, 0
            if self.loop and not rotating:      # a rotation keeps the night's exp/hr going
                # a new loop: exp/hr starts fresh — but only once we're actually on it, not
                # while walking there from the bank
                self._loop_reset_pending = mp
        if self.loop and not mp.title.startswith("Go to ") and not self._loop_reset_pending:
            self.s.loopstats.lap_start(mp, part=self.idx > 0)   # a (re)started lap is measured from here (mid-way:
            #                                                       not counted as a lap — bug hunt 2026-12-06)
        self._anchor()
        self._await_seq = None
        self._last_progress = time.time()
        if not mp.title.startswith("Go to "):
            self.last_path, self.last_loop = mp, self.loop
            if self.loop:
                self.note_loop(mp)
        # back on a loop after a Go to (an errand, a boss hunt) with a raft bought for it: stash it once we're on the
        # loop — not only on a brand-new loop (Evolution, 2026-11-06: rafts carried all day on Rotting Glade Full)
        self._stash_pending = mp if self.loop and not mp.title.startswith("Go to ") else None
        self.set_mode("auto")
        self.log(f"Walking {'loop' if self.loop else 'path'}: {mp.title} ({len(mp.steps)} steps)")
        try:
            self._hidden_heads_up(mp)
        except Exception:
            pass

    def _note_loop_spot(self):
        """The loop we're leaving and the step it was on: start_path carries on from there (loop_walker 2026-12-06)."""
        mp = self.path
        if mp is not None and self.loop and mp.steps and not mp.title.startswith("Go to "):
            self._loop_spot = (mp, self.idx)

    def _begin_loop(self, mp):
        """Arrived on a new loop: reset our exp/hr, ask the party to reset theirs, start lap timing."""
        self._loop_reset_pending = None
        self.s.state.reset_stats()
        self.s.stats.reset()
        self.s.loopstats.lap_start(mp, part=self.idx > 0)
        sent = []
        if self.cfg.party_reset_on_loop:
            me = (self.cfg.my_name or "").lower()
            for name in list(self.st.party or []):
                first = str(name).split()[0]
                if first and first.lower() != me:
                    self.send(self.cfg.party_reset_cmd.format(name=first))
                    sent.append(first)
        self.log(f"On loop '{mp.title}' — exp/hr reset" + (f", @reset sent to {', '.join(sent)}" if sent else ""))
        self._stash_pending = mp                     # rafts are heavy: hidden here while the loop doesn't need them
        self._stash_tell = True                      # (a new loop: the party's told too, whatever we carry)

    # areas MudPilot prompts before routing through, for everyone by default (Dan: dangerous for lower levels —
    # Negative Power Plane has a level gate, Black Wasteland has the Lord of the Hunt). Each character can add
    # more in Settings → Other → Routing; avoid_mode "allow" turns the prompting off.
    DEFAULT_PROMPT_AREAS = ("negative power plane", "black wasteland",
                            "webbed mine")    # Dan: rooms of wraith spiders — too much for a couple of level 45s
    # the same, on one map only (the name's used elsewhere for safe places). Dan, 12-13: the graveyard beside
    # Blackwood Forest "gets people killed" — 56 of 60 Go tos from Town Square into Blackwood cut through 15 of its
    # rooms; the way round is 2 rooms longer
    DEFAULT_PROMPT_MAP_AREAS = (("graveyard", 17),)

    def _prompt_area_names(self) -> list:
        """Every built-in prompt area's name (the map-limited ones too) and the character's own avoid names."""
        return (list(self.DEFAULT_PROMPT_AREAS) + [n for n, _m in self.DEFAULT_PROMPT_MAP_AREAS] +
                [x.lower() for x in (self.cfg.avoid_names or []) if x.strip()])

    NPP_SAFE_LEVEL = 50

    def _npp_level_ok(self) -> bool:
        """0.8.225 (Dan): from level 50 (the party's lowest) the Negative Power Plane is much less dangerous — not
        avoided any more (the shipped avoid list names it, so yours can't be told from the default)."""
        try:
            return int(self.route_level() or 0) >= self.NPP_SAFE_LEVEL
        except Exception:
            return False

    def _npp_only_ok(self, area) -> bool:
        """0.8.225 (Dan): under level 50 the Negative Power Plane is avoided — unless it's the only way: then it goes."""
        return "negative power plane" in (area or "").lower()   # (the shipped avoid list names it too: Dan's rule)

    def avoid_set(self) -> frozenset:
        """Rooms to prompt before routing through: the built-in prompt areas, plus names on your avoid list
        (e.g. Negative Power Plane) and listed map/rooms."""
        cfg, w = self.cfg, self.s.world
        npp_ok = self._npp_level_ok()
        key = (id(w), tuple(cfg.avoid_names or []), tuple(cfg.avoid_rooms or []), npp_ok,
               tuple(self.DEFAULT_PROMPT_AREAS), tuple(self.DEFAULT_PROMPT_MAP_AREAS))
        if getattr(self, "_avoid_key", None) != key:
            names = [n for n in list(self.DEFAULT_PROMPT_AREAS) + [x.lower() for x in (cfg.avoid_names or []) if x.strip()]
                     if not (npp_ok and "negative power plane" in n)]   # (the shipped avoid list has NPP too)
            rooms = set()
            if names:
                rooms = {k for k, r in w.rooms.items() if any(n in r.name.lower() for n in names)}
            for n, m in self.DEFAULT_PROMPT_MAP_AREAS:
                rooms |= {k for k, r in w.rooms.items() if k[0] == m and n in r.name.lower()}
            for t in cfg.avoid_rooms or []:
                m = re.match(r"^\s*(\d+)\s*/\s*(\d+)", str(t))
                if m:
                    rooms.add((int(m.group(1)), int(m.group(2))))
            self._avoid_key, self._avoid = key, frozenset(rooms)
        return self._avoid

    def avoid_for(self, target, here=None) -> frozenset:
        """_avoid_for_target(target), and with `here` also less the avoided area round a pocket you're standing in
        (_avoid_pocket): out of there you just walk, as from inside the area itself."""
        avoid = self._avoid_for_target(target)
        return avoid - self._avoid_pocket(here, avoid) if here and avoid else avoid

    POCKET_MAX = 600

    def _avoid_pocket(self, here, avoid) -> frozenset:
        """Rooms of avoid to let go of for a walk starting at `here`: `here` is in a pocket only the avoided area leads
        out of (hunt 12-20 pathing_sim: the Mausoleum, ~230 rooms, and the Death Minion's Tomb 17/347 are left only
        through map 17's Graveyard — every Go to out asked "the only way goes through Graveyard", and unattended (Rego,
        Comeback, back to the loop) it refused: stuck in there). Standing in an avoided room already walks out
        (`here in avoid`); a pocket is the same thing. Gives the avoided area joined to the pocket (that prompt area's
        rooms only — Black Wasteland next door stays avoided); empty when `here` reaches > POCKET_MAX rooms without
        crossing avoid (no pocket), or is in avoid itself."""
        if not here or not avoid or tuple(here) in avoid:
            return frozenset()
        here = tuple(here)
        ck = (id(avoid), here)
        hit = getattr(self, "_avoid_pocket_cache", None)
        if hit and hit[0] == ck:
            return hit[1]
        w = self.s.world
        seen, todo, edge = {here}, [here], set()
        while todo and len(seen) <= self.POCKET_MAX:
            r = w.room(todo.pop())
            for ex in (r.exits.values() if r else ()):
                t = tuple(ex.to) if getattr(ex, "to", None) else None
                if not t or t not in w.rooms:
                    continue
                if t in avoid:
                    edge.add(t)
                elif t not in seen:
                    seen.add(t)
                    todo.append(t)
        out = frozenset()
        if edge and len(seen) <= self.POCKET_MAX:
            nm = [n for n in self._prompt_area_names() if any(n in (w.room(k).name or "").lower() for k in edge)]
            same = (lambda k: w.room(k) is not None and any(n in w.room(k).name.lower() for n in nm)) if nm else \
                (lambda k: w.room(k) is not None and w.room(k).name in {w.room(e).name for e in edge})
            area, todo = {k for k in edge if same(k)}, [k for k in edge if same(k)]
            while todo:
                r = w.room(todo.pop())
                for ex in (r.exits.values() if r else ()):
                    t = tuple(ex.to) if getattr(ex, "to", None) else None
                    if t and t in avoid and t not in area and same(t):
                        area.add(t)
                        todo.append(t)
            out = frozenset(area)
        self._avoid_pocket_cache = (ck, out)
        return out

    def _avoid_for_target(self, target) -> frozenset:
        """avoid_set() for a Go to to `target`: a target inside an avoided area may be walked to through that area.
        (0.8.201, walk check: only the goal room itself was exempt — Go to 8/958 in the Negative Power Plane was
        refused "goes through Black Wasteland" though a 115-room way exists through the rest of the NPP; 8/1085 walked
        651 rooms instead of 116.) Drops the avoided rooms joined to the target, the rest of the list stays."""
        avoid = self.avoid_set()
        if not avoid or isinstance(target, (set, frozenset)) or not target or tuple(target) not in avoid:
            return avoid
        ck = (id(avoid), tuple(target))
        hit = getattr(self, "_avoid_for_cache", None)
        if hit and hit[0] == ck:
            return hit[1]
        w, adj = self.s.world, {}
        # only the target's own area: the Negative Power Plane touches Black Wasteland, which stays avoided
        tn = (w.room(target).name if w.room(target) else "").lower()
        names = [n for n in self._prompt_area_names() if n in tn]
        area = {k for k in avoid if w.room(k) and (any(n in w.room(k).name.lower() for n in names) if names
                                                    else w.room(k).name.lower() == tn)}
        for k in area:
            r = w.room(k)
            for ex in (r.exits.values() if r else ()):
                if ex.to in area:
                    adj.setdefault(k, set()).add(ex.to)
                    adj.setdefault(ex.to, set()).add(k)
        comp, todo = {tuple(target)}, [tuple(target)]
        while todo:
            for n in adj.get(todo.pop(), ()):
                if n not in comp:
                    comp.add(n)
                    todo.append(n)
        out = frozenset(avoid - comp)
        self._avoid_for_cache = (ck, out)
        return out

    def route_level(self):
        """The level to route on: the party's lowest (a level-30 follower can't take the level-40 portal into the
        Negative Power Plane), else your own. Followers running MudPilot tell their level (partysync)."""
        mine = self.st.level or self.cfg.char_level or None
        try:
            lv = self.s.partysync.levels()
        except Exception:
            lv = {}
        low = min(lv.values()) if lv else None
        return min(mine, low) if (mine and low) else (mine or low)

    def route_top_level(self):
        """The party's highest level (yours alone, solo): a 'Level 0 to 5' gate has to let the highest through too
        (partyA #1: an L55 leader with an L3 follower walked to the Silver River's 'Level 0 to 3' gate)."""
        mine = self.st.level or self.cfg.char_level or None
        try:
            lv = self.s.partysync.levels()
        except Exception:
            lv = {}
        top = max(lv.values()) if lv else None
        return max(mine, top) if (mine and top) else (mine or top)

    def _party_gate_block(self, mp) -> str:
        """Leading: the first level / class / race / alignment gate on this path that stops a member we know about —
        "the north exit of X (1/72) is for levels 10-999 — Revolution (level 5) can't go through". '' = none. Your
        own refusals are left to the walk, as before (cohesion_gates 12-20)."""
        st, w = self.st, self.s.world
        me = (self.cfg.my_name or "").lower()
        if not any(n.lower() != me for n in (st.party or {})) or not self.x.leading():
            return ""
        try:
            self.s.route_char()                      # (the party's classes / races / alignments as they are now)
            lv = {n: int(v) for n, v in self.s.partysync.levels().items() if n.lower() != me}
        except Exception:
            lv = {}
        names = [n for n in ((w.char or {}).get("party_names") or []) if n.lower() != me]
        for stp in mp.steps:
            ex = step_exit(w, stp)
            if ex is None or not ex.etype or not stp.room:
                continue
            r_ = w.room(stp.room)
            where = (f"the {DIR_WORDS.get(ex.dir, ex.dir or '').lower()} exit of {r_.name if r_ else '?'} "
                     f"({stp.room[0]}/{stp.room[1]})")
            m = w.LEVEL_RE.search(ex.etype) if ex.kind == "restricted" else None
            if m:
                lo, hi = int(m.group(1)), int(m.group(2)) or 9999
                bad = [f"{n} (level {v})" for n, v in sorted(lv.items()) if not lo <= v <= hi]
                if bad:
                    return f"{where} is for levels {lo}-{m.group(2)} — {' and '.join(bad)} can't go through"
            why = w.gate_why(ex)
            if why and any(f"{n} (" in why for n in names):
                return f"{where}: {why}"
        return ""

    def _party_gate_ahead(self, step, here) -> bool:
        """Leading: the next step goes through the exit a member told us turned them back ('@mpsync gate', partysync).
        A Go to plans again (that exit is a wall for the party now); a loop stops and says why — walking it on left
        them behind at that gate every lap (cohesion_gates 12-20). True = don't take the step."""
        pg = getattr(self, "_party_gates", None)
        if not pg or not step.dir or here is None:
            return False
        g = pg.get((tuple(here), step.dir))
        if not g or time.time() - g["t"] > 3600 or \
                not any(n.lower() == g["who"].lower() for n in (self.st.party or {})):
            return False
        r_ = self.s.world.room(here)
        where = f"the {DIR_WORDS.get(step.dir, step.dir).lower()} exit of {r_.name if r_ else '?'} ({here[0]}/{here[1]})"
        if self.path is not None and self.path.title.startswith("Go to ") and getattr(self.pilot, "active", False) \
                and not g.get("replanned"):
            g["replanned"] = True
            self.pilot.need_plan = True              # (the exit is refused for routing: the plan goes round it)
            self.log(f"{g['who']} can't get through {where} — planning the Go to round it")
            return True
        self.stop(f"Stopped: {g['who']} can't get through {where} ('{g['why']}') — this way leaves them behind; "
                  f"pick a way the whole party can walk")
        self.s.on_alert(f"{g['who']} can't get through {where}")
        return True

    def every_item(self) -> set:
        """'As if you had every item' for planning a fetch — minus ones that split a party (amber talisman)."""
        from .board_fixes import PARTY_SPLIT_ITEMS
        w = self.s.world
        me = (self.cfg.my_name or "").lower()
        # doors whose key isn't in the item list ('Key: 1 [or 31 picklocks/strength]' — the Town Gates archway,
        # 8/462) can only be picked or bashed: count them as open, the walk bashes them (Revolution, 2026-10-30)
        ghost = w.ghost_keys()
        if not any(n.lower() != me for n in (self.st.party or {})):
            return set(w.items) | ghost
        return {n for n in w.items if w.item_name(n).lower() not in PARTY_SPLIT_ITEMS} | ghost

    def plan_items(self, target=None) -> set:
        """every_item() for planning a walk: minus the item an errand is out getting when this walk is that errand's
        leg (fight3 #0: the leg to the chiseled key planned through that key's own door at 16/1994; m1617 #3 covered
        errands.source_for only)."""
        every = self.every_item()
        ea = getattr(getattr(self, "errands", None), "active", None)
        cur = (ea.get("todo") or [None])[0] if ea else None
        if cur and target is not None and not isinstance(target, (set, frozenset)) and cur.get("room") and \
                tuple(cur["room"]) == tuple(target):
            every = set(every) - {cur["num"]}
        return every

    def _door_have(self) -> set:
        """Keys that count as 'can be fetched' for a locked door: every item when MudPilot fetches keys, else what
        you carry."""
        held = self.held_items() or set()
        return (held | self.every_item()) if (self.cfg.auto_get_items or self.cfg.bash_key_doors) else held

    def hopeless_doors(self, here, route, have=None) -> list:
        """[(room, exit)] on this route: doors nobody in the party can pick or bash and no key for (worlddb)."""
        w, out, cur = self.s.world, [], here
        have = self._door_have() if have is None else have
        for ex in route or ():
            if w.door_hopeless(ex, have):
                out.append((cur, ex))
            cur = ex.to
        return out

    def _ask_doors(self, here, target, route, ask, again):
        """0.8.201 (Dan): a route through a door nobody in the party can open went ahead silently (priced 300, or 60
        for a 1000-picklock door, "when there's no other way"). Now: '<door> — nobody in the party can open it. Try
        anyway?' with No as the default. Yes = today's behaviour (remembered for 3 hours, so re-plans on the way
        don't ask again); No, nobody to ask, or no answer = a wall: plan round it, or no route naming the door.
        again(): the same plan once more (no questions)."""
        w, now = self.s.world, time.time()
        yes = self._door_yes = {k: t for k, t in (getattr(self, "_door_yes", None) or {}).items() if now - t < 3 * 3600}
        w.door_yes = yes                             # (the same yeses for dist_map: errand sources past the door — #19)
        for _ in range(6):
            bad = [(c, ex) for c, ex in self.hopeless_doors(here, route) if id(ex) not in yes]
            if not bad:
                return route
            c, ex = bad[0]
            r = w.room(c)
            name = (f"The {DIR_WORDS.get(ex.dir, ex.dir).lower()} door in {r.name if r else 'a room'} "
                    f"({c[0]}/{c[1]}, {(ex.etype or '').strip()})")
            ok = False
            if ask is not None:
                try:
                    ok = bool(ask(len(route), None, name, "door"))
                except TypeError:                    # an older ask(short, scenic, area)
                    ok = bool(ask(len(route), None, f"{name} (nobody in the party can open it)"))
            if ok:
                yes[id(ex)] = now
                self.log(f"Routing: trying {name} anyway (you said yes)")
                continue
            w.refuse_door(ex)
            self.log(f"Routing: {name} — nobody in the party can open it; going round it"
                     + ("" if ask is not None else " (nobody to ask)"))
            self._door_blocked = (name, tuple(target) if not isinstance(target, (set, frozenset)) else None)
            route = again()
            if route is None:
                self.no_route_msg = f"No route: {name} is in the way and nobody in the party can open it."
                return None
        return route

    def keyed_route(self, here, target, ask=None):
        """'As if you had every key' — and a door nobody can open is asked about first (0.8.201, _ask_doors)."""
        r = self._keyed_route(here, target, ask)
        r = self._ask_doors(here, target, r, ask, lambda: self._keyed_route(here, target, None))
        if r and not isinstance(target, (set, frozenset)):
            # 0.8.226: round the bosses too — this fallback walked Miserable PVE into the Crazed Inquisitor's room
            r = self._boss_free_route(here, target, r, have=set(self.plan_items(target)))
        return r

    def _needed_area(self, here, target, lvl, have, avoid, thru):
        """No way that keeps out of every avoided area: the one area the way really needs (m1315 R2: Webbed Hollow
        15/10025 was "only through Black Wasteland" — there's a 330-step way round it; it's the Webbed Mine that can't
        be avoided — and a Yes walked you through all three). (area name, route through only that one) or None."""
        w = self.s.world
        names = self._prompt_area_names()
        seen, best = [], None
        for ex in thru or ():
            r = w.room(ex.to)
            if ex.to not in avoid or not r:
                continue
            nm = next((n for n in names if n in r.name.lower()), r.name.lower())
            if nm in seen:
                continue
            seen.append(nm)
            rest = frozenset(k for k in avoid if not (w.room(k) and nm in w.room(k).name.lower()))
            alt = w.route(here, target, level=lvl, have=have, avoid=rest)
            if alt is not None and (best is None or len(alt) < len(best[1])):
                best = (r.name, alt)
        return best

    def _keyed_route(self, here, target, ask=None):
        """'As if you had every key' (the doors get picked / bashed, or the keys fetched) — still keeping out of the
        areas you avoid. Sweep, 2026-10-28: 14 Go tos (Crimson Fortress, Rhudaur, the Dark-elf Queen…) went
        straight through Black Wasteland this way. If the only way is through one: ask (unattended: don't go)."""
        w, cfg = self.s.world, self.cfg
        lvl, every = self.route_level(), self.plan_items(target)
        avoid = self.avoid_for(target, here)               # (0.8.201, walk check: a target inside an avoided area)
        if not avoid or here in avoid or (cfg.avoid_mode or "ask").lower() == "allow":
            return w.route(here, target, level=lvl, have=every)
        full = w.route(here, target, level=lvl, have=every, avoid=avoid)
        if full is not None:
            return self._cheapest_way(here, target, full)
        thru = w.route(here, target, level=lvl, have=every)
        if thru is None:
            return None
        area = next((w.room(ex.to).name for ex in thru if ex.to in avoid and w.room(ex.to)), "an avoided area")
        na = self._needed_area(here, target, lvl, every, avoid, thru)
        if na:
            area, thru = na
        now = time.time()
        allowed = getattr(self, "_trip_allow", {})
        if now - allowed.get(area.lower(), 0) < 3 * 3600:
            return thru
        if self._npp_only_ok(area):
            if self.ready("npp_only_said", 60):
                self.log(f"The only way there is through {area} — going (avoided only when there's another way)")
            return thru
        if (cfg.avoid_mode or "ask").lower() == "ask" and ask is not None and ask(len(thru), None, area):
            self._trip_allow = {**allowed, area.lower(): now}
            return thru
        self._trip_deny = {**getattr(self, "_trip_deny", {}), area.lower(): now}
        self._avoid_blocked = (area, tuple(target) if not isinstance(target, (set, frozenset)) else None)
        return None

    def _shortcut_route(self, here, target, lvl, avoid, have, route):
        """A much shorter way opens with an item you could fetch (Seher'Sahham: the king crab claw opens 16/2141 —
        133 rooms instead of 308): fetch it and take the short way, when that beats walking round, detour
        included. The route (the path's needed-items check fetches the item) or the one you had."""
        fetch_ok = self.cfg.auto_get_items and self.cfg.check_needed_items
        if route is None or isinstance(target, (set, frozenset)) or not (fetch_ok or self.cfg.bash_key_doors):
            return route
        no = self.__dict__.setdefault("_shortcut_no", {})
        now = time.time()
        if now - no.get(tuple(target), 0) < 600:
            return route
        w = self.s.world
        keyed = w.route(here, target, level=lvl, have=self.every_item(), avoid=avoid or None)
        if keyed is None or len(keyed) > len(route) - max(30, len(route) // 4):
            no[tuple(target)] = now
            return route
        need = self._route_items(here, keyed, have)
        if not need:
            # 0.8.223 (Dan, m12 #5): only key doors your picklocks / strength (or the party's) open on the short way —
            # take it when it saves 30+ rooms (Silvermere's sewer: 106 rooms round for 10 through 1/1098 W)
            held = set(self.held_items() or ())
            doors = [ex for ex in keyed if ex.kind == "key" and not (w.exit_need(ex) and w.exit_need(ex)[0] in held)]
            if doors and self.cfg.bash_key_doors and all(w.door_beaten(ex, held) is True for ex in doors):
                self.log(f"Go to: picking / bashing {len(doors)} key door{'s' if len(doors) > 1 else ''} on the way "
                         f"({len(keyed)} rooms) beats walking round ({len(route)} rooms)")
                return keyed
            no[tuple(target)] = now
            return route
        if not fetch_ok:
            no[tuple(target)] = now
            return route
        cost = 0
        for n in need:
            src = self.errands.source_for(n, tuple(target))
            if not src or self._risky_source(src):
                no[tuple(target)] = now
                return route
            cost = max(cost, src.get("dist") or 0)
        if cost + 10 >= len(route):
            no[tuple(target)] = now
            return route
        self.log(f"Go to: a shortcut opens with {', '.join(w.item_name(n) for n in sorted(need))} — fetching it "
                 f"(~{cost} rooms, detour included) beats walking round ({len(route)} rooms)")
        return keyed

    def _risky_source(self, src) -> bool:
        """An optional fetch (a shortcut) from a monster that's a boss or would hurt the party badly — walk round
        instead (Dan: fine to get the king crab claw, as long as the crab isn't a risky room to walk into)."""
        if src.get("chain"):
            # (12-21: an NPC trade whose items are fetched first — the glowing key's brooch off the captain of the guard)
            return any(self._risky_source(c) for c in src["chain"] if isinstance(c, dict))
        if src.get("kind") != "monster":
            return False
        w = self.s.world
        nm = re.sub(r"^drop:\s*|\s+[\d.]+%$", "", src.get("what") or "").strip().lower()
        rec = w.monster_names.get(nm)
        if not rec:
            return False
        # (bug hunt 2026-11-29: weighed as a fight somewhere else — fight_estimate reads what you took in the lair
        #  you're standing in, so a hard lair here vetoed every shortcut with that lair's damage, not the crab's)
        est = self._fight_too_strong([rec], here=False)
        if est:                                     # could all but kill you (the crab, ~60%, is fine)
            self.log(f"Go to: skipping the shortcut — the {rec['name']} for it would do ~{est:.0f} damage")
            return True
        return False

    def _fight_too_strong(self, recs, here=True) -> float:
        """0.8.223 (Dan, m349 #5 / m149 N1): '~damage to you' when fighting these could all but kill you (80% of your
        max HP — _risky_source's line), else 0. here=True: monsters in this room (what you've taken here before
        counts, as in danger.fight_estimate); False: somewhere else (an item dropper an errand would go and kill)."""
        hp = self.st.max_hp or 0
        recs = [r for r in (recs or []) if r]
        if not hp or not recs:
            return 0.0
        try:
            if here:
                from .danger import fight_estimate
                est = fight_estimate(self.s.danger, recs)
            else:
                d = self.s.danger
                rounds = math.ceil(sum(int(m.get("hp") or 100) for m in recs) / max(d.my_dpr(recs[0]), 1))
                est = sum(d.mob_dpr(m) for m in recs) * rounds * 0.5 * d.party_factor()
        except Exception:
            return 0.0
        return float(est) if est >= hp * 0.8 else 0.0

    def _too_small(self, here, target):
        """No route on the party's level, but there is one on yours: the level gates in the way and who's too
        low. (message) or None."""
        mine = self.st.level or self.cfg.char_level or None
        low = self.route_level()
        if not mine or not low or low >= mine:
            return None
        if (self.cfg.auto_get_items or self.cfg.bash_key_doors) and self.keyed_route(here, target) is not None:
            # the party CAN get there on its level — through a door that wants a key or a bash (Revolution,
            # 2026-10-30: the Royal Prison, 8/493, through the Black Steel Gate — 'only way is the Negative Power
            # Plane, members aren't big enough' was never true)
            return None
        w = self.s.world
        rt = w.route(here, target, level=mine, have=self.held_items() or set())
        if rt is None:
            return None
        gates = []
        for ex in rt:
            req = getattr(ex, "req", None) or {}
            m = w.LEVEL_RE.search(ex.etype or "")
            need = req.get("level") or (int(m.group(1)) if m else 0)
            if need and need > low:
                rr = w.room(ex.to)
                gates.append((need, rr.name if rr else f"{ex.to[0]}/{ex.to[1]}"))
        if not gates:
            return None
        need, area = max(gates)
        lv = self.s.partysync.levels()
        small = ", ".join(f"{n} (level {v})" for n, v in sorted(lv.items(), key=lambda x: x[1]) if v < need)
        return (f"the only way is through {area}, which needs level {need}+ — members of the party aren't big "
                f"enough: {small}")

    def plan_route(self, here, target, ask=None):
        def once(ask_):
            r_ = self._boss_free_route(here, target, self._cheapest_way(here, target, self._fewer_jumps(
                here, target, self._dry_route(here, target, self._plan_route(here, target, ask_)))))
            return self._party_carry_way(here, target, r_)
        r = self._ask_doors(here, target, once(ask), ask, lambda: once(None))   # (0.8.201: doors nobody can open)
        if not isinstance(target, (set, frozenset)):
            self._danger_note(r, target)
        return r

    def _carry_short(self, route) -> list:
        """The items on this route every walker needs their own of that not every follower is known to carry."""
        w = self.s.world
        c = w.char or {}
        ph = c.get("party_have")
        if not route or not c.get("party") or ph is None:
            return []
        out = []
        for ex in route:
            items = getattr(ex, "item_cast", None)
            if items and not (set(items) & set(ph)):
                out += sorted(items)[:1]
            elif ex.kind == "item":
                need = w.exit_need(ex)
                if need and not need[1] and need[0] not in ph:
                    out.append(need[0])
        return out

    def _party_carry_way(self, here, target, route):
        """0.8.190 (Dan, idol for each follower): the way takes the idol teleport (or another exit each walker needs
        their own item for) and not every follower is known to carry one — another way when there is one, even one
        that needs keys fetched or doors picked (the Lost City has no other way in with what you carry). None found:
        the way you had (the party's '@have' round sorts it out)."""
        short = self._carry_short(route)
        if not short or isinstance(target, (set, frozenset)):
            return route
        w = self.s.world
        w.party_strict_only = True
        try:
            avoid = frozenset() if (self.cfg.avoid_mode or "ask").lower() == "allow" else frozenset(self.avoid_set())
            avoid = (avoid | self._dry_keep(target)) or None
            alt = w.route(here, target, level=self.route_level(), have=set(self.every_item()), avoid=avoid)
        finally:
            w.party_strict_only = False
        if alt is None or self._carry_short(alt):
            return route
        # (12-14 Omni wipe: Miner's Guild → Quaggoths, 101 rooms with a mine pass; "not everyone is known to carry" it
        #  swapped in 835 rooms through 30 worm lairs, and the red worms in the Cracked Tunnel killed the party there —
        #  the third time. Not knowing is no reason to take a deadlier way: the '@have' round on the short way checks
        #  and fetches the item; the long way is only for when it's no more dangerous)
        def _bad(rt):
            n = 0
            for ex in rt or ():
                try:
                    n += bool(self.danger_room(tuple(ex.to)))
                except Exception:
                    pass
            return n
        b_alt, b_rt = _bad(alt), _bad(route)
        if b_alt > b_rt:
            if self.ready("party_carry_note", 60):
                self.log(f"Go to: not everyone is known to carry {', '.join(w.item_name(n) for n in short)}, but the way "
                         f"without it ({len(alt)} rooms) goes through {b_alt} dangerous lair(s) — keeping the "
                         f"{len(route)}-room way; the party's @have check sorts out the item")
            return route
        if self.ready("party_carry_note", 60):
            self.log(f"Go to: not everyone is known to carry {', '.join(w.item_name(n) for n in short)} — the way "
                     f"without it ({len(alt)} rooms, not {len(route)})")
        return alt

    def lair_danger(self, room, mix=False):
        """(expected damage to you from this lair's full spawn, max, worst monster) — the worst monster it can spawn,
        as many as it holds, at your AC/DR and kill speed, your share once the party soaks some (danger.py). What's
        really happened there (lair clock) wins when known."""
        w, d = self.s.world, self.s.danger
        r = w.room(room)
        m = re.match(r"\(Max (\d+)\):\s*([\d,]+)", (r.lair if r else "") or "")
        if not m:
            return 0.0, 0, None
        recs = [w.monsters.get(int(x)) for x in m.group(2).split(",") if x.strip().isdigit()]
        recs = [x for x in recs if x and x.get("in_game", 1)]
        # (Dan, 12-12: Preview route flagged amazon shamans — neutral, no danger unless provoked. Only what we'd
        #  attack, or what's been seen attacking unprovoked, can hurt us passing through)
        recs = [x for x in recs if self._lair_fights(x)]
        if not recs:
            return 0.0, 0, None
        n = int(m.group(1))
        try:
            obs = d.observed(room)
        except Exception:
            obs = None
        worst = max(recs, key=d.mob_dpr)
        if obs is not None:                          # what you took on a bad visit — a healer's heals go further
            return obs * 1.2 * d.healed(), n, worst
        # (Dan, 12-15: "None of those lairs are dangerous for tommy" — Huge Cave 1/1753 spawns 10 kinds; it counted a
        #  full room of the hardest hitter, 4 orc fanatics, ~156% of a L18's HP. mix=True (the route warning, Preview
        #  route): a likely spawn — one of the worst one there, the rest the average of what can spawn; a lair with
        #  one deadly kind among weak ones still counts that one in full. Routing keeps the all-worst guard rail)
        if mix:
            dprs = [d.mob_dpr(x) for x in recs]
            avg_dpr = sum(dprs) / len(dprs)
            avg_hp = sum(int(x.get("hp") or 100) for x in recs) / len(recs)
            dpr = d.mob_dpr(worst) + (n - 1) * avg_dpr
            hp = int(worst.get("hp") or 100) + (n - 1) * avg_hp
        else:
            dpr = d.mob_dpr(worst) * n
            hp = int(worst.get("hp") or 100) * n
        try:                                         # the party kills it together (party sync: their best spell)
            team = sum(int(i.get("dmg") or 0) for i in self.s.partysync.info().values())
        except Exception:
            team = 0
        rounds = math.ceil(hp / max(d.my_dpr(worst) + team, 1))
        return dpr * rounds * 0.5 * d.party_factor(), n, worst

    RISKY_PCT = 35          # Preview route: a lair expected to take this much of your max HP is 'Risky'

    def _lair_fights(self, rec) -> bool:
        """A lair monster that would end up in a fight walking through: one we'd attack, or one that attacks on sight."""
        try:
            if self.is_aggressive(rec):
                return True
            # (Dan, 12-17: "these are all non hostiles... Unless the character is evil these are not dangerous lairs" —
            #  Sheriff Lionheart / guardsmen counted for a priest with 'Also attack good monsters' ticked. Walking
            #  past, a good monster only fights an evil character)
            if int(rec.get("align") or 0) in self.GOOD_ALIGNS and \
                    (not self._party_evil() or getattr(self, "_good_refused", False)):
                return False
            return bool(self.hostile(rec))
        except Exception:
            return True

    EVIL_ALIGNS = ("outlaw", "criminal", "villain", "fiend")

    def _me_evil(self) -> bool:
        """Your own alignment ('who', or Settings) is Outlaw or worse — town guards and the like go for you."""
        a = (getattr(self.st, "alignment", "") or getattr(self.cfg, "char_alignment", "") or "").lower()
        return any(x in a for x in self.EVIL_ALIGNS)

    def _party_evil(self) -> bool:
        """You or anyone in the party you lead is Outlaw or worse (Game Data → Players, from 'who')."""
        if self._me_evil():
            return True
        aligns = ((self.s.world.char or {}).get("party_aligns") or []) if self.st.party else []
        return any(x in (a or "").lower() for a in aligns for x in self.EVIL_ALIGNS)

    ABIL_RACE_STEALTH, ABIL_CLASS_STEALTH = 102, 103

    def _stealth_kind(self, table, name):
        """True / False: the MME class or race (by name) gives stealth; None when the name isn't known."""
        nm = (name or "").replace("-", " ").strip().lower()
        if not nm:
            return None
        want = self.ABIL_RACE_STEALTH if table == "races" else self.ABIL_CLASS_STEALTH
        for r in (getattr(self.s.world, table, None) or {}).values():
            if (r.get("Name") or "").replace("-", " ").strip().lower() == nm:
                return any(int(r.get(f"Abil-{i}") or 0) == want for i in range(20))
        return None

    def self_non_sneaker(self) -> bool:
        """(Dan, 12-23: Tank — a Half-Ogre Warrior, Stealth 0 for ever — had Sneak by on his button: an old 'st' read
        once said 33 and known_stealth only goes up.) True when your own class and race both lack stealth."""
        st, cfg = self.st, self.cfg
        cls_ = getattr(st, "char_class", "") or getattr(cfg, "char_class", "")
        race = getattr(st, "race", "") or getattr(cfg, "char_race", "")
        return self._stealth_kind("classes", cls_) is False and self._stealth_kind("races", race) is False

    def party_non_sneaker(self):
        """Dan, 12-23: "if theres 1 person in the party a race and class that doesn't have any stealth combat should
        just go straight to off and skip sneakby". A member (not you) whose class and race both lack stealth (MME
        ClassStealth / RaceStealth), from Game Data → Players or their MudPilot's 'cls': their name, else None.
        Unknown class or race counts as able to sneak."""
        st = self.st
        me = (self.cfg.my_name or "").split(" ")[0].lower()
        if not st.party:
            return None
        try:
            synced = self.s.partysync.info()
        except Exception:
            synced = {}
        players = getattr(self.s, "players", None)
        for n in st.party:
            if n.lower() == me:
                continue
            p = (players.get(n, create=False) if players is not None else None) or {}
            sy_ = next((v for k, v in synced.items() if k.lower() == n.lower()), {}) or {}
            cls_ = p.get("class") or sy_.get("cls") or ""
            race_ = p.get("race") or sy_.get("race") or ""
            c_ok, r_ok = self._stealth_kind("classes", cls_), self._stealth_kind("races", race_)
            if c_ok is False and r_ok is False:
                return n
        return None

    TOWN_WORDS = ("street", "intersection of", "corner of", "town square", "park", "plaza", "town gates", "alley")

    def _town_rooms(self) -> frozenset:
        """Silvermere's streets, squares and alleys: everything joined to Town Square by town-street rooms on map 1
        (not the slums or the sewers). Worked out once per map."""
        w = self.s.world
        tr = getattr(w, "_town_rooms", None)
        if tr is not None:
            return tr
        start = next((k for k, v in w.rooms.items() if k[0] == 1 and v.name == "Town Square"), None)
        out = set()
        if start:
            def town(k):
                n = (w.rooms[k].name or "").lower()
                return k[0] == 1 and "slum" not in n and "sewer" not in n and any(x in n for x in self.TOWN_WORDS)
            out.add(start)
            todo = [start]
            while todo:
                k = todo.pop()
                for e in w.rooms[k].exits.values():
                    t = tuple(e.to) if e.to else None
                    if t and t in w.rooms and t not in out and e.kind == "normal" and town(t):
                        out.add(t)
                        todo.append(t)
        w._town_rooms = frozenset(out)
        return w._town_rooms

    def room_risk(self, room, hp=None):
        """(% of your max HP this room's lair is expected to take, how many, the worst monster's name) for Preview
        route (Dan, 2026-12-07: "risky rooms based on level/hitpoints") — lair_danger, the same estimate the routing
        uses (your HP, AC/DR, kill speed, the party). None when it's under RISKY_PCT or can't be judged yet."""
        st = self.st
        hp = hp or st.max_hp or self._weakest_hp() or 0
        known = st.known_spells or self.cfg.attack_spells or st.char_class or self.cfg.char_class
        if not hp or not known:
            return None
        try:
            est, n, worst = self.lair_danger(tuple(room), mix=True)
        except Exception:
            return None
        pct = int(round(100 * est / hp)) if est else 0
        if pct < self.RISKY_PCT or not worst:
            return None
        return pct, n, worst.get("name") or "?"

    def danger_room(self, room) -> bool:
        """A lair that would maul you — kept out of routes when there's another way (worlddb.route)."""
        st = self.st
        now = time.time()
        kc = getattr(self, "_danger_key", None)
        if kc is None or now - kc[0] > 2:
            # the key (you, the party's weakest) once every 2 s, not per exit looked at: a Go to asks this
            # millions of times (Revolution, 2026-10-30: 8 million party look-ups, the window stuck for minutes)
            # (bug hunt 12-20, danger_flee: and the setting itself, and whether your side of the fight can be judged
            #  yet — changing route_danger_pct changed nothing until your HP/AC/party did; nor did the spells arriving)
            known_ = bool(st.known_spells or self.cfg.attack_spells or st.char_class or self.cfg.char_class)
            kc = self._danger_key = (now, (st.level, st.max_hp, st.ac, st.dr, len(st.party or {}), self._weakest_hp(),
                                           self._light_power(), bool(getattr(self, "_dark_ok", False)),
                                           int(getattr(self.cfg, "route_danger_pct", 60) or 0), known_,
                                           self._party_evil()))
            self.s.world.danger_key = kc[1]          # (remembered routes are per this, too)
        key = kc[1]
        c = getattr(self, "_danger_cache", None)
        if c is None or c[0] != key:
            c = self._danger_cache = (key, {})
        hit = c[1].get(room)
        if hit is None:
            # the damage is to you, so it's your HP it's measured on (Dan, 2026-11-03: Buddy's own 233 at the Dirt
            # Path against Evolution's 267 flagged a lair 'Revo eats up'); the party's in the damage already
            hp = st.max_hp or self._weakest_hp() or 0
            pct = int(getattr(self.cfg, "route_danger_pct", 60) or 0)
            known = st.known_spells or self.cfg.attack_spells or st.char_class or self.cfg.char_class
            if not hp or not pct or not known:
                hit = False                          # can't judge your side of the fight yet: don't block anything
            else:
                try:
                    est, _n, _w = self.lair_danger(room)
                except Exception:
                    est = 0.0
                lair_ = est >= hp * pct / 100
                hit = lair_ or self.dark_blind(room)
                if hit and not lair_:
                    c[1][("dark", room)] = True      # (dark only: not a lair — danger_dark)
            c[1][room] = hit
        return hit

    def danger_dark(self, room) -> bool:
        """danger_room said yes only because the room is dark and we can't see in it — not a monster lair: it doesn't
        buy the route a longer detour (worlddb._danger_lairs; 12-22: seven dark sewer rooms let an evil party's Go to
        go 91 rooms round)."""
        c = getattr(self, "_danger_cache", None)
        return bool(c and c[1].get(("dark", room)))

    def _light_power(self) -> int:
        try:
            return int(self.lights.best_strength())
        except Exception:
            return 0

    def dark_blind(self, room) -> bool:
        """Dan, 12-17 (Buddy through Gnaj's pitch-black tunnels with no light, mobbed): a lair whose monsters would
        fight us, in a room too dark to see in, that a light would fix — and we've no light to use. Kept out of
        routes like a dangerous lair. Not rooms no light helps (pyramid level 2, -999: "you can almost never see in
        there") — they're walked as before."""
        lt = getattr(self, "lights", None)
        if lt is None or getattr(self, "_dark_ok", False):
            return False                             # (Best spots: a lantern fixes it — not a reason to hide a spot)
        try:
            need = lt.need(room)
            if need <= 0 or need > lt.max_strength() or self._light_power() >= need:
                return False
        except Exception:
            return False
        w = self.s.world
        r = w.room(room)
        m = re.match(r"\(Max (\d+)\):\s*([\d,]+)", (r.lair if r else "") or "")
        if not m:
            return False
        recs = [w.monsters.get(int(x)) for x in m.group(2).split(",") if x.strip().isdigit()]
        return any(x and x.get("in_game", 1) and self._lair_fights(x) for x in recs)

    def _weakest_hp(self, read_only=False) -> int:
        """The smallest max HP in the party — yours, or a member's MudPilot told us (party sync 'me'). read_only: yours
        only once 'st' gave the real one (before that it's the highest prompt HP seen — after a hurt login, 60 of 130,
        and the HP wall refused traps "your whole max HP (60)": m349 #4)."""
        hps = [self.st.max_hp or 0] if (not read_only or getattr(self.st, "max_hp_read", True)) else []
        try:
            hps += [int(i.get("hp") or 0) for i in self.s.partysync.info().values()]
        except Exception:
            pass
        hps = [h for h in hps if h > 0]
        return min(hps) if hps else 0

    def _weakest_name(self, read_only=False):
        """Whose max HP _weakest_hp is — a member's name, or None when it's yours (a refusal says "Buddy's whole max
        HP", not "your whole max HP", when it's his: partyA D4)."""
        low = self._weakest_hp(read_only)
        mine = (self.st.max_hp or 0) if (not read_only or getattr(self.st, "max_hp_read", True)) else 0
        if not low or (mine and mine <= low):
            return None
        me = (self.cfg.my_name or "").lower()
        try:
            info = self.s.partysync.info()
        except Exception:
            return None
        return next((n for n, i in info.items() if n.lower() != me and int(i.get("hp") or 0) == low), None)

    def _danger_note(self, route, target):
        """Say so when the only way still goes through a lair that would maul you."""
        if not route or not getattr(self.s.world, "danger_fn", None) or getattr(self, "_quiet_plan", False):
            return
        bad = [ex.to for ex in route if ex.to != tuple(target) and self.danger_room(ex.to)]
        if bad and self.ready("danger_note", 120):
            w = self.s.world
            dark = [x for x in bad if self.dark_blind(x)]
            if len(dark) == len(bad):
                self.log(f"Go to: careful — the only way goes through {len(dark)} dark lair(s) you have no light for, "
                         f"e.g. {w.room(dark[0]).name} {dark[0][0]}/{dark[0][1]} — monsters you can't see follow you "
                         f"(a lantern, a light spell or +light gear fixes it)")
                return
            bad = [x for x in bad if x not in dark] or bad
            est, n, worst = self.lair_danger(bad[0])
            self.log(f"Go to: careful — this way goes through {len(bad)} dangerous lair(s), e.g. "
                     f"{w.room(bad[0]).name} {bad[0][0]}/{bad[0][1]} (up to {n} {worst['name'] if worst else '?'}, "
                     f"~{est:.0f} damage to you)")

    def _item_cost(self, n, target):
        """Rooms-equivalent of getting item #n on the way to target: the detour (source_for's dist: here → where
        it comes from → target), plus the extra kills a rare drop takes (~25 rooms a kill — a 10% black star key
        is ~10 cultists). None = can't be had."""
        if self._member_has(n):
            # (Dan, 12-21: "use a party member's key") — the errand's '@have' round gets it handed over: no detour
            return 0.0
        src = self.errands.source_for(n, tuple(target))
        if not src:
            return None
        extra = 0.0
        if src["kind"] in ("monster", "farm"):
            # (a farm's 'what' has no drop % — since 0.8.227.10 a 10% key farmed round its lairs cost only the walk)
            m = re.search(r"([\d.]+)%", src.get("drop") or src.get("what") or "")
            pct = float(m.group(1)) if m else 100.0
            # path_loops 2026-11-29: ~25 rooms a kill (was 20). 1/2738 → 7/1174 farmed Dark Cavern cultists for the
            # 10% black star key: 268 + 180 against the sure 275-room way — barely (Dan, 2026-10-28: a sure way beats
            # a 10% cultist drop); now 268 + 225. But at the Black House door itself (1/1224 E) the key — 1 room +
            # 225 — still beats the 282-room way round (Dan: ask the party, else get one); a flat 300-room floor
            # for rare drops flipped that, so there's none
            extra = (100.0 / max(pct, 1.0) - 1) * self.KILL_ROOMS
            farm = self._farm_extra(src, pct)
            if farm is not None:
                extra = min(extra, farm)
        return float(src.get("dist") or 0) + extra

    KILL_ROOMS = 25           # a kill (fight, loot, on to the next lair) ≈ this many rooms of walking
    FARM_FIGHT_ROOMS = 1      # a farmed kill of an easy dropper: the fight (it's exp, not lost time) ≈ this many rooms
    FARM_LAP_MIN = 20         # a farm lap counts as at least this many rooms (time for its lairs to refill)

    def _farm_extra(self, src, pct):
        """Rooms-equivalent of the kills a farm round a dropper's lairs takes beyond the walk there (Dan, 12-21:
        "it's easy to get a black star key, it just needs to kill a few cultists"): the laps the drop % needs — the
        lairs' Max monsters a lap — times the lap's walk, plus a room a kill. The Slum's four cultist lairs (5
        cultists, a 29-room lap) for the 7% black star key: ~2.9 laps ≈ 97 rooms, not 25 a kill (332). None when the
        source isn't a farm round 2+ lairs or its lairs can't be read."""
        rooms = [tuple(r) for r in (src.get("rooms") or [])]
        mon = src.get("mon") or {}
        if src.get("kind") != "farm" or len(rooms) < 2 or not mon:
            return None
        w = self.s.world
        num = mon.get("num") or mon.get("id")
        per_lap = 0
        for k in rooms:
            r = w.room(k)
            m = re.match(r"\(Max (\d+)\):\s*([\d,]+)", (r.lair if r else "") or "")
            if not m:
                continue
            ids = [int(x) for x in m.group(2).split(",") if x.strip().isdigit()]
            if num is not None and int(num) not in ids:
                continue
            # (a lair shared with other monsters: its Max is split between them)
            per_lap += int(m.group(1)) / max(1, len(ids))
        if per_lap <= 0:
            return None
        lvl = self.route_level()
        memo = self.__dict__.setdefault("_farm_lap_memo", {})
        mk = (tuple(rooms), lvl)
        lap = memo.get(mk)
        if lap is None:                              # (the lap's walk: worked out once per tour — way_cost asks often)
            lap = 0
            for a, b in zip(rooms, rooms[1:] + rooms[:1]):
                try:
                    d = w.dist_map(a, level=lvl, have=set(self.held_items() or set()), max_dist=200)
                except Exception:
                    d = {}
                if b not in (d or {}):
                    lap = -1
                    break
                lap += d[b]
            if len(memo) > 200:
                memo.clear()
            memo[mk] = lap
        if lap < 0:
            return None
        kills = 100.0 / max(pct, 1.0)
        return kills / per_lap * max(lap, self.FARM_LAP_MIN) + kills * self.FARM_FIGHT_ROOMS

    def _member_has(self, n) -> bool:
        """A party member is known to carry item #n: their MudPilot's kit (party sync) or a recent '@have' yes."""
        me = (self.cfg.my_name or "").lower()
        members = [m for m in (self.st.party or {}) if m.lower() != me]
        if not members:
            return False
        try:
            info = {k.lower(): v for k, v in self.s.partysync.info().items()}
        except Exception:
            info = {}
        known = getattr(getattr(self, "errands", None), "known_have", {}) or {}
        now = time.time()
        for m in members:
            kit = info.get(m.lower(), {}).get("kit")
            if isinstance(kit, (list, tuple, set, frozenset)) and n in kit:
                return True
            yes = known.get((m.lower(), n))
            if yes and yes[0] and now - yes[1] < 3600:
                return True
        return False

    def way_cost(self, here, route, target, have) -> float:
        """What a way really costs: its length, or what fetching its items takes if that's more, plus ~100 rooms
        a chance jump for a party."""
        if not route:
            return float("inf")
        cost = float(len(route))
        for n in self._route_items(here, route, have):
            c = self._item_cost(n, target)
            if c is None:
                return float("inf")
            cost = max(cost, c)
        if (self.s.world.char or {}).get("party"):
            cost += self.JUMP_COST * self._jumps(route, target)
        # (Dan, 12-11: "mudpilot trying to take a huge detour rather than farm a black star key to go through black
        #  house... I'd prefer it just farm a key" — the 276-room way round went through 27 dangerous lairs, the
        #  key's way through 1. A lair that would maul you weighs as DANGER_ROOMS rooms of walking)
        if getattr(self.s.world, "danger_fn", None):
            try:
                cost += self.DANGER_ROOMS * sum(1 for ex in route if ex.to != tuple(target) and
                                                self.danger_room(ex.to))
            except Exception:
                pass
        return cost

    DANGER_ROOMS = 15

    def _cheapest_way(self, here, target, route):
        """The way that's cheapest once getting its items is counted (Dan, 2026-10-28: the flaming mammoths are
        reached through Khazarad's mines with a mine pass bought next door — not the Black House door, whose key
        is a 10% cultist drop). Ways tried: this one, 'as if you had every item', then the same without the
        dearest item each time. The choice holds for 10 minutes per target (the pilot re-plans every tick)."""
        w, cfg = self.s.world, self.cfg
        if not route or isinstance(target, (set, frozenset)) or not (cfg_auto_get(cfg) and cfg.check_needed_items):
            return route
        have = self.held_items() or set()
        if not self._route_items(here, route, have) and not ((w.char or {}).get("party") and self._jumps(route, target)):
            return route                            # needs nothing and no jumps: nothing to weigh
        tk = tuple(target)
        memo = self.__dict__.setdefault("_way_memo", {})
        hit = memo.get(tk)
        lvl, avoid = self.route_level(), (frozenset(self.avoid_set()) | self._dry_keep(target)) or None
        # (errands_sim 2026-12-01: only while still on the way it chose — after an errand's detour (the rope at the
        #  Musty Store, 8/486) the old choice re-routed from there went through the Dark Tower's glowing-key door:
        #  "Not walking …: you need glowing key". Off it: weigh the ways again from here)
        if hit and time.time() - hit[0] < 600 and (len(hit) < 3 or tuple(here) in hit[2]):
            if hit[1] is None:
                return route
            alt = w.route(here, target, level=lvl, have=set(hit[1]) | have, avoid=avoid)
            return alt or route
        best, best_cost, best_have = route, self.way_cost(here, route, target, have), None
        pool = set(self.every_item())
        for _ in range(3):
            alt = w.route(here, target, level=lvl, have=pool, avoid=avoid)
            if not alt:
                break
            c = self.way_cost(here, alt, target, have)
            if c < best_cost * 0.98:
                best, best_cost, best_have = alt, c, frozenset(pool)
            need = self._route_items(here, alt, have)
            if not need:
                break
            costs = {n: (self._item_cost(n, target) or float("inf")) for n in need}
            pool.discard(max(costs, key=costs.get))   # the dearest item: what's the way without it?
        memo[tk] = (time.time(), best_have, frozenset([tuple(here)] + [tuple(ex.to) for ex in best]))
        if best is not route:
            need = self._route_items(here, best, have)
            self.log(f"Go to: the cheapest way counts what it needs — {len(best)} rooms"
                     + (f", getting {', '.join(w.item_name(n) for n in sorted(need))}" if need else "")
                     + f" (the other way: {len(route)} rooms"
                     + (f", needing {', '.join(w.item_name(n) for n in sorted(self._route_items(here, route, have)))}"
                        if self._route_items(here, route, have) else "") + ")")
        return best

    @staticmethod
    def _jumps(route, target) -> int:
        return sum(1 for ex in route or [] if "(Chance)" in (ex.etype or "") and ex.to != tuple(target))

    JUMP_COST = 100           # a chance jump counts as this many extra rooms for a party

    def _fewer_jumps(self, here, target, route):
        """A party and the way goes over chance jumps (the Building Rooftops: 'jump north' split Revolution off):
        weigh each jump as ~100 extra rooms against the ways a key opens (the Black House door), and take the
        cheapest — the key gets fetched (or the party asked for it). The Old Mine's own 'jump east' is on most
        ways in, so one jump isn't ruled out, four on the rooftops are."""
        w, cfg = self.s.world, self.cfg
        if not route or isinstance(target, (set, frozenset)) or not self._jumps(route, target):
            return route
        if not (w.char or {}).get("party"):
            # (Dan, 12-23: Tank, solo, took the slavers' rooftops to Crimson Fortress — 4 chance jumps — missed one
            #  and fell onto a Slum Street he couldn't place.) Alone, a jump is weighed the same: the way round
            #  wins unless it's far longer
            ch = w.char
            try:
                w.char = {**(ch or {}), "party": True}                                   # (jumps kept off)
                safe = w.route(here, target, level=self.route_level(), avoid=(frozenset(self.avoid_set()) or None))
            except Exception:
                safe = None
            finally:
                w.char = ch
            if safe and len(safe) + self.JUMP_COST * self._jumps(safe, target) \
                    < len(route) + self.JUMP_COST * self._jumps(route, target):
                if self.ready("chance_note", 60):
                    self.log(f"Go to: the short way has {self._jumps(route, target)} chance jump(s) — a missed jump "
                             f"drops you somewhere else; going round instead ({len(safe)} rooms, not {len(route)})")
                return safe
            return route
        if not cfg_auto_get(cfg):
            return route
        lvl, every = self.route_level(), self.every_item()
        avoid = (frozenset(self.avoid_set()) | self._dry_keep(target)) or None
        options = [route, w.route(here, target, level=lvl, have=every, avoid=avoid)]     # (jumps kept off)
        ch = w.char
        try:
            w.char = {**ch, "party": False}                                             # (jumps allowed)
            options.append(w.route(here, target, level=lvl, have=every, avoid=avoid))
        finally:
            w.char = ch
        best = min((r for r in options if r), key=lambda r: len(r) + self.JUMP_COST * self._jumps(r, target))
        if best is not route:
            if self.ready("chance_note", 60):
                self.log(f"Go to: the open way has {self._jumps(route, target)} chance jump(s) that can split the "
                         f"party — taking a way a key or item opens instead ({len(best)} rooms, "
                         f"{self._jumps(best, target)} jump(s)), fetching what it needs")
            return best
        return route
        keyed = w.route(here, target, level=self.route_level(), have=self.every_item(),
                        avoid=self.avoid_set() or None)
        if keyed and self._jumps(keyed, target) < self._jumps(route, target):
            if self.ready("chance_note", 60):
                self.log("Go to: the open way has chance jumps that split the party — taking the way a key opens "
                         "instead (fetching the key if nobody has one)")
            return keyed
        return route

    def _needy_rooms(self, start, route, have) -> set:
        """Rooms on this route you can't walk without an item you don't have (river/sea without a raft)."""
        w, out, prev = self.s.world, set(), start
        for ex in route:
            try:
                sets = w.carry_needs([(prev, ex)])
            except Exception:
                sets = []
            if any(not (st_ & have) for st_ in sets):
                out.add(ex.to)
            prev = ex.to
        return out

    def _boss_free_route(self, here, target, route, have=None):
        """0.8.183 (Dan, 2026-11-12): a Go to to Tidepool went through Captain Flintlock's room and stopped there
        ('stop before a boss room'). When there's another way about as short (up to a quarter longer), take it;
        the stop only happens when there isn't.
        0.8.226 (Dan: "wall it off"): a boss you'd stop before is a wall — any way round, however long (Miserable PVE's
        Go to the Great Pyramid went through the Crazed Inquisitor's Command Room, the Khazarad way being 160 rooms
        longer). Only when there's no way round at all does the walk go up to it and stop, as before. A boss you'd
        just fight (easy, unticked) keeps the 'about as short' rule. have: the items to plan with (the every-key
        fallback's)."""
        if not route or not (self.cfg.stop_before_boss or getattr(self.cfg, "boss_route_round", True)):
            return route
        goals = target if isinstance(target, (set, frozenset)) else {tuple(target)}
        want = self._goal_bosses(goals)
        bossy = {ex.to for ex in route if ex.to not in goals and self._boss_avoids(ex.to, want)}
        if not bossy:
            return route
        w = self.s.world
        lvl = self.route_level()
        have = set(have) if have is not None else (self.held_items() or set())
        area = self._boss_area(bossy, goals)
        if tuple(here) in area:
            # 0.8.227.3 (Dan: PvP Miserable, restarted outside Shadow Lord at 14/8389 Farnholme): the whole of
            # Farnholme walled off, there was no way out of it but through him. Already inside: only his room's a wall
            area = set(bossy)
        avoid = set(self.avoid_set()) | area | self._dry_keep(target)
        # never round a boss by water you'd need a raft for when this way is dry (Dan, 2026-11-16: Stonecaps →
        # Rodolfo is dry over the Dale Road; round Shadow Lord took the River Lorian and sent Miserable 202 rooms
        # for a wooden skiff). Same carry rule as the dry way: a party is planned as carrying none.
        me = (self.cfg.my_name or "").lower()
        carry = set() if any(n.lower() != me for n in (self.st.party or {})) else have
        if carry is not have:
            # 0.8.227.2 (Dan: PvP Miserable stopped before Shadow Lord on a Go to Kingsport): the way round him took
            # more river, and with everyone carrying none it was thrown out — the walk went up to his room and
            # stopped. Rafts you hold that every follower is known to carry too (party sync kit, '@have') count
            try:
                carry = set(have) & set(self.party_carry())
            except Exception:
                carry = set()
        wet0 = self._needy_rooms(here, route, carry) if self.cfg.check_needed_items else set()
        fallback = None
        held_ = set(self.held_items() or ())
        for _ in range(10):
            alt = w.route(here, target, level=lvl, have=have, avoid=frozenset(avoid))
            if alt is not None and have - held_:
                # (2026-12-06 hunt: planned with every item, the way round the dark-elf archmage used the amber talisman,
                #  which nothing gives — "Not walking 'Go to 8/461': … can't fetch amber talisman". Without those)
                was = self._route_items(here, route, held_)
                gone = {n for n in self._route_items(here, alt, held_) - was if not self.errands.source_for(n)}
                if gone:
                    have -= gone
                    continue
            wall = any(self._boss_stops(k, want=want) for k in bossy)       # (a stop-for boss: any length goes)
            if alt is None and wall and fallback is not None:
                # 2026-11-29 bug hunt (Go to Lud's Smithy, 11-28: 78 steps through the Bloody Executioner, stopped at
                # 17/594; round him is 88, past the midnight unicorn): no way round every boss, but there is one round
                # the ones you'd stop before — take it rather than walking up to the wall
                if self.ready("boss_route_note", 30):
                    names = ", ".join(sorted({b["name"] for k in bossy for b in self._boss_stops(k, want=want)}))
                    self.log(f"Going round {names}'s room ({len(fallback)} steps, past a boss you'd just fight)")
                return fallback
            if alt is None or (not wall and len(alt) > len(route) + max(20, len(route) // 4)):
                # no way round that's about as short: stop before it, as before (the boss may be what you're
                # there for: the king crab's claw opens Seher'Sahham's shortcut — 226 rooms, not 324)
                return route
            if self.cfg.check_needed_items:
                wet = self._needy_rooms(here, alt, carry) - wet0
                if wet:
                    avoid |= wet
                    continue
            more = {ex.to for ex in alt if ex.to not in goals and self._boss_avoids(ex.to, want)}
            if more and wall and fallback is None and not any(self._boss_stops(k, want=want) for k in more):
                fallback = alt                        # round every boss you'd stop before (only easy ones on it)
            if not more:
                names = ", ".join(sorted({b["name"] for k in bossy for b in self._boss_avoids(k, want)}))
                if self.ready("boss_route_note", 30):
                    extra = len(alt) - len(route)
                    self.log(f"Going round {names}'s room (" + (f"{extra} more room{'s' if extra != 1 else ''}"
                             if extra > 0 else "no longer") + f", {len(alt)} steps)")
                return alt
            bossy |= more
            a2 = self._boss_area(more, goals)
            avoid |= set(more) if tuple(here) in a2 else a2
        return route

    def _boss_area(self, rooms, goals) -> set:
        """The boss rooms and the rest of their area (same name, same map), unless you're going there: round
        Flintlock means off the Pirate Galleon, not rowing out and walking round him on deck (Dan, 2026-11-12:
        "the south entrance into tidepool is the proper path")."""
        w = self.s.world
        out = set(rooms)
        goal_areas = {(g[0], (w.room(g).name if w.room(g) else "").split(",")[0]) for g in goals}
        for k in rooms:
            r = w.room(k)
            area = (k[0], (r.name if r else "").split(",")[0])
            if not area[1] or area in goal_areas:
                continue
            idx = self.__dict__.setdefault("_area_idx", {})
            if area not in idx:
                idx[area] = {kk for kk, rr in w.rooms.items() if kk[0] == area[0] and rr.name.split(",")[0] == area[1]}
            if len(idx[area]) <= 80:                # a ship or a lair, not a whole town that shares a name
                out |= idx[area]
        return out

    def _boss_avoids(self, dest, want=()) -> list:
        """0.8.185 (Dan, 2026-11-12): "No reason i should try to afk kill shadow master as i walk from bank to
        abandoned inn when it might be 1 room farther". Routes go round any boss you aren't hunting, not only the
        ones you'd stop before (a level-55 Mage rates Shadow Master easy — no stop — and walked into him)."""
        if getattr(self.cfg, "boss_route_round", True):
            return self._boss_stops(dest, easy_too=True, want=want)
        return self._boss_stops(dest, want=want)

    def _goal_bosses(self, goals) -> set:
        """2026-11-29 bug hunt: the bosses that live where you're going are the ones you're going for. A boss with a
        row of rooms (the Bloody Executioner, 17/591-594): Go to 'Bloody Executioner-17 591' stopped before him at
        17/594 (party Miserable, 11-27); planning would wall 592-594 off (~100 steps round to reach 591, not 22)."""
        try:
            byr = self.s.world.bosses_by_room()
            return {b["num"] for g in goals or () if g for b in byr.get(tuple(g)) or []}
        except Exception:
            return set()

    def _boss_stops(self, dest, easy_too=False, want=()) -> list:
        """The bosses in this room you'd stop before (the same rules as _boss_ahead, nothing said or held).
        easy_too: ones you'd fight without stopping too (anything not hunted, unticked or friendly).
        want: boss numbers you're going for (_goal_bosses) — never a stop or a wall."""
        cfg = self.cfg
        if not (cfg.stop_before_boss or easy_too) or not dest or getattr(self, "_boss_ok", None) == dest:
            return []
        bosses = self.s.world.bosses_by_room().get(dest) or []
        if not bosses:
            return []
        skip = {n.strip().lower() for n in (cfg.boss_no_stop or [])}
        bosses = [b for b in bosses if b["name"].lower() not in skip and not self._is_hunted(b)
                  and b.get("exp", 0) > 0 and self.hostile(b) and not self._boss_refused(b)
                  and not self._boss_dead(b) and b["num"] not in want]
        if not bosses:
            return []
        pct = int(getattr(cfg, "boss_stop_pct", 40) or 0)
        if pct and self.st.max_hp and not easy_too:
            from .danger import fight_estimate
            try:
                est = fight_estimate(self.s.danger, bosses, room=dest)
            except Exception:
                est = None
            if est is not None and est < self.st.max_hp * pct / 100:
                return []
        return bosses

    def _dry_route(self, here, target, route):
        """Dan, 2026-10-28: Go to Dragon's Teeth Hills (111 rooms, across a river) set off 220 rooms the other
        way to the only raft shop MME knows. If the way round the water isn't much longer, walk that instead."""
        self._dry_avoid = None
        if not route or not self.cfg.check_needed_items:
            return route
        # inventory not read yet (just back in, or re-checking before an errand): plan as carrying nothing. Dan,
        # 2026-11-16: Stonecaps → Rodolfo's Salvage Yard set off 202 rooms (down the river itself) to buy a
        # wooden skiff instead of walking round the water
        have = self.held_items() or set()
        me = (self.cfg.my_name or "").lower()
        party = any(n.lower() != me for n in (self.st.party or {}))
        # with a party, plan as if the others have no raft — they're heavy and usually nobody carries one (Dan,
        # 2026-10-30): a dry way even when you have one yourself
        carry = set() if party else have
        if party:
            # (12-24, Omni: Go to Gulgulthra bought the mine pass, the party said "everyone has mine pass" — then this
            #  pass read the mine-pass gate as water nobody carries a raft for, went 'round' it 596 rooms by the
            #  black star key and the slums, and took the party through the Cracked Tunnel worms.) Same rule as the
            #  boss pass: what you hold that every follower is known to carry (party sync kit, '@have') counts
            try:
                carry = set(have) & set(self.party_carry())
            except Exception:
                carry = set()
        needy = self._needy_rooms(here, route, carry)
        if not needy:
            return route
        w, cfg = self.s.world, self.cfg
        lvl = self.route_level()
        avoid = set(self.avoid_set()) | needy
        # "even if it's longer it's usually shorter on this side than going to get a raft" (Dan, 2026-11-17): the
        # dry way is fine up to about double, or up to the trip by way of the raft shop, whichever is longer
        base = len(route) + max(60, len(route))
        # 0.8.227.2 (Dan: PvP Miserable's Go to Kingsport wanted a raft while the party hauled cudgels — nobody could
        # carry one, so it stopped): no room for the raft — any dry way, however long; none: the raft after all
        # (planspeed_calls 2026-12-01: the raft-shop trip and the no-room check are only worked out when a dry way is
        #  longer than double — each is a whole-map search or two, ~4 s of a 7 s Go to plan; same cap, same way)
        cap = short = None
        for _ in range(8):
            alt = w.route(here, target, level=lvl, have=have, avoid=frozenset(avoid))
            if alt is not None and len(alt) > base and cap is None:
                short = self._no_room_on(here, route, carry)
                cap = 10 ** 6 if short else max(base, self._raft_trip(here, target, route, carry))
            if alt is None or len(alt) > (base if cap is None else cap):
                return route                         # no sensible dry way: the raft
            more = self._needy_rooms(here, alt, carry)
            if not more:
                if not getattr(self, "_quiet_plan", False) and self.ready("dry_route_note", 30):
                    if short is None:
                        short = self._no_room_on(here, route, carry)
                    self.log(f"Going round the water ({len(alt)} rooms instead of {len(route)}) — no raft needed"
                             + (f" ({short})" if short else ""))
                # the later passes (round a boss, the cheapest way, fewer jumps) re-plan: they keep off this water
                # too — the boss pass swapped the 204-room dry way back for the 129-room river (2026-11-16)
                self._dry_avoid = (self._tkey(target), frozenset(avoid - set(self.avoid_set())))
                return alt
            avoid |= more
        return route

    NO_ROOM_SECS = 1800
    SNEAK_FAIL_TRIES, SNEAK_REST_SECS = 3, 300
    BOAT_RE = re.compile(r"\b(?:raft|skiff|canoe|punt)s?\b", re.I)

    SNEAK_ROUND_MAX = 8.0

    def _sneak_round_wait(self, now) -> bool:
        """Swung at lately (Dan, 12-14: "go ahead and try to sneak... If it can't, wait til the round passes and try
        again"): send 'sn' and wait for its answer before stepping — with no swing it goes with the move as always. The
        game says "You may not sneak right now!" while the round we were swung in lasts: hold until it turns, then try
        once more (a second no walks on, note_line). Running past an umber hulk, 'sn' went with the move into the next
        room, the no came after we'd left, and regen rooms two apart went by unsneaked. At most 8 s."""
        st, cfg = self.st, self.cfg
        if (st.view and st.view.monsters) or self._room_unsure():
            return False
        nsa = float(getattr(self, "_no_sneak_at", 0) or 0)
        if nsa and now - nsa < self.SNEAK_ROUND_MAX and getattr(self, "_sneak_retry_room", None) == st.room:
            clock = getattr(self.s, "clock", None)
            try:
                same = clock.same_round(nsa, now - 0.3) if clock is not None else None
            except Exception:
                same = None
            period = float(getattr(clock, "period", 5.0) or 5.0)
            if same if same is not None else now - nsa < period + 0.3:
                if self.ready("sneak_round_say", 10):
                    self.log("Can't sneak yet (swung at this round) — waiting for the round to pass, then trying again")
                self.status = "Waiting for the round to clear to sneak"
                return True
        att = float(getattr(self, "_attacked_at", 0) or 0)
        if not att or now - att >= self.SNEAK_ROUND_MAX:
            return False
        ask = getattr(self, "_sn_ask", None)
        if ask and ask[0] == st.room and ask[2] == att:
            if now - ask[1] < 2.5:
                self.status = "Sneaking — waiting for the answer"
                return True                          # its answer: sneaking (go), or "may not" (the wait above)
            return False                             # no answer: on as usual
        self.send(cfg.sneak_cmd)
        self._sn_ask = (st.room, now, att)
        self.status = "Sneaking — waiting for the answer"
        return True

    def _sneak_hopeless(self) -> bool:
        """0.8.227.5 (Dan: "rafts are huge -stealth and pretty much make it impossible to sneak unless you're a sneaking
        class and have done the perfect stealth quest... MudPilot just attempts to sneak over and over and never moves
        anywhere"): Stealth at 0 or below on 'st' (Miserable with a log raft: -17), or 'sn' failed SNEAK_FAIL_TRIES
        times in a row — walk on without sneaking ("don't move unless sneaking" too); try again SNEAK_REST_SECS on."""
        st = self.st
        if getattr(st, "stealth_read", False) and (st.stealth or 0) <= 0 and getattr(st, "stealth_boat", False) \
                and not self.BOAT_RE.search(st.carrying or "") \
                and not ((self.held_items() or set()) & self.stash.boats()):
            # that Stealth was read with a boat in the pack, and the boat's gone (dropped, stashed, handed over): it
            # says nothing about you now — read 'st' again and sneak meanwhile (Dan, 12-24: dropped the skiff, never
            # sneaked; with perfect stealth you sneak with one anyway, which 'st' shows)
            st.stealth_read = False
            st.stealth_boat = False
            if self.ready("stealth_reread", 20):
                self.log(f"The boat's gone — Stealth {st.stealth} was with it; reading 'st' again")
                self.send("st")
        if getattr(st, "stealth_read", False):
            if (st.stealth or 0) <= 0:
                if self.ready("sneak_hopeless_say", 600):
                    self.log(f"Not sneaking: your Stealth is {st.stealth} (a raft or heavy gear) — it can't work; "
                             "walking on")
                self._tell_no_sneak()
                if self.BOAT_RE.search(st.carrying or "") or (self.held_items() or set()) & self.stash.boats():
                    self._dump_raft_maybe()
                return True
        elif self.BOAT_RE.search(st.carrying or ""):
            # 'st' not read yet, a raft in the pack: the same (a raft's a huge stealth penalty)
            if self.ready("sneak_hopeless_say", 600):
                self.log("Not sneaking: you're carrying a raft — it can't work with one; walking on")
            self._tell_no_sneak()
            self._dump_raft_maybe()
            return True
        if (getattr(st, "sneak_fails", 0) >= self.SNEAK_FAIL_TRIES
                and time.time() - getattr(st, "sneak_fail_at", 0) < self.SNEAK_REST_SECS):
            if self.ready("sneak_fails_say", self.SNEAK_REST_SECS):
                self.log(f"Sneaking failed {st.sneak_fails} times in a row — walking on without it for "
                         f"{self.SNEAK_REST_SECS // 60} minutes")
            return True
        return False

    def no_sneak_why(self) -> str:
        """Why sneaking can't work for us, '' when it can: 'carrying log raft, Stealth -1'."""
        st = self.st
        boats = sorted({m.group(0).lower() for m in self.BOAT_RE.finditer(st.carrying or "")})
        names = []
        try:
            w = self.s.world
            names = [w.item_name(n) for n in sorted((self.held_items() or set()) & self.stash.boats())]
        except Exception:
            pass
        low = getattr(st, "stealth_read", False) and (st.stealth or 0) <= 0
        if not low and not boats and not names:
            return ""
        parts = []
        if names or boats:
            parts.append("carrying " + ", ".join(names or boats))
        elif low:
            parts.append("heavy gear")
        if getattr(st, "stealth_read", False):
            parts.append(f"Stealth {st.stealth}")
        return ", ".join(parts)

    NO_SNEAK_RE = re.compile(r"^(\w+) telepaths: \{can't sneak: ([^}]*)\}", re.I)

    def _tell_no_sneak(self):
        """A player's ask (12-13: the leader gave both followers a raft, then wondered why neither sneaked): following
        someone, tell the leader once why we can't sneak. A MudPilot leader that's sneaking by can stash the raft."""
        try:
            lead = getattr(self.x, "_following", None) or self.x.leader()
        except Exception:
            lead = None
        me = (self.cfg.my_name or "").lower()
        if not lead or lead.lower() == me or not self.ready(f"no_sneak_tell_{lead.lower()}", 600):
            return
        why = self.no_sneak_why() or f"Stealth {self.st.stealth}"
        self.send(f"/{lead} {{can't sneak: {why}}}")
        self.log(f"Told {lead} why we can't sneak ({why})")

    def _no_sneak_heard(self, text: str):
        """Leader side: a member said it can't sneak. Remember why (sneak by says so), and with Sneak by on and nothing
        on the way needing a boat, have them stash the raft here (it's fetched again when a route needs one)."""
        m = self.NO_SNEAK_RE.match(text.strip())
        if not m:
            return
        who, why = m.group(1), m.group(2).strip()
        party = {n.lower(): n for n in (self.st.party or {})}
        if who.lower() not in party:
            return
        who = party[who.lower()]
        self.__dict__.setdefault("_no_sneak_members", {})[who.lower()] = (why, time.time())
        self.log(f"{who} can't sneak: {why}")
        if self.BOAT_RE.search(why):
            self._dump_raft_maybe(who)

    def _walk_needs_boat(self):
        """True when the walk we're on (the Go to, the loop after it, the loop) crosses water; None = not walking."""
        paths = [getattr(self.pilot, "mp", None) if self.pilot.on() else None, getattr(self, "path", None),
                 getattr(self, "after_goto", None)]
        paths = [p for p in paths if p is not None and getattr(p, "steps", None)]
        if not paths or not self.walking:
            return None
        boats = self.stash.boats()
        for p in paths:
            try:
                if any(c & boats for c in self.carry_sets(p)):
                    return True
            except Exception:
                return True                          # can't tell: keep it
        return False

    def _dump_raft_maybe(self, who=None):
        """Sneaking by with a raft along (the leader's or a member's): stash it here when the walk doesn't cross water.
        who=None = our own."""
        cfg = self.cfg
        if not cfg.sneak_by or not getattr(cfg, "stash_rafts", True):
            return
        if who is not None and not self.s.comeback.leading():
            return
        if self._walk_needs_boat() is not False:
            return
        key = f"dump_raft_{(who or 'me').lower()}"
        if not self.ready(key, 300):
            return
        if who is None:
            if self.stash.hide_here(why="sneaking by, and this walk doesn't cross water"):
                return
        else:
            self.send(f"/{who} @stash raft")
            self.log(f"{who} can't sneak with the raft — this walk doesn't cross water, so they stash it here "
                     "(fetched again when a route needs one)")

    def note_no_room(self, item):
        """A raft (or the like) nobody could make room for — the party member it was given to, or us: plan dry ways
        for NO_ROOM_SECS (0.8.227.2)."""
        w = self.s.world
        num = item if isinstance(item, int) else (w.item_names.get(str(item or "").strip().lower()) or {}).get("num")
        if num:
            self._no_room = {**(getattr(self, "_no_room", None) or {}), num: time.time()}

    def _no_room_on(self, here, route, carry) -> str:
        """Why one of the items this route needs carried can't be: a member or we couldn't make room for it lately,
        or our own pack can't take it even after dropping copper/silver/gold ('' = it can)."""
        w, st, now = self.s.world, self.st, time.time()
        nr = {n: t for n, t in (getattr(self, "_no_room", None) or {}).items() if now - t < self.NO_ROOM_SECS}
        self._no_room = nr
        sets, prev = [], here
        try:
            for ex in route:
                sets += [s for s in w.carry_needs([(prev, ex)]) if not (s & carry)]
                prev = ex.to
        except Exception:
            return ""
        held = self.held_items() or set()
        for s in {frozenset(x) for x in sets}:
            if s & held:
                continue
            wts = [int((w.items.get(n) or {}).get("encum") or 0) for n in s]
            if not (s & set(nr)) and (not st.enc or not any(wts) or max(wts) <= self._pack_room()):
                continue                                # (whichever it picks, nothing to say — planspeed_calls)
            try:
                pick = self.carry_pick(s)               # the one MudPilot would get (a log raft over a canoe)
            except Exception:
                pick = min(s)
            name = w.item_name(pick)
            if pick in nr:
                return f"no room for a {name} in the party lately"
            enc = st.enc
            wt = int((w.items.get(pick) or {}).get("encum") or 0)
            if enc and wt:
                room = self._pack_room()
                if wt > room:
                    return f"a {name} weighs {wt}, you've room for {room}"
        return ""

    def _pack_room(self) -> int:
        """Encumbrance free in your pack, counting copper/silver/gold you'd drop to make room."""
        from .remote import RemoteControl as _RC
        st = self.st
        coins = sum(int(st.coins.get(k, 0) or 0) for k in _RC.ROOM_COINS)
        return max(0, st.enc[1] - st.enc[0]) + coins // _RC.COINS_PER_ENC

    @staticmethod
    def _tkey(target):
        return frozenset(map(tuple, target)) if isinstance(target, (set, frozenset)) else tuple(target)

    def _dry_keep(self, target) -> frozenset:
        """The water rooms the dry way to this target keeps off (empty when it didn't take one)."""
        d = getattr(self, "_dry_avoid", None)
        return d[1] if d and d[0] == self._tkey(target) else frozenset()

    def _raft_trip(self, here, target, route, carry) -> int:
        """Rooms for the wet way once a raft has to be fetched first: here → the nearest shop selling one → there.
        0 when nothing needs fetching or no shop is known."""
        w = self.s.world
        if isinstance(target, (set, frozenset)):
            return 0
        try:
            sets, prev = [], here
            for ex in route:
                sets += [s for s in w.carry_needs([(prev, ex)]) if not (s & carry)]
                prev = ex.to
            if not sets:
                return 0
            lvl, best = self.route_level(), 0
            for c in {frozenset(s) for s in sets}:
                src = self.errands.source_for(self.carry_pick(c, own=False), toward=tuple(target))
                if not src or src.get("kind") != "shop":
                    return 0
                a = w.route(here, tuple(src["room"]), level=lvl, have=carry)
                b = w.route(tuple(src["room"]), target, level=lvl, have=carry | set(c))
                if a is None or b is None:
                    return 0
                best = max(best, len(a) + len(b))
            return best
        except Exception:
            return 0

    def _plan_route(self, here, target, ask=None):
        """Shortest route, staying out of avoided areas. If the short way goes through one:
        avoid mode takes the scenic route, allow mode goes through, ask mode calls ask(short, long, area)
        (True = go through) — unattended runs never ask and take the scenic route."""
        w, cfg = self.s.world, self.cfg
        lvl = self.route_level()
        have = self.held_items() or set()
        try:
            self.s.route_char()
        except Exception as ex:
            self.log(f"Routing: couldn't read your class/race ({ex})")
        direct = w.route(here, target, level=lvl, have=have)
        avoid = self.avoid_for(target, here)               # (0.8.201, walk check: a target inside an avoided area)
        if direct is None or not avoid or here in avoid or not any(ex.to in avoid for ex in direct[:-1]):
            # already inside it? then just walk out the short way
            return self._shortcut_route(here, target, lvl, avoid, have, direct)
        mode = (cfg.avoid_mode or "ask").lower()
        if mode == "allow":
            return direct
        scenic = w.route(here, target, level=lvl, avoid=avoid, have=have)
        area = next((w.room(ex.to).name for ex in direct if ex.to in avoid and w.room(ex.to)), "an avoided area")
        if scenic is None:
            na = self._needed_area(here, target, lvl, have, avoid, direct)
            if na:
                area, direct = na
        allowed = getattr(self, "_trip_allow", {})
        denied = getattr(self, "_trip_deny", {})
        now = time.time()
        tkey = tuple(target) if not isinstance(target, (set, frozenset)) else None
        if now - allowed.get(area.lower(), 0) < 3 * 3600:
            # you said yes to going through here on this trip: a re-plan (fetching the party, going round a
            # door) keeps to it instead of turning round for the long way
            return direct
        keyed = self._opener_route(here, target, lvl, avoid, have, scenic,
                                   direct if (mode == "ask" and ask is not None and not (
                                       scenic is None and self._npp_only_ok(area))) else None)   # (NPP: Dan, the orb first)
        if keyed is not None:
            return keyed
        if scenic is None and self._npp_only_ok(area):
            if self.ready("npp_only_said", 60):
                self.log(f"The only way there is through {area} — going (avoided only when there's another way)")
            return direct
        if mode == "ask" and ask is not None and scenic is not None and \
                len(scenic) - len(direct) < max(self.ASK_MIN_SAVE, len(direct) * self.ASK_MIN_SAVE_PCT / 100):
            # (Dan, 12-21: "i just got prompted to save 1 room… count down 10 seconds to possibly save 1.8 seconds and
            #  kill everybody") the safe way is about as short: take it, no question
            if self.ready("avoid_small_save", 60):
                self.log(f"The short way goes through {area} but only saves {len(scenic) - len(direct)} room(s) — "
                         f"going the safe way without asking")
            ask = None
        if mode == "ask" and ask is not None:
            # someone's here to answer (a fresh Go to) — ask, whatever was said before
            if ask(len(direct), len(scenic) if scenic is not None else None, area):
                self._trip_allow = {**allowed, area.lower(): now}
                return direct
            self._trip_deny = {**denied, area.lower(): now}
            keyed = self._opener_route(here, target, lvl, avoid, have, scenic)   # (no: the opener's long way after all)
            if keyed is not None:
                return keyed
            if scenic is None:
                self._avoid_blocked = (area, tkey)
            return self._shortcut_route(here, target, lvl, avoid, have, scenic)
        # no one to ask (a re-plan on the way, or unattended): a remembered 'no' means don't pop the question
        # again — take the scenic route, or stop if there's none (Dan: the popup wouldn't stop)
        if scenic is None:
            if not (now - denied.get(area.lower(), 0) < 3 * 3600):
                self.log(f"Only way there is through {area} — avoided, so not going (Settings → Moving → Routing)")
            self._avoid_blocked = (area, tkey)
        # (Dan, 12-21, Omni 18:15: No to Black Wasteland, then 397 steps through the Stone Tunnel ankheg lair — the way
        #  round avoided areas never weighed a key the party could fetch: the Black House door's black star key,
        #  169 rooms. The same shortcut check a way with no avoided area gets)
        return self._shortcut_route(here, target, lvl, avoid, have, scenic)

    def replan(self, target, then=None, ask=None, retry=True, looked=False):
        """A Go to tried again by itself (after 'abil' / 'who'): worked out off the window's thread like one you
        start — on the window's it froze it for 25 s (Buddy, 2026-11-04)."""
        from . import bgplan
        bgplan.plan(self.s, lambda a: self.goto(target, then=then, ask=ask, _retry=retry, _looked=looked),
                    after=getattr(self.s, "tk_after", None))

    # an avoided area's short way is only offered (the y/n with its 10 s count) when it saves at least this many rooms
    # AND this % of the trip — otherwise the safe way, no question (Dan, 12-21: asked to save 1 room)
    ASK_MIN_SAVE = 20
    ASK_MIN_SAVE_PCT = 25

    BG_WAIT_SECS = 120      # goto_bg: longest a Go to waits for another one still being worked out

    def goto_bg(self, target, then=None, done=None, retry=False, _by=None, _since=None):
        """A Go to the bot starts itself (back to the loop, an errand, a trip, Comeback…), worked out off the window's
        thread like one you start (HUNT_1123 #24: on the window's they froze it for 2-13 s). The walk waits for the
        route, fighting and healing carry on (bgplan / walk()). done(ok) runs on the window's thread when it's
        worked out — what the caller did with goto()'s answer — unless a Stop came meanwhile. Without the window
        (tests, headless) it's all right here, as before: returns goto()'s answer; on the worker: None."""
        try:
            by = _by or " ← ".join(f"{f[:-3]}.{fn}" for f, fn in _callers(1, 3))
        except Exception:
            by = "?"
        kw = {}                                # (goto's own arguments, only those the caller gave)
        if then is not None:
            kw["then"] = then
        if retry:
            kw["_retry"] = True
        key = frozenset(target) if isinstance(target, (set, frozenset)) else tuple(target)
        after = getattr(self.s, "tk_after", None)
        if getattr(self, "_planning", False) and getattr(self, "_bg_goto", None) == key and \
                threading.current_thread() is threading.main_thread():
            self.status = "Calculating route — one moment please…"
            return None                        # this very Go to is being worked out already: it goes when it's done
        since = _since or time.time()
        if getattr(self, "_planning", False) and after is not None and \
                threading.current_thread() is threading.main_thread() and \
                (getattr(self, "_pilot_plan", False) or time.time() - since < self.BG_WAIT_SECS):
            # (replan_bg 12-01) the walk's own re-plan is on the planner's thread (pilot._replan_bg) — a moment, and
            # this Go to takes over from that walk anyway: go when it's done, not "no route" (on the window's thread
            # the re-plan used to hold everything till it was done).
            # (threads hunt 12-20) the same for any other Go to being worked out: goto() refuses on the window's
            # thread while one is, and the caller took that as 'no route' — PVE 12-18 14:54: a Rego planning for 11 s,
            # and 'Comeback: no route to Evolution — carrying on' (then Revolution) in the same seconds, both on the
            # pier 1/1813. Go when it's done instead
            seq0, p0 = getattr(self, "_stop_seq", 0), getattr(self, "_plan_t0", None) or since
            waiting = self.__dict__.setdefault("_bg_waiting", set())
            if key in waiting and not _since:
                return None                    # (the same Go to already waits: an errand's every-5-s retry, say)
            waiting.add(key)

            def again():
                waiting.discard(key)
                if getattr(self, "_stop_seq", 0) != seq0:
                    return                     # (a Stop / a loop picked meanwhile: never starts, as goto_bg's fin)
                if (getattr(self, "_user_goto_at", 0) or 0) >= min(p0, since) - 0.5:
                    # your own Go to is what was being worked out, or came since: that's where you're going — this
                    # one doesn't take over; the caller gets goto()'s refusal, as before
                    # (review_d 12-20: …but not once yours has set off — before, that 'no' came while yours was still
                    #  being worked out; now it comes after, and a caller's 'no route → start the loop from here'
                    #  took the walk over from your Go to. Yours walking = dropped, as a Stop drops it)
                    if done and not (self.walking and not getattr(self, "_planning", False)):
                        done(False)
                    return
                self.goto_bg(target, then=then, done=done, retry=retry, _by=by, _since=since)
            after(100, again)
            return None
        if after is None or getattr(self, "_planning", False):
            # (another route being worked out: goto() says so and returns False on the window's thread, as before)
            self._goto_by_next = by
            try:
                ok = self.goto(target, **kw)
            finally:
                self.__dict__.pop("_goto_by_next", None)
            if done:
                done(bool(ok))
            return ok
        from . import bgplan
        seq0 = getattr(self, "_stop_seq", 0)
        self._bg_goto = key

        def fin(res, err):
            self._bg_goto = None
            if err is not None:
                self.log(f"Go to: working out the route failed ({type(err).__name__}: {err})")
                res = False
            if done and getattr(self, "_stop_seq", 0) == seq0:
                done(bool(res))

        def work(_a):
            self._goto_by_next = by
            try:
                return self.goto(target, **kw)
            finally:
                self.__dict__.pop("_goto_by_next", None)
        bgplan.plan(self.s, work, fin, after=after)
        return None

    def _reread_flags(self, target) -> bool:
        """No way there: read 'abil' again first (once in 5 minutes per place) — a quest step done since the last
        read can open it. True = asked; the Go to tries again when the answer is in."""
        done = getattr(self, "_flags_reread", {})
        now = time.time()
        if now - done.get(tuple(target), 0) < 300 or self.abil_off():
            return False
        done[tuple(target)] = now
        self._flags_reread = done
        self.log("Go to: no way there with the quest flags MudPilot has — reading them again ('abil') before "
                 "giving up")
        self._abil_read = ("sent", now)              # (the answer updates the saved flags and says what's new)
        self.send("abil")
        return True

    def _why_words(self, why) -> str:
        """MME's exit note in words: '(Cast: pre-0, post-702)' → what the spell does to you."""
        w = self.s.world
        nums = [int(n) for n in re.findall(r"(?:pre|post)-(\d+)", why or "") if int(n)]
        if not nums or "Cast:" not in (why or ""):
            return why
        names = [((w.spells.get(n) or {}).get("Name") or f"spell {n}") for n in nums]
        return "it casts " + ", ".join(f"'{nm}'" for nm in names) + " on you, which takes you somewhere else"

    def _flags_text(self) -> str:
        held = {str(k): v for k, v in (self.cfg.known_abils or {}).items() if self.is_quest_flag(k)}
        out = []
        for k, v in sorted(held.items(), key=lambda kv: int(kv[0])):
            hint = self.s.world.quest_hint(int(k), None, v if isinstance(v, int) else None)
            out.append(self.flag_text(k, v) + (f" ({hint.split(' — needs')[0]})" if hint else ""))
        return ", ".join(out)

    def _ask_gate_abilities(self, here, target) -> bool:
        """The way is blocked by an ability gate (quest flags) whose value we've never seen: send 'abil N'
        for those (once a session each)."""
        w, st = self.s.world, self.st
        try:
            bl = w.why_no_route(here, target, level=self.route_level(),
                                have=self.held_items() or set(), avoid=self.avoid_set(), limit=12)
        except Exception:
            bl = []
        ids = set()
        for _r, _d, why in bl:
            m = w.ABIL_GATE_RE.search(why or "")
            if m:
                ids.add(int(m.group(1)))
            # (a room command's quest gate is worded — "'secure passage to talkiran' needs ability 211 ≥ 3" — m1315 R3)
            ids |= {int(x) for x in re.findall(r"\bability (\d+) [≥>=]", why or "", re.I)}
        asked = getattr(self, "_abil_asked", set())
        todo = [a for a in sorted(ids) if a > 0 and a not in asked and st.abil_value(a, "total") is None]
        if not todo:
            return False
        self._abil_asked = asked | set(todo)
        self.log("Go to: checking " + ", ".join(f"abil {a}" for a in todo) + " (exits need them)")
        for a in todo:
            self.send(f"abil {a}")
        return True

    def _align_is_the_block(self, here, target, ask=None) -> bool:
        """No route, and an alignment gate was on the way with yours unknown: would there be one with that gate open?
        Then 'who' is the answer — not keys, quest flags, a twin room (each another whole-map search)."""
        w = self.s.world
        w._align_any = True
        w.forget_routes()
        try:
            return self.plan_route(here, target, ask) is not None
        finally:
            w._align_any = False
            w.forget_routes()

    def _reachable_twin(self, here, target, ask=None):
        """MME has rooms nothing leads into (16/297 'Sandbar', where MegaMUD's 'King Crab' room resolves — no exits
        at all; the crab spawns in 16/287, also 'Sandbar'). The target can't be reached: the nearest room of the
        same name on that map that can. (key, route) or None."""
        w = self.s.world
        r = w.room(target)
        if not r:
            return None
        try:
            reach, via_mon = w.leads_in(here, target)
        except Exception:
            reach, via_mon = True, True
        if not reach:
            way_in, mon_way = None, None               # (nothing on the map leads there from here at all)
        with w._plan_lock:
            # every item, the cash for any toll and any class / race / alignment / quest-flag gate (0.8.221, bug hunt:
            # with 0 copper the 14/1792 Training Hall's toll read as "no way in", so it went to the 14/1791 one next
            # door — where it stood — and called it done; flag 126 at 51 did the same at the 14/10450 Castle
            # Courtyard before the quest-flag check below ever asked the game)
            if reach:
                saved = w.char
                w.char = dict(saved or {}, wealth=10 ** 12, gate_any=True)
                try:
                    way_in = w.route(here, target, level=self.route_level(), have=self.every_item())
                finally:
                    w.char = saved
        if way_in is None and via_mon:
            # 0.8.222 (Dan, 11-20 bug hunt): the only way in needs a particular monster there (MME 'req monster': 14/1290
            # 'go courtyard' into the 14/10450 Castle Courtyard) — say so; don't go to a look-alike and call it arrived
            with w._plan_lock:
                saved = w.char
                w.char = dict(saved or {}, wealth=10 ** 12, gate_any="monster")
                try:
                    mon_way = w.route(here, target, level=self.route_level(), have=self.every_item())
                finally:
                    w.char = saved
            prev = tuple(here)
            for ex in mon_way or ():
                q = getattr(ex, "req", None) or {}
                if q.get("monster"):
                    pr = w.room(prev)
                    return "needs", (f"Not going to {target[0]}/{target[1]} {r.name}: the way in ('{ex.text_command}' "
                                     f"in {pr.name if pr else 'a room'}, {prev[0]}/{prev[1]}) needs "
                                     f"{w.req_monster_names(q)} there")
                prev = tuple(ex.to)
        if way_in is not None:
            # there IS a way in — behind keys/doors the key run or a bash sorts out. Buddy, 2026-10-29: Goto
            # 'Guardian Golem' (1/1797, behind the green metal and large iron key doors) went to 1/662, another
            # 'Small Room' 1100 rooms away, and ran him through the sewers
            return None
        # (2026-11-29, path_refusals sweep: a refused Go to into the Hedge Maze, 17/2868, planned each of 12 'Hedge Maze'
        #  twins in turn — 135 of its 184 s. One search with every key, any gate and endless cash says which rooms
        #  could be reached at all; a twin outside that can't be by a real plan either)
        pm_ = None
        try:
            with w._plan_lock:
                saved = w.char
                w.char = dict(saved or {}, wealth=10 ** 12, gate_any=True)
                try:
                    pm_ = w.dist_map(tuple(here), level=self.route_level(), have=self.every_item())
                finally:
                    w.char = saved
        except Exception:
            pm_ = None
        # a Rooms.md label that's a monster ("King Crab"): where that monster spawns, not just the nearest
        # same-name room (16/296 is a Sandbar too, but the crab is in 16/287)
        try:
            labels = [n for _g, n, k in self.s.known_rooms() if tuple(k) == tuple(target)]
        except Exception:
            labels = []
        for lab in labels:
            mon = w.monster_names.get(lab.strip().lower())
            spawns = [tuple(k) for k in (mon or {}).get("spawn_rooms") or [] if tuple(k) != tuple(target)]
            spawns.sort(key=lambda k: (k[0] != target[0], abs(k[1] - target[1])))
            for k in spawns[:6]:
                if pm_ and tuple(k) not in pm_:
                    continue
                try:
                    if not w.leads_in(here, k)[0]:
                        continue                     # (0.8.225, walks: no full search where nothing leads from here)
                except Exception:
                    pass
                route = self.plan_route(here, k, ask)
                if route is not None:
                    self.log(f"Go to: {target[0]}/{target[1]} {r.name} has no way in on MME's map — going to "
                             f"{k[0]}/{k[1]}, where the {lab} spawns")
                    return k, route
        twins = sorted((k for k, x in w.rooms.items() if k != tuple(target) and k[0] == target[0]
                        and x.name == r.name and x.exits), key=lambda k: abs(k[1] - target[1]))
        for k in twins[:12]:
            if pm_ and tuple(k) not in pm_:
                continue
            try:
                if not w.leads_in(here, k)[0]:
                    continue                         # (0.8.225, walks: 15-50 s "no way in" Go tos → ~6 s)
            except Exception:
                pass
            route = self.plan_route(here, k, ask)
            if route is not None:
                self.log(f"Go to: {target[0]}/{target[1]} {r.name} has no way in on MME's map — "
                         f"going to {k[0]}/{k[1]}, another {r.name} on that map")
                return tuple(k), route
        return None

    def waiting_names(self) -> dict:
        """(Dan, 12-10: "if it thinks it's waiting on them i'd like it to show them in the party tab but missing, and a
        button to boot them") everyone MudPilot is waiting for or going after right now: {name: why}."""
        out = {}
        b = getattr(self, "_bring", None)
        for n in (b or {}).get("names", []) or []:
            out.setdefault(n, "coming through" if not (b or {}).get("broke") else "to come through / rejoin")
        cb = getattr(self.s, "comeback", None)
        if cb is not None:
            for n, m in (getattr(cb, "missing", None) or {}).items():
                out.setdefault(n, (m or {}).get("why") or "missing")
            f = getattr(cb, "fetch", None) or {}
            if f.get("name"):
                out.setdefault(f["name"], "going to get them")
            for n in getattr(cb, "queued", None) or []:
                out.setdefault(n, "next to go and get")
        jw = getattr(self.s, "_join_watch", None) or {}
        now = time.time()
        for n, w in jw.items():
            if now - w.get("t0", w.get("t", now)) < self.JOIN_WAIT:
                out.setdefault(n, "to join")
        rc = getattr(self.s, "remote", None)
        for n in (getattr(rc, "holds", None) or {}):
            out.setdefault(n, "@wait")
        # (Dan, 12-23: "if mudpilot thinks its waiting on another player it should display in the party tab, where i
        #  can click the x to forget him" — the rest-up wait, a downed member and a follower's rejoin weren't listed)
        for n in (getattr(self.x, "waiting_on", None) or []):
            out.setdefault(n, "to rest up")
        for r in (getattr(self, "_downed", None) or {}).values():
            out.setdefault(r["name"], "down — staying with them")
        rj = getattr(self.s, "_rejoin", None) or {}
        if rj.get("leader") and not rj.get("joined"):
            out.setdefault(rj["leader"], "to invite you back")
        me = (self.cfg.my_name or "").lower()
        return {n: w for n, w in out.items() if n and n.lower() != me}

    def drop_member(self, name):
        """The Party pane's Drop: stop waiting for / going after `name`, and uninvite them if they're in the party."""
        key = (name or "").lower()
        if not key:
            return
        try:
            self.s.comeback.dismiss(name, "dropped by you")
        except Exception:
            pass
        jw = getattr(self.s, "_join_watch", None)
        if jw:
            for n in [n for n in jw if n.lower() == key]:
                jw.pop(n, None)
        rc = getattr(self.s, "remote", None)
        for d in (getattr(rc, "holds", None), getattr(rc, "hold_why", None)):
            if d:
                for n in [n for n in d if n.lower() == key]:
                    d.pop(n, None)
        x = self.x
        wo = [n for n in (getattr(x, "waiting_on", None) or []) if n.lower() == key]
        if wo:
            x._waited_out = set(getattr(x, "_waited_out", set()) or ()) | set(wo)   # not again till they're back up
            x.waiting_on = [n for n in x.waiting_on if n.lower() != key]
            if not x.waiting_on:
                x._wait_since = 0.0
        (getattr(self, "_downed", None) or {}).pop(key, None)
        rj = getattr(self.s, "_rejoin", None)
        if rj and (rj.get("leader") or "").lower() == key:
            self.s._rejoin = None
            self.log(f"Not waiting for {name} to invite you back any more")
        if any(n.lower() == key for n in (self.st.party or {})):
            self._dropping = True                    # (you meant it: their MudPilot is told first — session.send)
            try:
                self.send(f"uninvite {name}")
            finally:
                self._dropping = False

    def outside_of(self, room):
        """The room next door to `room` on the way in from here (the last room before it on the route), or a room
        with an exit into it when we don't know where we are. None if there's no way in."""
        w, room = self.s.world, tuple(room)
        here = self.st.room
        if here and tuple(here) != room:
            try:
                rt = w.route(tuple(here), room, level=self.route_level(), have=set(self.held_items() or ()))
            except Exception:
                rt = None
            if rt:
                return tuple(rt[-2].to) if len(rt) >= 2 else tuple(here)
        r = w.room(room)
        for e in (r.exits.values() if r else []):
            back = w.room(tuple(e.to))
            if back and any(tuple(x.to) == room for x in back.exits.values()):
                return tuple(e.to)
        return None

    def goto_outside(self, room, ask=None):
        """Goto's '↳ outside <boss>'s room': walk to the room before it and stop there."""
        out = self.outside_of(room)
        if not out:
            self.no_route_msg = f"no way into {room[0]}/{room[1]} found"
            self.log(f"Go to outside {room[0]}/{room[1]}: {self.no_route_msg}")
            return False
        if self.st.room and tuple(self.st.room) == out:
            self.log(f"Already outside {room[0]}/{room[1]} ({out[0]}/{out[1]})")
            return True
        self.log(f"Going to {out[0]}/{out[1]}, the room outside {room[0]}/{room[1]}")
        return self.goto(out, ask=ask)

    def goto(self, target, then: MPath | None = None, ask=None, _retry=False, _looked=False):
        _by = self.__dict__.pop("_goto_by_next", None)     # (goto_bg: who started it — the worker can't tell)
        if self.dead_blocked(f"going to {target}"):
            self.no_route_msg = "died — nothing walks until you start it yourself"
            return False
        if getattr(self, "_planning", False) and threading.current_thread() is threading.main_thread():
            self.status = "Calculating route — one moment please…"
            return False                       # a Go to is being worked out already (bgplan): that one first
        er = getattr(self, "errands", None)
        if er is not None and er.asking:
            # a new walk: the '@have' round for the old one is over — its answers mustn't start that walk again
            # (Evolution, 2026-11-06: the crimson mist walk's raft check came back in the golem's room, 'lost')
            er.asking = None
        here = self.st.room
        self.no_route_msg = ""
        self._unwall_shown(here)
        self._unfail_lacking()
        # rooms struck off in the route preview count for that Go to only (and its re-plans on the way)
        ta = getattr(self, "_trip_avoid", None)
        if ta and not isinstance(target, (set, frozenset)) and tuple(target) == ta[0]:
            self.s.world.user_avoid = ta[1]
        else:
            self.s.world.user_avoid = None
        seq0 = getattr(self, "_stop_seq", 0)
        try:
            if _by:
                by = _by                       # (goto_bg: who started it, worked out before the worker thread)
            else:
                by = " ← ".join(f"{f[:-3]}.{fn}" for f, fn in _callers(1, 3))
        except Exception:
            by = "?"
        if by.startswith(("app.", "gotodlg.")) and getattr(self, "_too_strong", None):
            # your own Go to: try again past what we ran from (fight3 #2 — "Go to again to try once more")
            self._too_strong = {}
        ts_ = self.too_strong_rooms()
        if ts_:
            # rooms we ran from the same monster twice in lately: gone round, like rooms struck off in the preview
            self.s.world.user_avoid = frozenset(self.s.world.user_avoid or ()) | ts_
            if not isinstance(target, (set, frozenset)) and tuple(target) in ts_:
                self.no_route_msg = f"not going back to {self.too_strong_note([tuple(target)])}"
                self.log(f"Not going to {target[0]}/{target[1]}: {self.no_route_msg}. Go to it yourself to try again.")
                self.status = "Idle"
                return False
        if not isinstance(target, (set, frozenset)):
            self.why("goto", target=target, then=getattr(then, "title", None), by=by)
            if not by.startswith(("app.", "gotodlg.")):
                if self.called_off(target):
                    return False
                self.log(f"Go to {target[0]}/{target[1]} — started by {by.split(' ← ')[0]}")
                # not yours: no sys goto (tokens.shortcut). A Find or a Multi Go to you started is yours (Dan, 12-22:
                # "use sys goto's instead of walking if it speeds things up")
                # (12-24, Dan: boss hunts too — Hunt now and the timed ones; the necromancer is close by sys goto)
                self._goto_auto = None if by.startswith(("monfind.", "multigoto.", "meet.", "bosshunt.", "questrun.")) \
                    else tuple(target)
            else:
                self._goto_auto = None
                self._user_goto_at = time.time()      # your own Go to: you're taking it from here (session._rejoin)
                self._goto_by_user = (tuple(target), time.time())   # (its 'no route' pops up; nobody else's does)
                self._called_off = None
                # (Dan, 2026-12-05: Goto 13/354 picked while already there left Rego aimed at the Go to before it,
                #  13/13 — Rego then fetched a runic key from the Negative Power Plane, 244 rooms away)
                self.resume = None
                if getattr(self, "errands", None) is not None and self.errands.active:
                    self.errands.cancel("Errand dropped — your Go to takes over")
                tr_ = getattr(self.s, "trips", None)
                if tr_ is not None and tr_.trip:
                    # (0.8.201, realm walk: a bank/shop trip left running finished a few seconds into your own Go to
                    #  and its walk back took over — 161 rooms to the bank instead of where you sent it)
                    tr_.reset("your Go to")
                    self.log("Trip: cancelled — your Go to takes over")
        if not here:
            if not _looked and not isinstance(target, (set, frozenset)):
                # look (and ask the board where it can), then go once the room's known — the way Rego does (Dan,
                # 2026-11-10: Rocky Trail → Iron House, 'press Enter to look first' and the Go to just didn't go)
                if self.walking:
                    # whatever's walking (a loop that lost its room) gives way, or the tick would drop this retry
                    # as 'a walk started meanwhile'
                    self.stop(f"Stopped: Go to {target[0]}/{target[1]} takes over")
                self._goto_retry = {"t": time.time(), "args": (target, then, ask)}
                self.log(f"Go to {target[0]}/{target[1]}: finding out which room this is first, then going")
                if not self.locate_now("Go to: room not known"):
                    self.send("")
                self.status = "Finding out which room this is — then going"
                return True
            cands = sorted({tuple(c) for c in (self.st.candidates or [])})
            if 2 <= len(cands) <= 12 and not isinstance(target, (set, frozenset)):
                # stock_walk 2026-12-01: a board with no 'pro' (stock) and a look-alike room (Rocky Trail, Blackwood
                # Street…): every Go to from it said "press Enter and try again" — which can't help. Plan from one of
                # them; the pilot keeps the others (_likeliest) and the next room shows which it was.
                try:
                    dm_ = self.s.world.dist_map(tuple(target), level=self.route_level(), have=self.every_item(),
                                                reverse=True)
                except Exception:
                    dm_ = {}
                # (the one nearest the target on the plain map: a far twin's plan can need an errand — rope for
                #  Rocky Path 6/93 — that the real room doesn't, and the errand's own Go to guesses again, round and round)
                left_ = [c for c in cands if c != tuple(target) and (not dm_ or c in dm_)]
                here = min(left_, key=lambda c: (dm_.get(c, 0), c)) if left_ else None
                if here is not None:
                    self.log(f"Go to: can't tell which of {len(cands)} look-alike rooms this is — starting from "
                             f"{here[0]}/{here[1]}; the next room will show which")
        if not here:
            many = len(self.st.candidates or []) > 12
            self.no_route_msg = ("MudPilot isn't sure which room you're in — " +
                                 ("walk a room or two (so it can tell which look-alike this is) and try again."
                                  if many else "press Enter (look) and try again."))
            if not isinstance(target, (set, frozenset)):
                try:
                    if self.feelout.start(target, then, ask):
                        return True               # (Dan, 12-23) it walks a room or two itself, peeking first
                except Exception:
                    pass
            self.log("Can't route: current room unknown — looked and still can't tell. " +
                     ("Walk a room or two, then Go to again." if many else "Press Enter, then Go to again."))
            return False
        if not isinstance(target, (set, frozenset)) and self._sea_goto(here, target, then, ask):
            return True
        self.s.world.align_unknown = False
        route = self.plan_route(here, target, ask)
        if route is None and getattr(self.s.world, "align_unknown", False) and \
                not getattr(self.st, "alignment", "") and not self.cfg.char_alignment and \
                not isinstance(target, (set, frozenset)) and self._align_is_the_block(here, target, ask) and \
                self.ready("align_who", 60):
            # an alignment gate on the way and MudPilot doesn't know yours: read it off 'who', then try again —
            # straight away, before the twin-room / every-key searches (Miserable PVE, 2026-11-06: 70 s of those
            # on the mini PC for the 87-room walk to Chancellor Annora, then 'who', then 1 s)
            self.s.world.align_unknown = False
            if self._stopped_since(seq0):
                return False
            self._goto_after_who = (tuple(target), time.time(), then)
            self.log("The way goes through an alignment gate and MudPilot doesn't know your alignment yet — "
                     "checking 'who', then trying again")
            self.status = "Checking my alignment (who)"
            self.send("who")
            return True
        ab = getattr(self, "_avoid_blocked", None)
        if route is None and ab and \
                ab[1] == (tuple(target) if not isinstance(target, (set, frozenset)) else None):
            # the only way there is through an area you're avoiding (you said no, or it's unattended): stop
            # cleanly instead of fetching keys / asking gates / re-prompting (Dan: the popup wouldn't stop)
            self._avoid_blocked = None
            rr = self.s.world.room(target) if not isinstance(target, (set, frozenset)) else None
            where = f"{target[0]}/{target[1]} {rr.name}" if rr else "there"
            self.no_route_msg = f"The only way to {where} goes through {ab[0]}, which you're avoiding."
            self.log(f"Not going to {where}: the only way is through {ab[0]} (avoided — Settings → Moving → Routing)")
            self.s.on_alert(f"Can't reach {where} without going through {ab[0]}")
            self._own_goto_popup(target, self.no_route_msg)   # (Qzyphus 12-11: only logged — no popup)
            return False
        if route is None and not isinstance(target, (set, frozenset)):
            twin = self._reachable_twin(here, target, ask)
            if twin and twin[0] == "needs":
                return self._no_go(target, twin[1])  # 0.8.222: a way in that needs a monster there — not a look-alike
            if twin:
                target, route = twin
        if route is None and not isinstance(target, (set, frozenset)):
            small = self._too_small(here, target)
            if small:
                # Dan: when a level-gated area (NPP is 40) is the only way and a follower is too low, say so —
                # don't ask "go this way?" or run off after keys
                rr = self.s.world.room(target)
                where = f"{target[0]}/{target[1]} {rr.name}" if rr else "there"
                self.no_route_msg = f"Can't take the party to {where}: {small}."
                self.log(f"Not going to {where}: {small}")
                self.status = "Party too low for the way there"
                self.s.on_alert(f"Can't reach {where}: members of the party aren't big enough")
                # (Qzyphus 12-11: "not showing error dialog after first time attempting goto (only logged)")
                self._own_goto_popup(target, self.no_route_msg)
                return False
        fe = getattr(self.s.world, "failed_edges", None)
        if route is None and not _retry and fe:
            # the only way there is an exit that failed earlier (a hidden exit whose push/search missed, a door
            # that was locked): those are a 'try another way first', not a wall — when there is no other way,
            # forget them and try again
            saved = dict(fe)
            fe.clear()
            route = self.plan_route(here, target, ask)
            if route is None:
                fe.update(saved)
            else:
                self.log("Go to: the only way there goes through "
                         + ", ".join(f"{DIR_WORDS.get(d, d)} from {r[0]}/{r[1]}" for r, d in saved)
                         + ", which failed earlier — trying it again")
        wl_ = getattr(self.s.world, "walls", None)
        if route is None and not _retry and wl_ and hasattr(self.s, "unfindable_walls"):
            # a hidden exit searched for nothing earlier (note_unfindable: a wall for a day, on disk) that's the only
            # way there: try it again rather than "no way into that area at all" (report 12-20: the necromancer,
            # 9/1030 west, blocked every Go to into the catacombs after a restart)
            saved = {k: wl_.pop(k) for k in self.s.unfindable_walls() if k in wl_}
            if saved:
                self.s.world.forget_routes()
                route = self.plan_route(here, target, ask)
                used, cur = set(), tuple(here) if here else None
                for ex in route or ():
                    used.add((cur, getattr(ex, "dir", None)))
                    cur = tuple(getattr(ex, "to", None) or ()) or cur
                for k, until in saved.items():
                    if route is not None and k in used:
                        self.s.forget_unfindable(*k)
                        self.log(f"Go to: the only way there is the {DIR_WORDS.get(k[1], k[1]).lower()} exit of "
                                 f"{k[0][0]}/{k[0][1]}, searched for nothing earlier — trying it again")
                    else:
                        wl_[k] = until
                self.s.world.forget_routes()
        if route is None and not _retry and self.held_items() is None and self.s.telnet.connected:
            # don't know what you carry yet (keys!) — read the inventory, then plan again
            self._pending_goto = (target, then, ask, self.st.inv_seq, time.time())
            self.status = "Checking your keys before routing…"
            self.log("Go to: reading your inventory first (keys can open the way)")
            self.send("i")
            return True
        if route is None and self.s.telnet.connected and not isinstance(target, (set, frozenset)) \
                and self._ask_gate_abilities(here, target):
            # exits gated on an ability (quest flags: "Ability: 134 w/value 2 to 999") and we don't know yours yet:
            # ask the game ('abil 134'), then plan again
            self._pending_abil = (target, then, ask, time.time())
            self.status = "Checking your quest abilities before routing…"
            return True
        if route is None and (self.cfg.auto_get_items or self.cfg.bash_key_doors) \
                and not isinstance(target, (set, frozenset)):
            # behind doors you have no key for? route as if you had every key; the path's needed-items check
            # then fetches the key, or (no key to be had) picks/bashes the door when you get there
            w = self.s.world
            self._avoid_blocked = None               # (one left by another plan — a bank / shop trip's — isn't this one's:
            full = self.keyed_route(here, target, ask)   # flags2 #3, "only through Negative Power Plane" for a Go to it wasn't)
            ab_ = getattr(self, "_avoid_blocked", None)
            if full is None and ab_ and (ab_[1] is None or tuple(ab_[1]) == tuple(target)):
                ab = self._avoid_blocked
                self._avoid_blocked = None
                rr = w.room(target)
                where = f"{target[0]}/{target[1]} {rr.name}" if rr else "there"
                self.no_route_msg = f"The only way to {where} goes through {ab[0]}, which you're avoiding."
                self.log(f"Not going to {where}: the only way is through {ab[0]} (avoided — Settings → Moving → Routing)")
                self.s.on_alert(f"Can't reach {where} without going through {ab[0]}")
                return False
            if full and (self.called_off(target) or self._stopped_since(seq0)):
                return False
            if full:
                full = self._hurt_choice(here, target, full, ask, have=set(self.plan_items(target)))
                if self.called_off(target) or self._stopped_since(seq0):
                    return False
                self._goto_alt = None
                chk = self._goto_check(here, target, full, then, ask)
                if chk is not None:
                    return chk
                full = self._goto_alt or full
                r = w.room(target)
                mp = path_from_route(w, here, full, name=f"Go to {target[0]}/{target[1]} {r.name}")
                mp.out_items = sorted(getattr(self, "_goto_out", None) or ())
                self.after_goto = then
                self._goto_target = tuple(target)
                t0_ = time.time()
                self.start_path(mp, loop=False)      # its needed-items check sends us after the keys
                return self._started_after(t0_, target)
        if route is None and self.s.telnet.connected and self._bank_way(here, target, then, ask):
            return not self.__dict__.pop("_bank_no", False)   # 0.8.222: off to the bank for a toll / fare first
        if route is None and self.s.telnet.connected and not isinstance(target, (set, frozenset)) \
                and self._reread_flags(target):
            # the quest flags we have may be old (Dan, 2026-11-04: DaoLordQuest was 9 in the game, MudPilot still
            # had 8 — the pyramid's arches throw you about at 8 — and it just didn't go): read them, plan again
            self._pending_abil = (target, then, ask, time.time())
            self.status = "Checking your quest flags before giving up…"
            return True
        if route is None:
            w = self.s.world
            msg = f"No walkable route from {here[0]}/{here[1]} to {target[0]}/{target[1]}"
            if not isinstance(target, (set, frozenset)):
                try:
                    av_ = self.avoid_for(target, here)   # (as _plan_route: inside an avoided area you just walk out —
                    bl = w.why_no_route(here, target, level=self.route_level(),   # path_refusals 2026-11-29)
                                        have=self.held_items() or set(), avoid=None if here in av_ else av_)
                except Exception:
                    bl = []
                if bl:
                    def yours(why):
                        m = w.ABIL_GATE_RE.search(why or "")
                        if not m:
                            return ""
                        v = self.st.abil_value(int(m.group(1)), "total")
                        return f" — yours: {v[0]}" if v else " — yours isn't known (the game didn't list it)"
                    msg += " — blocked by " + "; ".join(
                        (f"the {DIR_WORDS.get(d, d)} exit of {w.room(r).name} ({r[0]}/{r[1]}): " if d else "")
                        + f"{self._why_words(why)}{yours(why)}" for r, d, why in bl)
                    flags = self._flags_text()
                    if flags:
                        msg += f" (your quest flags: {flags})"
            if " — blocked by " not in msg and not isinstance(target, (set, frozenset)) and self._boxed_in(here):
                # (0.8.225, HUNT_1123 #21: aboard the Swiftwind, 14/744 — every Go to blamed the target)
                msg += (" — MME's map has no way out of where you are (only a handful of rooms lead on from here). "
                        "Walk out by hand, and MudPilot learns the way.")
            elif " — blocked by " not in msg and not isinstance(target, (set, frozenset)):
                msg += (" — MME's map has no way into that area at all (some entrances aren't in MME). Walk in "
                        "once by hand, or import a MegaMUD path that goes there, and MudPilot learns the way.")
            if self.called_off(target):
                return False
            self.log(msg)
            self.status = "No route — see the log"
            self.no_route_msg = msg
            self.s.on_alert(msg)
            gu = getattr(self, "_goto_by_user", None)
            if gu and not isinstance(target, (set, frozenset)) and gu[0] == tuple(target) and time.time() - gu[1] < 600:
                # the popup only for a Go to you started: a party member's @comeback, an errand or a re-plan just
                # logs it (Dan, 2026-11-11: flung out of the Dao Lord's room, a popup for a walk he never asked for)
                self.s.on_no_route(msg)
            return False
        if self._stopped_since(seq0):
            return False
        if not route:
            if then:
                self.start_path(then)
            return True
        if self.called_off(target):
            return False
        route = self._hurt_choice(here, target, route, ask)
        if self.called_off(target) or self._stopped_since(seq0):
            return False                             # (0.8.224.2, review: stopped while the route question was up)
        self._goto_alt = None
        pa0 = getattr(self, "_pending_abil", None)
        chk = self._goto_check(here, target, route, then, ask)
        if self._stopped_since(seq0):
            # (threads hunt 12-20: a Stop / a loop picked while the last checks ran on the planner's thread — pockets
            #  of up to 3000 rooms, a door question — and the walk set off anyway; an 'st' it parked would too, later)
            if getattr(self, "_pending_abil", None) is not pa0:
                self._pending_abil = None
            return False
        if chk is not None:
            return chk
        route = self._goto_alt or route
        if self._light_first(route, target, then):
            return True
        r = self.s.world.room(target)
        mp = path_from_route(self.s.world, here, route, name=f"Go to {target[0]}/{target[1]} {r.name}")
        mp.out_items = sorted(getattr(self, "_goto_out", None) or ())
        if self._stopped_since(seq0):
            return False
        self.after_goto = then
        self._goto_target = tuple(target) if not isinstance(target, (set, frozenset)) else None
        t0_ = time.time()
        self.start_path(mp, loop=False)
        return self._started_after(t0_, target)

    def _light_first(self, route, target, then) -> bool:
        """The way still goes through dark lairs we've no light for (no other way round): with 'Ready a carried
        light' on, buy one strong enough first and plan again after (lights.goto_first). Otherwise say how to fix
        it, once in a while. True = off to the shop."""
        if isinstance(target, (set, frozenset)):
            return False
        try:
            dark = [tuple(ex.to) for ex in route if tuple(ex.to) != tuple(target) and self.dark_blind(tuple(ex.to))]
        except Exception:
            return False
        if not dark:
            return False
        if self.lights.goto_first(dark, target, then):
            return True
        if not self.lights.on and self.ready("dark_nolight_note", 1800):
            self.log("Go to: the way goes through dark lairs and you've no light — turn on 'Ready a carried light' "
                     "(Settings → Moving → Sneaking and light) and MudPilot buys a lantern and lights it, or set a light spell")
        return False

    def _started_after(self, t0, target) -> bool:
        """0.8.225 (walks: about 30 a profile): start_path's needed-items check can refuse (give_up) — then the Go to
        didn't go, and says so like any refusal (the popup for your own Go to, @goto's reply)."""
        if getattr(self, "_gave_up_at", 0) >= t0 and not self.walking and self.no_route_msg:
            self._goto_refused_at = time.time()      # (regression sweep: callers don't give up a second time)
            if getattr(self, "_popped_at", 0) < t0:      # (give_up already showed it)
                self._own_goto_popup(target, self.no_route_msg)
            return False
        return True

    def _own_goto_popup(self, target, msg):
        """The 'No route' popup, for a Go to you started yourself (in the last 10 min) only. give_up shows it too:
        a refusal that comes after the inventory re-check ('Checking your inventory again before getting rope and
        grapple') happens a tick later, outside _started_after — Qzyphus 12-07: the first Go to popped up, every
        retry only logged it, so the Go to looked like it silently did nothing."""
        gu = getattr(self, "_goto_by_user", None)
        if not target or isinstance(target, (set, frozenset)) or not gu:
            return
        if gu[0] == tuple(target) and time.time() - gu[1] < 600:
            self._popped_at = time.time()
            self.s.on_no_route(msg)

    HURT_PICK_PCT = 50       # a run of rooms that hurts for at least this % of your max HP (and past the hang-up line)
    HURT_PICK_EXTRA = 120    # …and a way round that's at most this many rooms more, and not over twice as long

    def _hurt_choice(self, here, target, route, ask, have=None):
        """0.8.224.2 (Dan: "if there's a much easier route and the route is considered dangerous maybe a prompt that lets
        them pick the route"). Nothing is ever refused for rooms that hurt. Only when the way has a run that could do
        more than half your max HP and past your hang-up line, and a way round that hurts at most a quarter as much and
        isn't a huge detour: 'Yes = the short way through them / No = the safe way round' — no answer, or nobody to ask
        (an errand, a member's @goto): the safe way round. Otherwise the way as planned."""
        if not route or isinstance(target, (set, frozenset)):
            return route
        w = self.s.world
        try:
            hp = int((w.char or {}).get("max_hp") or 0)
            if hp <= 0:
                return route
            st_ = w.hurt_stretches(route, have)
            worst = max((d for _r, d in st_), default=0)
            if worst < hp * self.HURT_PICK_PCT / 100 or worst < w.stretch_limit():
                return route
            dmg = sum(d for _r, d in st_)
            alt = w.safe_round(tuple(here), tuple(target), level=self.route_level(),
                               have=have if have is not None else (self.held_items() or set()),
                               avoid=self.avoid_set() or None)
            if alt:
                # (0.8.224.2, review: the safe way gets plan_route's own boss / party-carry checks too)
                alt = self._party_carry_way(here, target, self._boss_free_route(here, target, alt))
                if alt and set(self._carry_short(alt)) - set(self._carry_short(route)):
                    alt = None
                held_ = set(self.held_items() or ())    # (review: with every item, a key door read as open)
                if alt and any(getattr(ex, "kind", None) in ("door", "key") and w.door_beaten(ex, held_) is False
                               for ex in alt) and not any(getattr(ex, "kind", None) in ("door", "key")
                                                          and w.door_beaten(ex, held_) is False for ex in route):
                    alt = None                       # (0.8.225, walks: a door the party can't open → a 1% key farm)
            if not alt:
                return route
            adm = sum(d for _r, d in w.hurt_stretches(alt, have))
            if adm > dmg / 4 or len(alt) > 2 * len(route) or len(alt) - len(route) > self.HURT_PICK_EXTRA:
                return route
        except Exception as ex:
            self.log(f"Routing: rooms-that-hurt check skipped ({ex})")
            return route
        rooms = max(st_, key=lambda t: t[1])[0]
        text = f"{len(rooms)} rooms in a row that hurt (up to {worst} damage; {w._hp_whose()} max HP is {hp})"
        ok = False
        mem = self.__dict__.setdefault("_hurt_pick_ans", {})
        old = mem.get(tuple(target))
        if old and time.time() - old[1] < 3 * 3600:
            return route if old[0] else alt          # (0.8.225, #5: asked already — not again on every re-plan)
        if ask is not None:
            try:
                ok = bool(ask(len(route), len(alt), text, "hurtpick"))
            except TypeError:
                ok = bool(ask(len(route), len(alt), text))
            except Exception:
                ok = False
        if ask is not None:
            mem[tuple(target)] = (ok, time.time())
        if ok:
            self.log(f"Routing: the short way through {text} ({len(route)} steps) — you said yes")
            return route
        self.log(f"Routing: the safe way round {text} — {len(alt)} steps, {len(alt) - len(route)} more"
                 + (" (you said no or didn't answer)" if ask is not None else " (nobody to ask)"))
        return alt

    def _stretch_counter(self, sb):
        """0.8.224 (Dan): the cheapest shop-sold item that stops every room spell in the blocking run (swamp boots in
        the bog, a fur cape on the icy path) and that you don't carry — (item, price in copper, name) or None. Not
        when the limit is a follower's max HP: one bought by the leader doesn't help them."""
        w = self.s.world
        if (w.char or {}).get("max_hp_who"):
            return None
        from .hazards import counters, shop_price
        rs = getattr(w, "room_spells", None) or {}
        spells = {rs.get(tuple(r)) for r in (sb[0] if sb else ())} - {None}
        if not spells:
            return None
        held = self.held_items() or set()
        best = None
        common = None
        for sp in spells:
            cs = set(counters(w, sp))
            if cs & held:
                continue
            common = cs if common is None else (common & cs)
        for c in sorted(common or ()):
            p = shop_price(self, c)
            if p is not None and (best is None or p < best[1]):
                best = (c, p, w.item_name(c))
        return best

    def _ask_counter(self, target, sb, cn, ask) -> bool:
        """'… swamp boots (25 gold in a shop) stop those rooms — fetch one first and go?' Yes: the item counts as carried
        for this Go to, and the walk's needed-items check buys it on the way (3 hours)."""
        if ask is None:
            return False
        w = self.s.world
        rooms, dmg = sb
        c, p, nm = cn
        text = (f"The way to {target[0]}/{target[1]} goes through {len(rooms)} rooms that hurt (up to {dmg} damage, more "
                f"than your whole max HP). {nm} ({p // 100:,} gold in a shop) would stop them — fetch one first")
        try:
            ok = bool(ask(len(rooms), None, text, "hurt"))
        except TypeError:
            ok = bool(ask(len(rooms), None, text + "?"))
        except Exception:
            ok = False
        if not ok:
            return False
        w.stretch_counter = {**(getattr(w, "stretch_counter", None) or {}), tuple(target): c}
        self._counter_buy = {"item": c, "target": tuple(target), "t": time.time()}
        w.forget_routes()
        self.log(f"Routing: fetching {nm} first for the rooms that hurt on the way to {target[0]}/{target[1]} (you said yes)")
        return True

    def _boxed_in(self, here, limit=150) -> bool:
        """Fewer than `limit` rooms lead on from here at all on the map (any exit, no rules): a ship, a cell."""
        w = self.s.world
        seen, todo = {tuple(here)}, [tuple(here)]
        while todo and len(seen) < limit:
            r = w.rooms.get(todo.pop())
            for ex in (r.exits.values() if r else ()):
                to = tuple(ex.to) if getattr(ex, "to", None) else None
                if to and to in w.rooms and to not in seen:
                    seen.add(to)
                    todo.append(to)
        return len(seen) < limit

    def _no_go(self, target, msg) -> bool:
        """A Go to that isn't setting off, and why: logged, alerted, and popped up only for your own Go to."""
        self.log(msg)
        self.status = "Not going — see the log"
        self.no_route_msg = msg
        self.s.on_alert(msg)
        gu = getattr(self, "_goto_by_user", None)
        if gu and not isinstance(target, (set, frozenset)) and gu[0] == tuple(target) and time.time() - gu[1] < 600:
            self.s.on_no_route(msg)
        return False

    def _door_power_unknown(self, route) -> bool:
        """A locked door on the way that picklocks / strength decide, and yours aren't read yet ('st')."""
        if self.door_power() is not None:
            return False
        w = self.s.world
        for ex in route or ():
            if ex.kind not in ("door", "key") or ex.action_cmds():
                continue
            m = re.search(r"\[(?:or\s+)?(\d+)\s+picklocks", ex.etype or "", re.I)
            if m and int(m.group(1)) < 1000:
                need = w.exit_need(ex) if ex.kind == "key" else None
                if need and need[0] in (self.held_items() or ()):
                    continue                         # (the key's in hand)
                return True
        return False

    def _hp_unknown(self, route, here=None) -> bool:
        """Your real max HP not read yet ('st'), and a trap or room on the way could do the max HP the prompt has shown
        (regr2 #1: with the max-HP wall waiting for 'st', an L8 walked into the White Forest and hung up)."""
        st = self.st
        if getattr(st, "max_hp_read", True):
            return False
        w, hp = self.s.world, int(st.max_hp or 0)
        held = self.held_items() or set()
        for ex in route or ():
            d = 0
            if ex.kind == "trap":
                m = w.TRAP_RE.search(ex.etype or "")
                d = int(m.group(1)) if m else 0
            if ex.to in (getattr(w, "room_spells", None) or {}):
                d = max(d, w.room_damage(ex.to, held))
            if d and (hp <= 0 or d >= hp):
                return True
        if hp > 0 and any(dmg >= hp for _r, dmg in w.hurt_stretches(route, held)):
            return True                              # (0.8.223: a stretch of rooms that hurt, over the prompt's max HP)
        # (…or on the way back out: with max HP unread the way-out check counts a 600-damage trap as a way out — an L30
        #  warrior was stranded in the Large Cave, 17/3445: regr3 #1)
        if here and route and hp > 0:
            saved = w.char
            try:
                with w._plan_lock:
                    w.char = dict(saved or {}, max_hp=hp)
                    pk = w.pocket(tuple(route[-1].to), level=self.route_level(), have=set(self._door_have()), cap=3000)
            except Exception:
                pk = None
            finally:
                w.char = saved
            if pk is not None and tuple(here) not in pk:
                return True
        return False

    def _out_unknown(self, here, route) -> bool:
        """The way back out of where a Go to ends depends on a door your picklocks / strength decide, not read yet."""
        w = self.s.world
        try:
            with w._plan_lock:
                dest, have = tuple(route[-1].to), set(self._door_have())
                pk = w.pocket(dest, level=self.route_level(), have=have, cap=3000, unknown_walls=True)
                if pk is None or tuple(here) in pk:
                    return False
                # (only when the stats could change the answer: with those doors open there IS a way out — not a
                #  '1000' door or a room MME shows no way out of, which no 'st' helps; m12pyr L2)
                pk2 = w.pocket(dest, level=self.route_level(), have=have, cap=3000)
        except Exception:
            return False
        return pk2 is None or tuple(here) in pk2

    def _round_stuck(self, here, target, route, ask):
        """A way to target without the '1000' doors on `route`, planned as the keyed route plans (keys fetched, doors
        picked / bashed): the route, or None."""
        if not (self.cfg.auto_get_items or self.cfg.bash_key_doors) or isinstance(target, (set, frozenset)):
            return None
        w = self.s.world
        stuck = {id(ex) for ex in route if w.stuck_door(ex)}
        saved = getattr(w, "shut_doors", None)
        w.shut_doors = set(saved or ()) | stuck
        w.forget_routes()
        try:
            alt = self.keyed_route(here, target, ask)
        except Exception:
            alt = None
        finally:
            w.shut_doors = saved if saved is not None else set()
            w.forget_routes()
        if alt and not any(w.stuck_door(ex) for ex in alt):
            return alt
        return None

    def _goto_check(self, here, target, route, then, ask):
        """0.8.222 (Dan's picks from the 11-20 bug hunt), just before a Go to sets off. None = go; otherwise goto()'s
        answer: True = parked for 'st', False = not going (the reason logged and alerted)."""
        w = self.s.world
        self._goto_out = set()
        if not route or not here:
            return None
        dest = tuple(route[-1].to)
        rr = w.room(dest)
        where = f"{dest[0]}/{dest[1]} {rr.name}" if rr else f"{dest[0]}/{dest[1]}"
        # the only way is a '1000' door nobody at any level opens: say so now, don't try it 40 times (regress #3: a
        # level-30 warrior at 15/731 NE on the way to the Throne Room 15/416)
        prev = tuple(here)
        for ex in route:
            if w.stuck_door(ex):
                alt = self._round_stuck(here, target, route, ask)
                if alt:
                    # another way in that a key or your picklocks open (m1315 R5: the Dark-Elf Castle 8/560 — dive the
                    # moat, then 8/633 D with the moldy key or 251 picklocks — not the '1000' door at 8/559 S)
                    self._goto_alt = alt
                    return self._goto_check(here, target, alt, then, ask)
                r_ = w.room(prev)
                op = w.DOOR_OPENERS.get((tuple(ex.to), ex.dir))
                return self._no_go(target, (
                    f"Not going to {where}: the only way is the {DIR_WORDS.get(ex.dir, ex.dir).lower()} door in "
                    f"{r_.name if r_ else 'a room'} ({prev[0]}/{prev[1]}, {(ex.etype or '').strip()}) — nobody at any "
                    + (f"level can pick or bash it; the game opens it with {op}, which MudPilot doesn't do yet — "
                       f"open it by hand, then Go to again" if op else
                       "level can pick or bash it, and nothing MudPilot knows opens it")))
            prev = tuple(ex.to)
        # (after the '1000' check: no stats open those — M14B-4)
        # a locked door on the way and your picklocks / strength not read yet: 'st' first, a few seconds (walk_D2: one
        # walk went 135 rooms to the Brynhall door before finding it couldn't open it)
        if self.s.telnet.connected and ((self.door_power() is None and (self._door_power_unknown(route) or
                self._out_unknown(here, route))) or self._hp_unknown(route, here)) and self.ready("goto_st", 30):
            self._pending_abil = (target, then, ask, time.time())
            self.log("Go to: " + ("the way goes through a locked door and your picklocks / strength aren't known yet"
                                  if self.door_power() is None and not self._hp_unknown(route, here) else
                                  "a trap or room on the way could do your whole max HP, and that isn't read yet")
                     + " — checking 'st' first")
            self.status = "Checking your stats (st) before routing…"
            self.send("st")
            return True
        # once there, a way back out this character can use (walk_D2 D2-2: Stone Barracks 14/6217 and 14/6229, Manor
        # Stables, Ruined Manor — in by a plain exit, out only by one-sided doors nobody could open). Doors nobody can
        # open count as walls; ones beyond your picklocks / strength only when there's nobody to ask
        # (keys and items count as the Go to's own planning counts them — fetched when MudPilot fetches keys; this
        #  check is about doors nobody can open)
        held_ = set(self.held_items() or ())
        # (keys count as fetched, as Go to plans them — but not a rope / harness-style item an exit needs you to carry,
        #  unless you have it or the way in needs it: once inside you can't go and buy one — m12 #2, the low character
        #  in the Stone Tunnel / Webbed Cave pocket 1/1542, whose only way out is the rope exit)
        have = set(self._door_have()) - (set(w.carry_item_set()) - held_)
        # (0.8.223, Dan — m149 R2: a key you'd have to fetch from outside doesn't count for the way back out — a thief
        #  picked the jail cell's 101 door in and couldn't pick the 151 door out; the jail key drops outside)
        keys_ = self._key_items() - held_
        have -= keys_
        came, prev = set(), tuple(here)
        for ex in route:
            need = w.exit_need(ex) if ex.kind in ("key", "item") else None
            if need and not (ex.kind == "key" and need[0] not in held_ and w.door_beaten(ex, set()) is True):
                have.add(need[0])                    # (fetched for the way in: in hand for the way out too — not
                                                     #  when the walk picks / bashes that door instead)
            have |= set(ex.action_items() or ()) | set((getattr(ex, "req", None) or {}).get("items") or ())
            if ex.kind in ("door", "key") and (w.door_beaten(ex, have) is False or
                                                (tuple(ex.to), ex.dir) in w.OPENS_ANYWAY):
                # (0.8.223, regr222 #3: a key door's other side typed as a plain locked door — Fiery Lair, Molten River —
                #  opens with the same key: worlddb.door_beaten / key_twin, not this)
                # (the way in is already a door beyond the party — said yes to, or the walk tries it: back out through
                #  it is no worse. A door we CAN open in, with a different one out — Stone Barracks — isn't this)
                came.add((tuple(ex.to), prev))
            prev = tuple(ex.to)
        try:
            with w._plan_lock:
                pk = w.pocket(dest, level=self.route_level(), have=have, asked=ask is not None, cap=3000,
                              allow=frozenset(came))
                for _ in range(4):
                    # a key whose source is inside where you'd be (the statue key past the orb door): to be had there
                    if pk is None or tuple(here) in pk:
                        break
                    more = set()
                    for k in pk:
                        for ex in w.rooms[k].exits.values():
                            nd = w.exit_need(ex) if ex.kind == "key" and ex.to not in pk else None
                            if nd and nd[0] in keys_ and nd[0] not in have and self._key_sources(nd[0]) & pk:
                                more.add(nd[0])
                    if not more:
                        break
                    have |= more
                    pk = w.pocket(dest, level=self.route_level(), have=have, asked=ask is not None, cap=3000,
                                  allow=frozenset(came))
        except Exception as ex_:
            self.log(f"Go to: couldn't check the way back out ({ex_})")
            pk = None
        if pk is not None and tuple(here) not in pk:
            # already in a dead end yourself, and the target's in the same one: going there makes nothing worse (m1617
            # #2: a Go to 9 rooms on inside the Mausoleum, 17/2202 → 17/2205, was refused)
            try:
                with w._plan_lock:
                    pk_here = w.pocket(tuple(here), level=self.route_level(), have=have, asked=ask is not None,
                                       cap=3000, allow=frozenset(came))
            except Exception:
                pk_here = None
            if pk_here is not None and dest in pk_here:
                pk = None
        if pk is not None and tuple(here) not in pk:
            # only when it's the doors that shut it in (Dan's rule): with every door open, still no way back — MME shows
            # no way out (Ozrinom's 17/2243, the Tomb of the Pharaoh 12/2250), sea rooms round an island — that's the
            # map, not this character; it walks there as before (m12pyr #1, m1617 #5, M14B-2)
            try:
                with w._plan_lock:
                    pk_open = w.pocket(dest, level=self.route_level(), have=have, asked=ask is not None, cap=3000,
                                       allow=frozenset(came), doors_open=True)
            except Exception:
                pk_open = None
            if pk_open is not None and tuple(here) not in pk_open:
                pk = None
        if pk is not None and tuple(here) not in pk and self.cfg.auto_get_items and self.cfg.check_needed_items:
            # (0.8.223: the way back out needs a carried item a shop sells — a rope to climb out of Dark-Elf City's Large
            #  Hole, 8/460 U: buy it first, as the way in's items are, instead of refusing. Once inside you can't —
            #  m12 #2 — which is why it's fetched before setting off)
            buy = set()
            for k in pk:
                for ex in w.rooms[k].exits.values():
                    nd = w.exit_need(ex) if ex.kind == "item" and ex.to not in pk else None
                    if nd and not nd[1] and nd[0] not in held_ and \
                            (self.errands.source_for(nd[0]) or {}).get("kind") == "shop":
                        buy.add(nd[0])
                    elif ex.to not in pk and ex.to in w.rooms and (getattr(ex, "req", None) or {}).get("items"):
                        # (pathing_stock 12-20: Pit Bottom 7/1524's only way out is 'climb hole' — a room command that
                        #  needs a rope and grapple; it was refused "which you don't carry" while an item exit's rope
                        #  was bought first)
                        its = {int(i) for i in ex.req["items"]} - set(held_)
                        if its and all((self.errands.source_for(i) or {}).get("kind") == "shop" for i in its):
                            buy |= its
            if buy:
                try:
                    with w._plan_lock:
                        pk2 = w.pocket(dest, level=self.route_level(), have=have | buy, asked=ask is not None,
                                       cap=3000, allow=frozenset(came))
                except Exception:
                    pk2 = set()
                if pk2 is None or tuple(here) in pk2:
                    self._goto_out = buy
                    self.log(f"Go to: the way back out of {where} needs {', '.join(w.item_name(n) for n in sorted(buy))}"
                             f" — getting it first")
                    return None
        if pk is not None and tuple(here) not in pk:
            outs, hurts = [], []
            for k in sorted(pk):
                for ex in w.rooms[k].exits.values():
                    if ex.to not in pk and ex.to in w.rooms and ex.kind in ("door", "key"):
                        outs.append(f"{DIR_WORDS.get(ex.dir, ex.dir).lower()} of {k[0]}/{k[1]} "
                                    f"({(ex.etype or 'a door').strip()})")
                    elif ex.to not in pk and ex.to in w.rooms and ex.kind == "item":
                        need = w.exit_need(ex)
                        if need and not need[1]:
                            hurts.append(f"{DIR_WORDS.get(ex.dir, ex.dir).lower()} of {k[0]}/{k[1]} (needs "
                                         f"{w.item_name(need[0])}, which you don't carry)")
                    elif ex.to not in pk and ex.to in w.rooms and (getattr(ex, "req", None) or {}).get("items"):
                        its = [w.item_name(int(i)) for i in ex.req["items"] if int(i) not in have]
                        if its:
                            hurts.append(f"'{ex.text_command or ex.dir}' in {k[0]}/{k[1]} (needs {', '.join(its)}, "
                                         f"which you don't carry)")
                    elif ex.to not in pk and ex.to in w.rooms:
                        hw = w.hp_wall(ex, have)
                        if hw:
                            hurts.append(f"{DIR_WORDS.get(ex.dir, ex.dir).lower()} of {k[0]}/{k[1]} (up to {hw} "
                                         f"damage)")
            msg = (f"Not going to {where}: once there, there's no way back out this character can use"
                   + (" — the ways out are doors nobody in the party can open: " + "; ".join(outs[:3]) if outs else
                      "") + (" (nobody's here to ask about trying them)" if outs and ask is None else "")
                   + ((" — " if not outs else "; and ") + "the other ways out: " + "; ".join(hurts[:3])
                      if hurts else ""))
            return self._no_go(target, msg)
        return None

    def _key_items(self) -> set:
        """Every item a key door ('Key: N') needs."""
        w = self.s.world
        c = w.__dict__.get("_key_items_c")
        if c is None:
            c = set()
            for r in w.rooms.values():
                for ex in r.exits.values():
                    if ex.kind == "key":
                        nd = w.exit_need(ex)
                        if nd:
                            c.add(nd[0])
            w._key_items_c = c = frozenset(c)
        return set(c)

    def _key_sources(self, num) -> set:
        """Rooms an item can be had in (MME 'obtained': its shops, the monsters that drop it, where it lies)."""
        w = self.s.world
        g = (w.gear.get(num) if getattr(w, "gear", None) else None) or {}
        out = set()
        for m in re.finditer(r"(Shop|Monster) #(\d+)", g.get("obtained", "") or ""):
            if m.group(1) == "Shop":
                out |= {tuple(r) for r in (w.shops.get(int(m.group(2)), {}).get("rooms") or [])}
            else:
                out |= {tuple(r) for r in ((w.monsters.get(int(m.group(2))) or {}).get("spawn_rooms") or [])}
        for rm, items in (getattr(w, "room_items", None) or {}).items():
            if num in (items or ()):
                out.add(tuple(rm))
        return out

    def _bank_way(self, here, target, then, ask) -> bool:
        """0.8.222 (Dan, 11-20 bug hunt): the only thing in the way is a toll or a fare your cash won't cover —
        MudPilot doesn't know your bank balance, so plan as if the bank has it and go there first, the way bank runs
        for items work (an empty account: the withdraw comes back short and the Go to says no route). True = off."""
        cfg, st = self.cfg, self.st
        tr = getattr(self.s, "trips", None)
        if tr is None or tr.trip or not cfg.toll_bank_run or st.wealth is None or isinstance(target, (set, frozenset)):
            return False
        w = self.s.world
        # (0.8.224 speed — w1617: the bare search below still cost ~2.5 s on every no-route Go to. No toll or fare on
        #  the whole map over the cash you carry: money can't be what's in the way)
        tolls = w.__dict__.get("_toll_exits")
        if tolls is None:
            tolls = []
            for r_ in w.rooms.values():
                for ex in r_.exits.values():
                    m = w.TOLL_RE.search(ex.etype or "") if ex.kind == "toll" else None
                    pr = int(m.group(1)) if m else int((getattr(ex, "req", None) or {}).get("price") or 0)
                    if pr:
                        tolls.append((pr, tuple(ex.to)))
            w._toll_exits = tolls
        dear = {to for pr, to in tolls if pr > (st.wealth or 0)}
        if not dear:
            return False
        try:
            if not (dear & w.leads_to(target)):
                return False                     # (none of them leads on towards the target at all)
        except Exception:
            pass
        # (0.8.223 speed, regr2 #5 / regr3 #3: one bare search first — every item, money no object. No way even so, or
        #  a way with no toll or fare on it: the money isn't what's in the way, so skip the whole plan below)
        try:
            saved = w.char
            with w._plan_lock:
                try:
                    w.char = dict(saved or {}, wealth=10 ** 12)
                    bare = w.route(here, target, level=self.route_level(), have=self.plan_items(target))
                finally:
                    w.char = saved
            if bare is None or not any(ex.kind == "toll" or (getattr(ex, "req", None) or {}).get("price")
                                       for ex in bare):
                return False
        except Exception:
            pass
        self._bank_plan = True
        try:
            route = self.plan_route(here, target, ask)
        except Exception:
            route = None
        finally:
            self._bank_plan = False
            try:
                self.s.route_char()
            except Exception:
                pass
        if not route:
            return False
        r = w.room(target)
        mp = path_from_route(w, here, route, name=f"Go to {target[0]}/{target[1]} {r.name}")
        need = self.path_toll(mp)
        if need <= (st.wealth or 0):
            return False                             # (it wasn't the money in the way)
        self._goto_alt = None
        chk = self._goto_check(here, target, route, then, ask)
        if chk is not None:
            # (the same checks as any Go to before the bank run, not after it — flags2 #2: withdrew 2M for the
            #  Blackwater fare, then the Go to was refused anyway)
            self._bank_no = chk is False
            return True
        if not tr.withdraw_for(mp, False, need - (st.wealth or 0), why="the tolls / fares"):
            return False
        t = tr.trip
        if t is not None:
            t["goto"], t["then"] = tuple(target), then
        return True

    CALL_OFF_SECS = 120

    def drop_parked(self):
        """Forget every Go to that's waiting to go — on 'i', 'abil', 'who', the room — and make one still being worked
        out on the planner's thread never start (Fable review, 2026-11-11: Stop during 'Calculating route…' or
        'Checking your inventory…' and it walked off seconds later)."""
        self._pending_goto = self._pending_abil = None
        self._goto_retry = self._await_inv = self._goto_after_who = None
        if getattr(self, "partyflags", None) is not None:
            # (pyramid party sim, 2026-12-01: a quest-flag question left over from the start of the trip — the errand
            #  had set off anyway — fired on Revolution's @stop and walked the old 278-step Go to 12/2005 from the
            #  desert; the key errand's 'then on to 12/2085' was lost and the party stood at the key)
            self.partyflags.asking = None
        if (getattr(self, "_boat", None) or {}).get("goto"):
            self._boat = None                        # (a Go to waiting for the ship to land)
        rq = getattr(getattr(self.s, "remote", None), "_route_q", None)
        if rq and getattr(self, "_planning", False):
            # (threads hunt 12-20) a remote @goto's 'take X? y or n' holds the planner's thread up to 90 s: after the
            # Stop button (or a loop picked, a move typed) that plan won't go anyway — No now, as @stop already did,
            # so Rego / your next Go to aren't 'Calculating route' for a minute and a half
            rq["v"] = False
            rq["ev"].set()
        self._stop_seq = getattr(self, "_stop_seq", 0) + 1

    def user_walk(self):
        """You picked a loop or path: whatever was parked or still being worked out (a Rego, an errand's Go to)
        never starts, and Rego won't go back to it (Dan, 2026-12-05: a Rego still planning 'Go to 13/13' came back a
        second after the Tidepool loop was picked and sent the party off for a runic key instead)."""
        self.drop_parked()
        self.resume = None
        if getattr(self, "errands", None) is not None and self.errands.active:
            self.errands.cancel("Errand dropped — your loop takes over")

    def parked(self) -> bool:
        """A Go to waiting to go on (an answer to 'i', 'abil' or 'who', the room, or the planner's thread)."""
        return bool(getattr(self, "_planning", False) or any(
            getattr(self, n, None) for n in ("_pending_goto", "_pending_abil", "_goto_retry", "_await_inv",
                                             "_goto_after_who"))) or bool((getattr(self, "_boat", None) or {}).get("goto"))

    def _stopped_since(self, seq0) -> bool:
        if getattr(self, "_stop_seq", 0) == seq0:
            return False
        self.log("Go to: stopped while it was being worked out — not going")
        return True

    def call_off_goto(self, target, why: str):
        """A Go to nobody needs any more (a party member's @comeback, and they're back): stop it if it's walking,
        and make sure one still being worked out on the planner's thread — or waiting on 'i' / 'abil' — never
        starts (Dan, 2026-11-11: Revolution's @comeback was called off while it was still planning; flung out of the
        Dao Lord's room, it then searched the whole map twice and popped up 'No walkable route')."""
        target = tuple(target)
        self._called_off = (target, time.time(), why)
        for attr in ("_pending_goto", "_pending_abil"):
            p = getattr(self, attr, None)
            if p and not isinstance(p[0], (set, frozenset)) and tuple(p[0]) == target:
                setattr(self, attr, None)
        gr = getattr(self, "_goto_retry", None)
        if gr and tuple(gr["args"][0]) == target:
            self._goto_retry = None
        gw = getattr(self, "_goto_after_who", None)
        if gw and tuple(gw[0]) == target:
            self._goto_after_who = None
        aw = getattr(self, "_await_inv", None)
        if aw and aw[0] is not None and aw[0].title.startswith("Go to ") and                 getattr(self, "_goto_target", None) == target:
            self._await_inv = None                   # waiting on 'i' before setting off: it never sets off
        if self.walking and self.path and self.path.title.startswith("Go to ") and                 getattr(self, "_goto_target", None) == target:
            self.stop(f"Stopped: {why}")

    def called_off(self, target) -> bool:
        co = getattr(self, "_called_off", None)
        if not co or isinstance(target, (set, frozenset)) or tuple(target) != co[0]:
            return False
        if time.time() - co[1] > self.CALL_OFF_SECS:
            self._called_off = None
            return False
        if self.ready(f"calledoff{co[0]}", 30):
            self.log(f"Go to {co[0][0]}/{co[0][1]} called off — {co[2]}")
        self.status = "Idle"
        return True

    def _lap_stop_here(self) -> bool:
        """'Stop after this lap' (phone page, Dan 2026-12-08): the lap's done — stop in the first room that isn't a
        lair, so nothing spawns on the party while it stands there. Rego carries the loop on."""
        st = self.st
        if st.in_combat or not st.room or st.pending:
            return False
        r = self.s.world.room(st.room)
        if r is not None and getattr(r, "lair", None):
            return False
        self.stop_after_lap = ""
        self.stop("Stopped by you — lap done (Rego carries on)")
        self.log(f"Stopped after the lap, as asked (lap {self.laps}) — Rego carries the loop on")
        return True

    def stop(self, why="Stopped"):
        fo_ = getattr(self, "feelout", None)
        if fo_ is not None and fo_.active and not str(why).startswith("Stopped: Go to"):
            fo_.stop()
        mg = getattr(self.s, "multigoto", None)
        if mg is not None:
            mg.note_stop(why)                        # (your Stop ends a Multi Go to too)
        qr = getattr(self.s, "questrun", None)
        if qr is not None:
            try:
                qr.note_stop(why)                    # (12-24: and a quest run)
            except Exception:
                pass
        self._route_warn_until = 0
        self._arrived_at = 0                         # (review 12-20 b: no fetching a member after the Go to — comeback._scattered)
        getattr(self, "holds", {}).pop("route warning", None)
        self._expect_dest = None                     # (a step in flight when stopped: not 'placed by the path' later)
        self._opening_dir = None
        lc = getattr(self.s, "lair_camp", None)
        if lc is not None:
            lc.note_stop(why)
        mf = getattr(self.s, "monfind", None)
        if mf is not None and not why.startswith("Stopped: searching for") and not why.startswith("Stopped: found"):
            mf.note_stop(why)          # your Stop / Hands off / a hang-up ends a Find monster search          # your Stop, a hang-up, Hands off, a death, Disconnect end Camp lairs (0.8.201)
        if getattr(self, "_guard_hunt", False):
            self._guard_hunt, self.hunt_target = False, None     # (the guard of a portal on the walk we stop)
        if why.startswith("Stopped by you") and not self.walking and (self.st.resting or self.cfg.auto_rest):
            # nothing walking to stop — it's the resting you want to stop (Buddy, 2026-10-29: Stop ×4 and it went on
            # 'Resting to full'): no auto rest for 2 minutes, so you can take over
            self._no_rest_until = time.time() + 120
            self._stop_norest = self._no_rest_until   # (a walk you start next ends it: start_path — m1315 R4)
            self._idle_rest = False
            why = "Stopped by you — not resting for 2 minutes"
        self._regoto_at = 0                          # nothing queued from this trip restarts it later
        if why.startswith("Stopped by you"):
            self.stop_after_lap = ""                 # (your Stop ends a 'stop after this lap' too)
        if why.startswith("Stopped by") and hasattr(self, "peruse"):
            self.peruse.stop()
        self.drop_parked()
        if hasattr(self, "x"):
            self.x.stop_roam()
            if why.startswith("Stopped by you"):
                self.x.stop_pvp()
        if why.startswith("Stopped by you"):
            # Dan, 2026-10-30: Buddy's @summon, then Stop — and Revolution set off for Buddy again the same second
            # (the rejoin), and again a minute later. Your Stop ends the chase: comeback, rejoin, all of it
            self._user_stop_at = time.time()
            cb = getattr(self.s, "comeback", None)
            chasing = [n for n in ([cb.fetch["name"]] if cb and cb.fetch else []) +
                       list(getattr(cb, "missing", {}) or {}) +
                       [((getattr(self.s, "_rejoin", None) or {}).get("leader"))] if n]
            if cb is not None:
                cb.fetch, cb.missing = None, {}
            self.s._rejoin = None
            tr_ = getattr(self.s, "trips", None)
            if tr_ is not None and tr_.trip:
                # (0.8.201, realm walk: Stop never ended a bank/shop trip — at the bank, or on its way, it finished
                #  by itself and its walk back hijacked the next Go to)
                tr_.reset("stopped")
                self.log("Trip: cancelled (you stopped it)")
            if chasing:
                self.log(f"Not going after {', '.join(dict.fromkeys(chasing))} any more (you stopped it)")
                # (Dan, 12-17: stopped once, the next minute's @comeback started it again) — their @comeback is
                #  ignored for a while; your own Go to / an invite still works
                cs = self.__dict__.setdefault("_cb_stopped", {})
                for n in chasing:
                    cs[n.lower()] = time.time()
        if self.walking and self.path and not self.path.title.startswith("Go to "):
            self.last_path, self.last_loop = self.path, self.loop
        if self.walking and self.path:
            # what Rego picks up again: a Go to (and the loop after it) or the loop/path itself
            self._resume_t = time.time()
            self.resume = {"path": self.path, "loop": self.loop, "after": self.after_goto,
                           "target": getattr(self, "_goto_target", None) if self.path.title.startswith("Go to ") else None}
        er = getattr(self.errands, "active", None) if hasattr(self, "errands") else None
        if er and er.get("then") and er["then"][0] is not None:
            # stopped on the way to fetch a key: Rego goes to where we were really going (it fetches the key again
            # if it's still needed). PVE, 2026-10-30: Stop/Rego on the golden lion key detour resumed only
            # 'Go to 12/2005', got the key and stood there — the Pharoah (12/2085) was forgotten
            mp_, lp_ = er["then"]
            self.resume = {"path": mp_, "loop": lp_, "after": er.get("after"), "target": er.get("target")}
        self._note_loop_spot()
        self.walking = False
        self.path = None
        self.detour = None
        self.after_goto = None
        self._boss_hold = None
        if not getattr(getattr(self.s, "bosshunt", None), "active", None):
            self._boss_ok = None                     # (Alt+R walked in for that walk, not for the rest of the session)
            self._boss_go = None
        if hasattr(self, "x"):
            self.x.waiting_on = []                   # nothing walking, nothing to wait for
            self.x._wait_since = 0.0
        if hasattr(self, "errands"):
            self.errands.cancel()
        if why.startswith(("Stopped:", "Not walking")) and "died" not in why:
            self.s.notify.send("stop", why)
        self.status = why
        self.set_mode("manual")
        self.log(why)

    def give_up(self, why, mp=None, after=None, target=None):
        """A walk that can't have what it needs (the party's rafts didn't get bought, no shop sells it, no cash)
        doesn't go: say why, and — a boss hunt, or a Go to with a loop to come back to — back to the loop instead
        of standing there. Nothing to go back to: stop with the reason (Dan, 2026-11-09: 'if whatever needs to
        happen doesn't… it just not go and state why'; Evolution walked to the Ancient Ruin with no rafts for the
        party, then stood after the crimson mist). True = went back to a loop."""
        er = getattr(self, "errands", None)
        if er is not None:
            er.cancel()
        now = time.time()
        again = now - getattr(self, "_gave_up_at", 0) < 90      # going back failed the same way: stop there
        self._gave_up_at = now
        bh = getattr(self.s, "bosshunt", None)
        if bh is not None and bh.active and not again:
            self.log(f"{why} — giving up the boss hunt")
            self.s.notify.send("stop", why)
            self.s.on_alert(why)
            bh._done("not going — the way needs what we couldn't get")
            return True
        back = after if isinstance(after, MPath) and not after.title.startswith("Go to ") else None
        if back is not None and (back is mp or again or
                                 (mp is not None and not str(getattr(mp, "title", "")).startswith("Go to "))):
            back = None                       # (the loop itself can't start: nothing to go back to)
        here = self.st.room
        if back is not None and target and not isinstance(target, (set, frozenset)) and back.steps and \
                back.steps[0].room == tuple(target) and not any(x.room == here for x in back.steps):
            back = None                       # the loop is where this Go to was going: no other way back to it
        if back is None:
            self.stop(why)
            self.no_route_msg = why                  # (0.8.225, walks: @goto said "walking to…", @status nothing)
            self.s.on_alert(why)
            self._own_goto_popup(target or getattr(self, "_goto_target", None) if mp is not None and
                                 str(getattr(mp, "title", "")).startswith("Go to ") else None, why)
            return False
        self.stop(f"{why} — back to {back.title} instead")
        self.s.on_alert(why)
        if here and back.resolved and back.steps and back.steps[0].room and not any(x.room == here for x in back.steps):
            # (worked out off the window's thread — HUNT_1123 #24; no way to its start: start it from here, as before)
            self.goto_bg(back.steps[0].room, then=back, done=lambda ok: ok or self.start_path(back, loop=True))
            return True
        self.start_path(back, loop=True)
        return True

    def _idle_here(self) -> bool:
        """Nothing going on: not walking, resting, fighting or planning a route, no monsters here, the room known."""
        st = self.st
        # (hunt 12-20 live_party: stopped after a sys goto escape, sitting at full HP/mana with '(Resting)' still on
        #  the prompt — Miserable sent 'l' every 6 s for three hours. Resting with nothing left to regain is idle)
        topped = bool(st.resting and not self.walking and st.max_hp and st.hp is not None and st.hp >= st.max_hp
                      and (not st.max_ma or (st.ma is not None and st.ma >= st.max_ma)))
        if self.walking or (st.resting and not topped) or st.in_combat or getattr(self, "_planning", False) \
                or not st.room:
            return False
        if st.view and st.view.monsters:
            # (Dan, 12-16: standing by a boss it won't touch — the aged titan in the Throne Room, a party member's
            #  kai topping up — it sent 'l' every 6 s for minutes. Only a monster we'd fight keeps the room busy;
            #  one that attacks says so by itself)
            try:
                if self.attackable():
                    return False
            except Exception:
                return False
        if getattr(self, "_rego_retry", None):
            return False
        return True

    def idle_text(self) -> str:
        """'Idle', or why we're parked and that Rego carries on (Dan, 2026-10-30: Revolution sat 'Idle' a long
        while, stopped by a follower's @stop, with nothing saying so)."""
        r = getattr(self, "resume", None)
        fl = getattr(getattr(self, "x", None), "_following", None)
        if fl:
            # following someone: their walk is ours, and Rego won't carry on a trip of our own (rego()). Dan,
            # 2026-11-16: Revolution PVE, back in Evolution's party, still said "Stopped (before the restart)" an
            # hour later — and the health watch took it for a stuck character
            return f"Following {fl}"
        if not r:
            return "Idle"
        what = (f"to {r['target'][0]}/{r['target'][1]}" if r.get("target") else
                f"'{r['path'].title}'" if r.get("path") is not None else "")
        note = getattr(self, "stop_note", "") or "stopped"
        return f"Stopped ({note}) — Rego carries on {what}".strip()

    def rego(self) -> bool:
        """Carry on with whatever was running when you stopped (MegaMUD's Rego)."""
        if self.dead_blocked("carrying on (Rego)"):
            return False
        if not getattr(self, "_no_locate", False):  # (a board with no 'pro' at all stays off — stock, 2026-11-29)
            self._locate_failed = 0              # Rego: give 'pro' another go if it had been given up on
        r = getattr(self, "resume", None)        # (even with nothing to carry on — bug hunt 11-29)
        if not r:
            return False
        leader = getattr(self.x, "_following", None) if hasattr(self, "x") else None
        if leader:
            # following someone: they walk, we follow — a Rego (ours or their @rego) mustn't send us off on our
            # own old trip
            self.resume = None
            self.log(f"Rego: following {leader} — not carrying on a trip of my own")
            return False
        if not self.st.room and not getattr(self, "_rego_retry", None):
            # just back in, the room not known yet (Miserable PVE, 2026-11-06: 'Can't route: current room unknown',
            # the room confirmed 2 s later, the Go to never carried on): look, and Rego again once we know
            self._rego_retry = time.time()
            self.log("Rego: finding out where we are first")
            self.send("")
            return True
        self._rego_retry = None
        self.resume = None
        self.stop_note = ""
        if getattr(self, "_too_strong", None) and self._user_started():
            self._forget_too_strong("Rego")
        ts_ = getattr(self, "_trap_stopped", None)
        if ts_ and self._user_started():
            self._trap_go, self._trap_stopped = (ts_, time.time()), None     # (#57: your Rego walks into that trap)
            self.log("Rego: walking through the trap it stopped for")
        if r.get("target"):
            self.log("Rego: carrying on to where we were going")
            return self._rego_goto(r, r["target"], r.get("after"))
        mp = r["path"]
        self.log(f"Rego: {mp.title}")
        here = self.st.room
        if here and mp.resolved and mp.steps and mp.steps[0].room and not any(x.room == here for x in mp.steps):
            return self._rego_goto(r, mp.steps[0].room, mp)
        self.start_path(mp, loop=r.get("loop"))
        return True

    def _rego_goto(self, r, target, then) -> bool:
        """Rego's Go to. With the window it's worked out on the route planner's thread (goto_bg) — Rego, @rego and
        the reconnect's carry-on froze the window 2-8 s each (freeze hunt 12-01: ~33 s, Buddy / PVE / party). Rego
        stays armed until the walk sets off (start_path clears it), so a Go to that can't go — or a Stop while it's
        worked out — leaves it to try again, as before. True = on its way (or being worked out)."""
        if getattr(self.s, "tk_after", None) is None or                 (getattr(self, "_planning", False) and not getattr(self, "_pilot_plan", False)):
            ok = bool(self.goto(target, then=then))  # (another Go to being worked out: goto() says so, as before)
            if not ok and not self.walking:
                self.resume = r                      # it didn't go (still planning, no route yet): Rego can try again
            return ok
        self.resume = r

        def went(ok):
            if ok and self.resume is r:
                self.resume = None                   # (it said yes — waiting on 'i' / 'abil' first: as before)
        self.goto_bg(target, then=then, done=went)
        return True

    # ---------------------------------------------------------- per tick
    def _account(self, now):
        """Where the time goes (fighting / walking / resting / waiting / idle) — logged every 10 min,
        plus how long we sit in a room before taking the next step."""
        st = self.st
        last = getattr(self, "_acct_t", None)
        self._acct_t = now
        if last is None or now - last > 5:
            return
        if not hasattr(self, "acct"):
            self.acct, self.step_gaps, self._acct_since = {}, [], now
            from . import selfmon
            selfmon.cpu_pct()                        # (starts the CPU clocks for the first "Last 10 min" line)
            selfmon.pc_cpu_pct()
        if st.in_combat:
            b = "fighting"
        elif st.resting or st.meditating:
            b = "resting"
        elif self.walking and st.pending:
            b = "moving"
        elif self.walking and (self.s.remote.holding() or self.x.waiting_on or
                               str(self.status).startswith(("Waiting", "Holding"))):
            b = "waiting on party"
        elif self.walking:
            b = "in a room, between steps"
        else:
            b = "not walking"
        self.acct[b] = self.acct.get(b, 0) + (now - last)
        lf = getattr(self, "_lag_from", None)
        if lf:
            v = st.view
            if v and st.view_seq > lf[1] and (v.t or 0) > lf[0]:
                self._lag_from = None
                if not st.in_combat and v.t - lf[0] < 10:
                    self.__dict__.setdefault("step_lags", []).append(v.t - lf[0])   # step sent → next room shown
            elif now - lf[0] > 10:
                self._lag_from = None
        if now - self._acct_since >= 600:
            tot = sum(self.acct.values()) or 1
            parts = ", ".join(f"{k} {v / tot:.0%}" for k, v in sorted(self.acct.items(), key=lambda kv: -kv[1]))
            gaps = sorted(self.step_gaps)
            gap = f" · room→next step median {gaps[len(gaps) // 2]:.1f}s" if gaps else ""
            lags = sorted(getattr(self, "step_lags", []))
            lag = lags[len(lags) // 2] if len(lags) >= 5 else None
            if lag is not None:
                gap += f" · step→room shown median {lag:.1f}s"
            try:
                from . import selfmon
                from . import __version__, config as _cfg
                # (12-18: CPU, memory, window stalls and the PC's own load — six on one mini PC felt slow; a row in
                #  data\perf.csv too, to compare across updates)
                use = selfmon.summary(None if getattr(self.s, "_no_log_file", False) else _cfg.DATA_DIR, __version__)
            except Exception:
                use = ""
            self.log(f"Last 10 min: {parts}{gap}{use}")
            self._lag_hint(lag, now)
            self.acct_summary = f"{parts}{gap}"
            self.rest_share = self.acct.get("resting", 0) / tot      # (0.8.228: the spell tuner weighs mana by it)
            self.acct, self.step_gaps, self._acct_since = {}, [], now
            if lag is not None:
                self._lag_last = lag                     # (_answer_secs: the last 10 minutes' figure until new ones)
            self.step_lags = []

    LAG_HINT_SECS = 1.5

    def _lag_hint(self, lag, now):
        """EXP_rbox 1 (11-29: Revolution and Evolution 'Medium' encumbered, 2.0 s a step against 1.2 s): once an hour
        at most, say so in the log when steps are slow and 'st' shows Medium/Heavy encumbrance. Log only."""
        enc = getattr(self.st, "enc", None)
        if lag is None or lag <= self.LAG_HINT_SECS or not enc or \
                str(enc[2]).lower() not in ("medium", "heavy"):
            return
        if now - getattr(self, "_lag_hint_at", 0) < 3600:
            return
        self._lag_hint_at = now
        self.log(f"Steps take {lag:.1f}s to show and you're {enc[2]} encumbered ({enc[3]}%) — carrying less "
                 f"(drop or bank heavy things) makes every step quicker")

    def tick(self):
        # (a Go to being worked out on another thread — bgplan.py — doesn't stop the rest: fighting, healing,
        # running still happen; only walking and new Go tos wait for it. Dan: locking up like that in PvP is
        # dangerous)
        st, cfg = self.st, self.cfg
        rr = getattr(self.s, "routerec", None)
        if rr is not None:
            rr.poll()                          # Record Path / Record Loop: a room change is a step
        was = getattr(self, "_auto_rest_was", None)
        self._auto_rest_was = bool(cfg.auto_rest)
        if cfg.auto_rest and was is False:
            # Rest off then back on (Dan, 12-08): "go ahead and proceed if it's above the rest trigger"
            self.skip_rest("you turned Rest back on", quiet=True)
        if getattr(self, "_rest_skip_force", None) is not None and st.in_combat:
            self._rest_skip_fight = True       # a ⏩ under the rest lines lasts until this fight's over (should_rest)
        if not self.s.telnet.connected or self.paused:
            return
        if not getattr(self, "_myst_hint_said", False):
            try:
                self.mystic_melee_hint()   # (12-17) costs a flag read once it has been said
            except Exception:
                self._myst_hint_said = True
        now = time.time()
        try:
            self.doorhelp.tick()
        except Exception as ex:
            self.doorhelp.job = None
            self.log(f"Door help stopped ({ex})")
        if getattr(self, "_wpn_swap_back", None):
            self._weapon_swap_back()
        if getattr(self, "_taken_off", None):
            self._rearm_after_taken_off(now)
        rc_ = getattr(self, "_remote_cast", None)
        if rc_ and rc_.get("retry_at") and now >= rc_["retry_at"]:
            rc_["retry_at"], rc_["t"] = None, now
            self.log(f"'{rc_['cmd']}' (asked by {rc_['who']}) didn't go out — 'already cast a spell this round'; again")
            self._last_spell_at, self._last_spell_cmd = now, rc_["cmd"]
            self.s.send(rc_["cmd"], from_bot=True)
        tr = getattr(self, "_tp_resend", None)
        q_ = getattr(self, "_tp_resend_q", None)
        if not tr and q_ and now >= q_[0][1]:
            tr = q_.pop(0)
        if tr and now >= tr[1]:
            self._tp_resend = None
            self.log(f"Telepath wasn't delivered — sending it again: {tr[0][:60]}")
            ps = getattr(self.s, "_party_sent", None)
            if ps:                              # (remote hunt 12-06: the 8 s repeat filter ate the resent '/X @where')
                ps.pop(tr[0].strip().lower().lstrip("."), None)
            self.s.send(tr[0], from_bot=True)
        rt = getattr(self, "_rego_retry", None)
        if rt and self.walking:
            self._rego_retry = None             # you (or something) started a walk meanwhile: that one wins
        elif rt and (st.room or now - rt > 30):
            if st.room and getattr(self, "resume", None):
                self.rego()                     # we know where we are now: carry on
            elif getattr(self, "resume", None):
                # still unsure after 30 s (stock board, no 'pro', a look-alike room): carry on anyway, as a 2nd Rego
                # click does — a loop re-finds its step by walking (Dan, 12-11: Dimebag sat 2 h after an
                # auto-update restart in an Ancient Crypt look-alike; his Rego later re-synced in 2 steps)
                self.log("Rego: still not sure which room this is — carrying on anyway; the walk re-finds its place")
                self.rego()
            else:
                self._rego_retry = None
        if self.feelout.active:
            try:
                if not st.in_combat and not st.resting:
                    self.feelout.tick(now)    # (the rest of the tick runs as usual: fights, heals, loot)
            except Exception as e_:
                self.feelout.stop(f"Finding out where we are stopped: {e_}")
        gr = getattr(self, "_goto_retry", None)
        if gr and self.walking:
            self._goto_retry = None             # a walk started meanwhile: that one wins
        elif gr and (st.room or now - gr["t"] > 15 or (now - gr["t"] > 3 and self.locate_off()
                                                       and len(st.candidates or []) > 1)):
            self._goto_retry = None
            tg, th, ak = gr["args"]
            self.replan(tg, th, ak, retry=False, looked=True)   # room known now: go, worked out off the window's
            # thread like the one you started (still unknown after 15 s: it says so)
        self._account(now)
        if (st.ac or st.dr) and getattr(self.s, "tk_after", None) and getattr(self.s.world, "danger_fn", None) \
                and self.ready("danger_warm", 30):
            self.s.danger.warm()                # (the first Go to's lair-danger sums, ahead of time — planspeed_calls)
        self._info_flush()
        self._late_flush()
        if getattr(self, "_al_pending", None):
            self._al_pending_tick(now)
        if st.in_combat and self.attack_last_here():
            self._al_last_call(now)
        b_ = getattr(self, "_bring", None)
        if b_ and b_.get("from") and st.room and st.room != b_["from"]:
            b_.setdefault("land", st.room)        # where we came out (a fight there keeps walk() from seeing it)
        if not self.walking and getattr(self, "_bring", None) and self._bring.get("typed"):
            self._waiting_for_party_through(now)
        da = getattr(self, "_death_hangup_at", 0)
        if da and now >= da:
            self._death_hangup_at = 0
            self.s.safety.hangup("died — hanging up as set (Settings → Heal & rest)")
            return
        if st.dead:
            if self.walking:
                self.stop("Stopped: character died")
            return
        dd = getattr(self.s, "_dropped_down", None)
        if dd and st.room and st.view is not None and (st.view.t or 0) > dd[2]:
            self.s._dropped_down = None              # first fresh look since we hung up mortally wounded
            if dd[0] and tuple(st.room) != tuple(dd[0]) and time.time() - dd[2] < 4 * 3600:
                self._last_room, self._last_mobs = tuple(dd[0]), dd[1]
                self.log("Hung up mortally wounded and came back in somewhere else — that was a death")
                st.deaths += 1
                st._event("death")
                return
        if st.room:
            prev = getattr(self, "_last_room", None)
            if prev and prev != st.room and getattr(self.s.world, "segments", None):
                from .board_fixes import note_move
                note_move(self.s.world, prev, st.room)   # how far through a fixed route (the level 4 maze) we are
            self._last_room = st.room
            if st.view and st.view.monsters:
                self._last_mobs = [sh for sh, _r in st.view.monsters][:4]
        if getattr(self, "_dig_finish", None):
            self._dig_finish_tick(now)          # out of spades: open the chests, then the loop after (0.8.227.11)
        self.manual.tick()                     # (ends a hand-fought fight you've walked out of / stopped on)
        self._lair_learn(now)
        self._take_abil_answer(now)            # an 'abil' answer counts wherever you stand (signs, monsters…)
        self._bs_rearm_tick(now)
        pa = getattr(self, "_pending_abil", None)
        rd_ = getattr(self, "_abil_read", None)
        abil_out = bool(rd_ and rd_[0] == "sent" and rd_[1] >= pa[3] - 1 and now - pa[3] < 10) if pa else False
        if pa and now - pa[3] > 3 and not abil_out and not self._st_unanswered(pa, now):
            # (waits for the 'abil' answer to be taken in: re-planning at 3 s used the old flags, then the 5-minute
            # once-per-place limit gave up - Evolution, NeutralQuest 4 -> 5 at the Grey Lord, 2026-11-05)
            self._pending_abil = None
            self.replan(pa[0], then=pa[1], ask=pa[2])
            return
        rg = getattr(self, "_regoto_at", 0)
        if rg and now >= rg and not st.in_combat:
            self._regoto_at = 0
            tgt = getattr(self, "_goto_target", None)
            if tgt:
                self.goto_bg(tgt, then=self.after_goto)
                return
        pg = getattr(self, "_pending_goto", None)
        if pg:
            target, then, ask, seq, at = pg
            if st.inv_seq > seq or now - at > 6:
                self._pending_goto = None
                self.replan(target, then=then, ask=ask, retry=True)   # off the window's thread, like the first try
            return
        aw = getattr(self, "_await_inv", None)
        if aw:
            mp_, loop_, seq_, at_ = aw
            if st.inv_seq > seq_:
                self._await_inv = None
                self.start_path(mp_, loop_)          # inventory's in: check again
            elif now - at_ > 8 and st.inv_seq:
                self._await_inv = None
                st.inv_at = now                      # (the re-check before a fetch: go with the list we have)
                self.start_path(mp_, loop_)
            elif now - at_ > 8:
                self._await_inv = None
                self.log("Couldn't read your inventory — walking without the key/item check")
                self.start_path(mp_, loop_, checked=True)
            return
        # detect being hit (HP dropped while monsters are here)
        if self._last_hp is not None and st.hp < self._last_hp and st.view and st.view.monsters and \
                now - getattr(self, "_gear_cmd_at", 0) > 2.5 and now - getattr(self, "_hurt_line_at", 0) < 4:
            # (hunt 12-06 rbox_live: and only with a line that says something got us - Revolution's HP regen is
            #  negative, a bare prompt 872 -> 869 read as a hit and broke Miserable's Sneak by on a fat wild dog)
            # (hunt 12-01 gear_flap: not when our own eq / remove just took off +max HP gear. The regen set going on
            #  read as a hit and started a fight with the lone crab we'd sat down beside, then the gear swapped back)
            self._attacked_at = now
            self._attacked_room = st.room
        self._last_hp = st.hp
        if self.regen.feed(st.resting, st.hp, st.max_hp, st.ma, st.max_ma,
                           healed_recently=now - self._cool.get("heal", 0) < 6, now=now) and st.resting:
            self._ticks_this_rest = getattr(self, "_ticks_this_rest", 0) + 1
        try:
            self.fluxroll.feed(now)
        except Exception:
            pass

        # keep the room display fresh
        def _answered(t_):
            # our look's answer is in: a room shown since — or, in the dark, "pitch black" since (that answer never
            # makes a new room view, so the dark fight sat out 1.5-2.5 s after every *Combat Off*: sim_1213)
            v_ = st.view
            return bool(v_) and ((v_.t or 0) > t_ or (v_.name == "(dark)" and (getattr(st, "dark_at", 0) or 0) > t_))
        if st.need_refresh:
            ra0 = getattr(self, "_refresh_at", 0)
            if ra0 and _answered(ra0) and now - ra0 > 0.3:
                self._cool.pop("refresh_evt", None)     # our last look's answer is in: no 1.5 s wait for the next
            if self.ready("refresh_evt", 1.5):
                st.need_refresh = False
                self.send("")
                self._refresh_at = now
            if not self._walked_in(now):
                return                         # never act on a stale room (e.g. cast at a mob that just died)
        ra = getattr(self, "_refresh_at", 0)
        if ra and now - ra < 2.5 and not _answered(ra) and not self._walked_in(now) and \
                not (now - getattr(self, "_dig_mon_at", 0) < 3 and st.view and st.view.monsters):
            # (0.8.224, real logs — 1,077 rest starts undone 2 s later: the zombie's parts show up in the room answer;
            #  wait for it, 2.5 s at most. Not when a dig's "…emerges" line already named what's here — combat 7:
            #  the game holds the look after a dig)
            return
        if not st.room and now - getattr(st, "dark_at", 0) < 20 and self.maybe_locate():
            return                             # Buddy, 2026-10-28: pressed Enter in a dark room for minutes — 'pro'
        rs = cfg.refresh_secs
        if st.view and self._idle_here():
            # (Dan, 2026-12-07 + a report: "spamming enter when idle" — every 6 s, standing in the bank for hours.
            #  Anything that walks in or speaks shows by itself and gets its own look; idle, an Enter is only there to
            #  keep the game from idling you out)
            rs = max(rs, int(getattr(cfg, "idle_refresh_secs", 480) or 480))
        if (now - st.view.t > rs if st.view else True) and not self.hurrying():
            if self.ready("refresh", rs) and not st.pending:
                self.send("")
                return

        if self.maybe_locate():
            return
        targets_ = self._passive_pick(self.attackable())
        if st.in_combat and not targets_ and st.view and st.view.monsters and cfg.break_cmd and \
                not getattr(self.x, "pvp_target", None) and all(self._unkillable(r) for _s, r in st.view.monsters) \
                and not getattr(getattr(self, "manual", None), "active", False) \
                and not any(self._marked_enemy(r) or self._ordered_here(sh_) for sh_, r in st.view.monsters) \
                and self.ready("break_nontarget", 4):
            # pyramid top, 2026-10-28: the stone sphinx (0 exp, 9999 HP) holds combat after the area spell — the
            # game repeated esto at it every round (3 casts, 210 mana) with nothing left to kill. Only for what can't
            # be killed: Dan, 2026-10-30 — it broke off the floating key it was there to kill ('very few reasons
            # except sneak and hide to break combat')
            self.log(f"Only {', '.join(sh for sh, _r in st.view.monsters)} left — nothing to kill; breaking combat")
            self.send(cfg.break_cmd)
        lim_ = self.x.leader_target(self.x.party_limits(targets_))
        eco_ = self._eco_filter(lim_)
        if lim_ and len(eco_) < len(lim_) and cfg.sneak_by and cfg.auto_combat and self.walking \
                and self._member_fighting():
            eco_ = lim_                               # (sneaking by and a member's fighting: the whole room, not Eco's pick)
        mobs = self.manual.prefer(eco_)
        self._sneak_by_count()
        pre_sneak = mobs
        mobs = self._sneak_by_filter(mobs, (now - self._attacked_at) < 6 or st.in_combat)
        self._sneak_passing = (st.room, st.view_seq) if (pre_sneak and not mobs) else None
        in_range = cfg.min_mobs <= len(mobs) <= max(self.x.max_mobs(), cfg.min_mobs)
        if not in_range and mobs and len(mobs) < cfg.min_mobs:
            in_range = self._min_mobs_holder(mobs)
        in_range = self._finish_room(mobs, in_range, now)
        being_hit = (now - self._attacked_at) < 6 or st.in_combat
        if st.room != getattr(self, "_room_at", (None, 0))[0]:
            self._room_at = (st.room, now)
        self._being_hit = being_hit
        hunted = bool(self.hunt_target) and any(self._is_hunted(r) for _s, r in mobs)

        # 0b. down at 0 HP or less (mortally wounded): MajorMUD refuses every command until a heal or regen brings you
        # back over 0 — no flee, no heal casts, nothing sent; just wait (0.8.202, Wayfarer: a flee every 3 s at -5 HP
        # with running off, heals spammed)
        if st.max_hp and st.hp is not None and st.hp <= 0:
            if self.status != "Down (HP 0 or less) — waiting":
                self.log(f"HP {st.hp}/{st.max_hp} — mortally wounded; the game won't take commands, waiting")
            self.status = "Down (HP 0 or less) — waiting"
            return
        if self._swap_tick(mobs, in_range):
            return
        self.x.stat_block_tick()
        # 0. stunned: anything sent now is wasted (and a spell or flee queued now would go off late)
        if self.x.stunned():
            self._stun_seen = now
            if self.status != "Stunned — waiting it out":
                self.log("Stunned — holding everything until it wears off")
            self.status = "Stunned — waiting it out"
            self._was_stunned = True
            return
        if getattr(self, "_was_stunned", False):
            self._was_stunned = False
            for k in ("cast", "attack", "heal", "run", "pbless"):
                self._cool[k] = 0               # fresh start: act on what's happening now
        self._stale_combat(now)
        # 1. run
        if cfg.auto_combat and st.max_hp and cfg.run_pct and st.hp_pct() < cfg.run_pct and (mobs or st.in_combat):
            if self._heal_before_run(now):
                return
            if self.ready("run", 3):
                self.flee()
            return
        # 1a. a monster set to Run from (Game Data → Monsters; shipped: the gigantic black ooze) is here: leave
        rf_ = self._run_from_here() if cfg.auto_combat else None
        if rf_ and not self._must_fight_here():
            if self.ready("run", 3):
                if self.ready("run_from_said", 20):
                    self.log(f"The {rf_} is here — set to Run from it (Game Data → Monsters): running")
                # (mark=False — Dan, 12-16: two runs from the ooze in Labyrinth Passage 1/2073 were put down to the
                #  minotaur there, "too strong" for 30 min — the only way through to 1/2124, so "No walkable route")
                self.flee(mark=False)
            return
        # 1b. keep running if Run distance > 1
        if self._run_left and not st.pending and st.room and st.room != self._run_from:
            self._run_left -= 1
            self._run_from = st.room
            if self.ready("run", 1):
                self.flee(onward=True)
            return
        # 1b. PvP: spells / attacks at a player
        if self.x.pvp_tick():
            return
        # 2. heal (yourself or the party member who needs it most) and cures
        if cfg.cures_first and self.x.cure_tick():
            return
        if cfg.auto_heal and self.heal_tick():
            return
        if self.x.cure_tick():
            return
        if getattr(self.x, "pvp_hold", 0) >= now:
            return      # (0.8.201, bug hunt: between PvP rounds — the heals / cures above went first, nothing else)
        if self.x.full_tick():
            return
        self.x.leader_watch()
        # 2b. party check (feeds the Party window) and party rank
        if self.party_tick():
            return
        if self.x.rank_tick():
            return
        # 2b'. you're fighting it by hand (an attack / targeted spell you typed): nothing offensive from us — the
        # run / hang-up / heals above still happen (Dan, 2026-10-29: his dtch and our fork took turns)
        if self.manual.tick():
            self.status = self.manual.label()
            return
        if self.redress.tick():
            return                             # your gear back on after recovering your corpse
        if (mobs or st.in_combat or now - (getattr(st, "mon_threat_at", 0) or 0) < 10) and self.lights.dark_fight():
            return                             # in the dark with something on us: the torch before the attack
        if self._corpse_first():
            return                             # your corpse is here: recover it before any fight starts
        # 2c. attack on room entry: walked into hostile monsters — the attack goes out now, ahead of
        # blesses and the out-of-combat cast cooldown (healing, cures and rank still come first)
        if mobs and not hunted and not st.in_combat and ((any(e and e[0] == "move" for e in st.pending) and
                                                          now - getattr(st, "_sent_at", 0) < 3) or st.stale_view(now)):
            # bug hunt 2026-11-29: a swing as we step out isn't a fight here — the attack went out after the move
            # and the game said "You don't see X here!" (PVE 425 / party 102 in 2.7 days). If it follows us in,
            # the next room shows it and we fight it there
            self.status = "Moving on — waiting for the next room"
            return
        if self._entry_attack(mobs, in_range, being_hit):
            return
        # 2a. learn the spell list (once per session), before the first fight
        if cfg.auto_spells and not st.in_combat and self.maybe_read_spells():
            return
        if not mobs and (not (st.view and st.view.items) or self.flag_step_read_due(now)) and \
                self._read_quest_flags():
            return
        if cfg.auto_regen_gear and (not st.carrying or getattr(self, "_inv_stale", False)) and not mobs and \
                not st.in_combat and not st.pending and st.last_prompt and \
                time.time() - self.s._connected_at > 8 and self.ready("regen_inv", 20):
            # auto regen gear plans from the inventory: read it before the first rest, and again after any gear
            # change (post-rest swaps, you typing 'eq'), or it plans from what you had on before
            self._inv_asked = time.time()
            self.send("i")
            return
        # 'st' for the exp chart's numbers (Stats -> Exp needed, time to level) when nothing else reads it: a
        # character with no blesses never sends 'st' (Qzyphus 12-11: "type exp" again after a restart). Quiet
        # moments only, at most 3 tries 5 min apart (a board whose 'st' has no Exp: stops asking)
        if getattr(st, "st_exp", 0) is None and not getattr(st, "exp_line_at", 0) and not mobs and \
                not st.in_combat and not st.resting and not st.pending and st.last_prompt and \
                not self.hurrying() and time.time() - self.s._connected_at > 15 and \
                getattr(self, "_exp_st_tries", 0) < 3 and self.ready("exp_st", 300):
            self._exp_st_tries = getattr(self, "_exp_st_tries", 0) + 1
            self.send("st")
            return
        if cfg.auto_spells and st.known_spells is None and time.time() - self._spells_asked_at < 4:
            return      # wait for the list to come back
        # 2b. bless / buff upkeep
        if cfg.auto_bless:
            self.bless_msgs_tick()
        if cfg.auto_bless and self.buffs_tick(mobs, in_range):
            return
        if cfg.auto_bless and not self._bless_keeps_sneak() and not self._step_in_flight() and \
                not self._bs_pending() and self.x.party_bless_tick():
            return
        # 2d. the room task's item on the floor (the golden lion key): grab it before fighting anything else here.
        # PVE, 2026-10-28: killed the floating key, then cast at an undead priest — the key was gone by the time
        # it looked again, and it spent minutes stepping out and back for another
        task = (getattr(self.s.world, "room_tasks", None) or {}).get(st.room)
        if task and st.view and task["item"] not in (self.held_items() or set()) and \
                task["item_name"] in " ".join(n for _q, n in st.view.items).lower() and self.ready("task_get", 0.8):
            self.status = f"Grabbing the {task['item_name']}"
            self.send(task["get"])
            return
        # 3. fight (an event's boss is always fought, whatever the mob range or Combat switch)
        if st.in_combat and self._dark_light():
            return                                    # blind in a fight: light it this round (Dan, 12-09)
        if hunted:
            mobs.sort(key=lambda m: not self._is_hunted(m[1]))
            self.fight(mobs)
            return
        held_ = self._held_now()
        if cfg.auto_combat:
            self._combat_off_at = 0.0
        elif not getattr(self, "_combat_off_at", 0):
            self._combat_off_at = now                 # when Combat went off (or the first tick with it off)
        # (Dan, 12-22: Combat off mid-fight → it fought the monster to death before walking on. The 5 s counted from
        #  entering the room, which a fight had already used up — so 'not moving on' fired the moment it went off.
        #  Count from whichever is later: entering the room or switching Combat off)
        since_ = max(getattr(self, "_room_at", (None, now))[1], getattr(self, "_combat_off_at", 0) or 0)
        stuck_hit = bool(not cfg.auto_combat and mobs and (now - self._attacked_at) < 6 and not held_ and
                         now - since_ >= 5 and not self._step_in_flight())
        held_fight = bool(not cfg.auto_combat and mobs and being_hit and (held_ or stuck_hit))
        if held_fight and self.ready("held_fight_said", 30):
            # 0.8.224 (Dan): held / engulfed with Combat off — you can't walk away, so fight back.
            # 12-21 (Dan, a player's report: Combat off, the party held waiting on a member's rest, a bugbear hitting
            # them for 3 minutes): "Even with combat off mp should never sit and eat hits" — being hit and not
            # getting out of the room (5 s here, no step under way): fight back too
            self.log("Held and being hit with Combat off — fighting back" if held_ else
                     "Being hit with Combat off and not moving on — fighting back")
        no_attack_room = self._no_attack_room()
        if self._lure_tick(mobs, being_hit):
            return
        fmobs = self._leave_alone(mobs)               # (jeweled vipers: never, unless someone's pinned — Dan, 12-08)
        if mobs and not fmobs:
            no_attack_room = True                     # only monsters we leave alone here: walk on, even being bitten
        if (cfg.auto_combat or held_fight) and fmobs and not self._step_flag("NOATTACK") and not no_attack_room:
            if in_range or (being_hit and cfg.defend_out_of_range) or held_fight:
                if self.attack_last_hold(fmobs, being_hit):
                    return
                if self.fight(fmobs) is not False:
                    return
                # (0.8.201, bug hunt: False = only monsters the weapon can't hurt here — carry on / walk on)
        if st.in_combat and not ((not cfg.auto_combat or self._rushing() or self._sneak_running() or no_attack_room)
                                 and self.walking and self.path):
            self.status = "In combat"
            return
        if st.in_combat and self._rushing() and self.ready("rush_said", 20):
            self.log("Running for the gate before it shuts — not stopping to fight")
        elif st.in_combat and self._sneak_running():
            self.status = "Sneak by: running from a stacked room"
        elif st.in_combat and self.ready("combat_off_said", 20):
            # Combat switched off mid-fight while walking: don't stand there finishing it — walk on out
            self.log("Combat is off — walking on out of the fight")
            if cfg.break_before_running and cfg.break_cmd and self.ready("combat_off_break", 10):
                self.send(cfg.break_cmd)              # (Settings → Running: Break combat before running; off by default)
        if not mobs:
            self._pre_done = False
            self._pre_tries = 0
            self._pre_sent = 0.0
            self._danger_open_done = False
            self._dopen = None
            self._risky = None
        # 4. loot (Cash and Get are separate switches, as in MegaMUD)
        if (cfg.auto_loot or cfg.loot_cash or self.errands.active or cfg.recover_corpse) and self.loot():
            return
        if self.x.stash_tick():
            return
        if self.stash.tick():
            return                                   # hiding / picking up the rafts: the walk waits
        if self.x.drop_unwanted():
            return
        # 4b. light / hide / search
        if self.lights.tick():
            return
        if self.hazard_wear.tick():
            return
        if self.misc_tick():
            return
        # 5. rest
        if cfg.auto_rest and self.should_rest(mobs, in_range):
            return
        # 6. errands: off to get a key/item a path needs (a room task first: the floating key's out-and-back)
        if not self.walking and self._room_task(time.time()):
            return
        if not self.walking and self.errands.tick():
            return
        if not self.walking and self.peruse.tick():
            return
        if not self.walking and self.partyflags.tick():
            return
        if not self.walking and (getattr(self, "_boat", None) or {}).get("goto") and self._at_sea(time.time()):
            return                                   # a Go to started aboard: waits for the landing (livewalk_C)
        # 6b. walk (leaders wait for hurt party members; blind = stay put)
        if self.walking:
            if self.x.wait_for_party() or (self.x.blocked_by_ailment() and not st.in_combat):
                self.idle_regen(mobs)
                return
            kt = self.x.ailments.get("knocked")
            if kt and time.time() - kt < 30:
                self.status = "Knocked flat — waiting to get up"
                return                                # can't walk on your back (the party's been told @held)
            if self._dark_hold(mobs):
                return
            self.walk(mobs, in_range)
        elif self.x.roam_tick():
            return
        elif self.x.leader_gone and not mobs:
            self.status = f"Waiting — {self.x.leader_gone}"
            self.idle_regen(mobs)
        elif not mobs and not st.in_combat and self.s.partysync.peer_resting():
            pr = self.s.partysync.peer_resting()
            self.status = f"{pr} is resting — topping up too"
            self.idle_regen(mobs, why=f"resting with {pr} (party sync)")
        elif not st.resting and mobs and not cfg.auto_combat:
            # Dan, 2026-11-17: Buddy's Combat button was switched off at a reconnect and he followed the party for
            # three hours without swinging — nothing said so
            self.status = f"Combat is off — not attacking {len(mobs)} mob(s)"
            if self.ready("combat_off_note", 600):
                self.log("Combat is off — not attacking the monsters here (Combat button, or @auto-combat on)")
        elif not st.resting:
            self.status = self.idle_text() if not mobs else f"{len(mobs)} mob(s) here — outside {cfg.min_mobs}-{cfg.max_mobs} range" \
                if cfg.auto_combat and not in_range else self.status

    # ---------------------------------------------------------- combat
    def _marked_enemy(self, rec) -> bool:
        """You set it to enemy (Game Data → Monsters / '@enemy ancient tapestry'): fight it even though MME calls it
        0 exp / 9999 HP (Dan, 12-18: PVE Miserable broke combat on the ancient tapestry every 4 s, through '@enemy'
        and a typed 'a tap')."""
        if not rec:
            return False
        att = getattr(self.cfg, "monster_attitude", None) or {}
        return att.get((rec.get("name") or "").lower()) == "enemy"

    def _min_mobs_holder(self, mobs) -> bool:
        """Fewer than Min monsters, but one of them can hold or knock a member down: fight it anyway in a party (Dan,
        12-18: PVE Miserable, Min monsters 3, walked past single wraith spiders and gnaj golems — one held or knocked
        down as we pass is left behind, and a split party is no faster). Same box as Eco's ('still fight monsters
        that can hold, stun or knock you down')."""
        if len(self.st.party or {}) < 2 or not getattr(self.cfg, "eco_fight_holders", True):
            return False
        hit = [(sh, h) for sh, r in mobs for h in [self.mob_holds(r)] if h]
        if hit and getattr(self, "_minmobs_said", None) != self.st.room:
            self._minmobs_said = self.st.room
            self.log(f"Fewer than Min monsters ({self.cfg.min_mobs}) but fighting "
                     + ", ".join(f"{sh} ({h})" for sh, h in hit) + " — it can hold or knock someone down")
        return bool(hit)

    def _ordered_here(self, shown) -> bool:
        """You told it to attack this one here (typed, or by @do): it stays a target in this room until it dies or you
        leave — nothing automatic overrides that (Dan, 12-18)."""
        o = getattr(self, "_ordered", None)
        if not o:
            return False
        if o.get("room") != self.st.room:
            self._ordered = None
            return False
        return shown in (o.get("names") or [])

    @staticmethod
    def _unkillable(rec) -> bool:
        """0 exp and 9999 HP — the pyramid's stone sphinx: fighting it is just spending mana."""
        return bool(rec) and (rec.get("exp") or 0) <= 0 and (rec.get("hp") or 0) >= 9999

    def _can_hit_fallback(self, mobs, rec, avail):
        """Your spells can't hurt this one (a magical monster — the prismatic dragon is 'Magical 2': only level 20+
        single-target spells or any area spell): anything else you know that can (Dan, 2026-10-30: Evolution had
        blaze and never cast it). None = nothing can."""
        sb, cfg, st = self.s.spellbook, self.cfg, self.st
        from .spells import spell_kind
        usual = self.s.spell_candidates() if cfg.auto_spells else             [sb.find(x) for x in (cfg.attack_spells or []) if sb.find(x)]
        if not usual:
            # 12-08 report: Attack spells held just 'a' (not a spell). With no usual spell at all, every monster looked
            # "magical — your usual spells can't hurt it" and divine fury went out at everything. No spell set = melee
            if cfg.attack_spells and self.ready("bad_attack_spells", 600):
                self.log(f"Attack spells {', '.join(map(str, cfg.attack_spells))!s} — none of them is a spell you know; "
                         "meleeing (Settings → Combat → Attack spells)")
            return None
        usual = [sp for sp in usual if sp.get("Number") not in sb.refused and spell_kind(sp) in (None, "single")]
        if any(not sb.useless(rec, sp) for sp in usual):
            # one of your single-target spells CAN hurt it (switched on or not) — the usual choice came up empty for
            # another reason (the mana reserve, Cast off, resisted). That's melee, not an earthquake on one nightshade at 2 mana (Dan,
            # 2026-11-11: Evolution under his 80 reserve logged 'nightshade is magical' and quaked singles)
            return None
        # nothing usual can touch it: an area spell may go out even under the 'at least N' count (it's the only way to
        # hurt a magical one) — still only with Nuke on
        cands = [sp for sp in self._my_area_only(self.s.spell_candidates()) if not sb.useless(rec, sp)
                 and sp.get("Number") not in sb.refused]
        if self.aoe_blocked():
            cands = [sp for sp in cands if spell_kind(sp) in (None, "single")]   # the AoE safety holds here too
        if not cands:
            return self._engage_anyway(mobs, rec)
        ms = sb.find((cfg.multi_spell or "").strip()) if (cfg.multi_spell or "").strip() else None
        if ms and any(sp.get("Number") == ms.get("Number") for sp in cands):
            # your multi-mob spell can hit it: that one, not whatever rates highest (Dan, 2026-11-02: multi spell
            # set to chaos storm, Evolution kept casting swarm at the geists)
            cands = [sp for sp in cands if sp.get("Number") == ms.get("Number")]
        got = sb.auto_pick(cands, [m[1] for m in mobs if m[1]], st.level or cfg.char_level, avail, 0.0,
                           self.spellcasting(), cfg.spell_dmg_bonus, "damage", area_min=0)
        if not got and [n for n in (st.party or {}) if n.lower() != (cfg.my_name or "").lower()]:
            # (0.8.201, bug hunt: only with a party, as _engage_anyway — alone at 5 mana it sent a spell the game
            # refused every round instead of resting or running)
            # not the mana for any of them: cast the one that hits anyway — it engages, so the party's kill counts
            # for you even if the spell fizzles (Dan, 2026-11-01: Evolution vs the blood skeletons — "use whatever
            # he can that hits, whether or not he has the mana")
            got = sb.auto_pick(cands, [m[1] for m in mobs if m[1]], st.level or cfg.char_level, 10 ** 6, 0.0,
                               self.spellcasting(), cfg.spell_dmg_bonus, "mana", area_min=0)
        if not got:
            return self._engage_anyway(mobs, rec)    # (spell immunity: none of them does anything to it)
        if got and self.ready("cant_hit_note", 30):
            self.log(f"{rec['name']} is magical — your usual spells can't hurt it; casting {got[0]['Name']}")
        return got

    def _area_fallback(self, ms_sp, ms_ok: bool, recs: list):
        """Your Area spell can't hurt this room (no effect / immune, or resisted under the efficiency floor): the best
        other area spell you know that can, or None to keep yours. Dan, 2026-11-28: "atem is the higher level nuke
        spell [but] has no affect on the crabs since they're resistant to water" — Revolution had to swap his Area
        spell to quake by hand, because the set one was the only area spell allowed and a resistant room got none."""
        from .spells import spell_kind
        if not recs:
            return None
        cfg, st, sb = self.cfg, self.st, self.s.spellbook
        lvl = int(st.level or cfg.char_level or 0)
        floor = max(0.05, int(cfg.spell_eff_floor_pct or 50) / 100)
        sc, bonus = self.spellcasting(), cfg.spell_dmg_bonus
        if ms_ok and ms_sp:
            # rated straight from MME (auto_pick leaves out lasting spells like acid tempest, so it can't judge yours)
            from .spells import calc
            rated = calc(ms_sp, lvl, None, sc, bonus).round_dmg
            got_dmg = sum(calc(ms_sp, lvl, r, sc, bonus).round_dmg for r in recs)
            if rated <= 0 or got_dmg >= floor * rated * len(recs):
                return None                                  # yours does the job
        num = (ms_sp or {}).get("Number")
        cands = [sp for sp in self.s.known_spell_dicts() if spell_kind(sp) not in (None, "single")
                 and sp.get("Number") != num and sp.get("Number") not in sb.refused
                 and not all(sb.useless(r, sp) for r in recs)]
        if not cands:
            return None
        got = sb.auto_pick(cands, recs, lvl, int(st.ma or 0) if st.max_ma else 10 ** 6, floor, sc, bonus, "damage")
        if not got:
            return None
        sp = got[0]
        key = (tuple(sorted({(r or {}).get("name", "") for r in recs})), sp.get("Number"))
        if getattr(self, "_area_fb_said", None) != key:
            self._area_fb_said = key
            names = ", ".join(sorted({(r or {}).get("name", "?") for r in recs}))
            self.log(f"Area spell {cfg.multi_spell} won't hurt {names} — {sp.get('Name') or sp.get('Short')} instead")
        return sp

    FINISH_CAST_PCT = 90      # a finisher that fizzles more often than this isn't 'sure'

    def _area_finisher(self, cur_sp, mobs):
        """Dan, 12-24 (an idea from mudengine): once a cheaper area spell you know is sure to kill everything left in
        the room this round — its least damage after resists at least each monster's HP left (MME HP less what we've
        done, shared over the monsters of that name) — cast it instead of the big one. None = keep the big one."""
        from .spells import calc, spell_kind
        cfg, st, sb = self.cfg, self.st, self.s.spellbook
        cl = getattr(self.s, "combatlog", None)
        recs = [m[1] for m in mobs if m[1]]
        if not cur_sp or cl is None or len(recs) < 2 or len(recs) != len(mobs):
            return None
        cur_cost = int(cur_sp.get("ManaCost") or 0)
        if cur_cost <= 0:
            return None
        count = {}
        for r in recs:
            k = (r.get("name") or "").lower()
            count[k] = count.get(k, 0) + 1
        left = []
        for r in recs:
            hp = int(r.get("hp") or 0)
            done = cl.fight_dmg.get((r.get("name") or "").lower(), 0)
            if hp <= 0 or done <= 0:
                return None                            # not hit yet / HP unknown: can't be sure
            left.append((r, max(0, hp - done / count[(r.get("name") or "").lower()])))
        lvl = int(st.level or cfg.char_level or 0)
        scast, bonus = self.spellcasting(), cfg.spell_dmg_bonus
        avail = st.ma - self._spell_reserve() if st.max_ma else 10 ** 6
        best = None
        for sp in self.s.known_spell_dicts():
            cost = int(sp.get("ManaCost") or 0)
            if spell_kind(sp) in (None, "single") or sp.get("Number") == cur_sp.get("Number") or \
                    cost >= cur_cost or cost > avail or sp.get("Number") in sb.refused or \
                    not self.spell_ok(sp, len(mobs)):
                continue                               # (no level floor: a sure kill is a sure kill)
            sure = True
            for r, need in left:
                c = calc(sp, lvl, r, scast, bonus)
                avg = max(1, (c.min + c.max) / 2)
                least = c.per_cast * (c.min / avg) * c.casts
                if spell_kind(sp) == "divided":
                    least /= len(recs)                 # split over the room
                if c.cast_chance < self.FINISH_CAST_PCT or c.full_resist > 0 or sb.useless(r, sp) or least < need:
                    sure = False
                    break
            if sure and (best is None or cost < best[0]):
                best = (cost, sp)
        if not best:
            return None
        sp = best[1]
        if self.ready("area_finish_said", 10):
            self.log(f"Finishing the room with {sp.get('Name') or sp.get('Short')} ({best[0]} mana) — sure to kill "
                     f"what's left; saves {cur_cost - best[0]} on {cur_sp.get('Name') or cur_sp.get('Short')}")
        return sp

    def area_ok(self, n_mobs: int | None = None) -> bool:
        """Area spells allowed: Nuke on, 'Use area spells when there are at least N' ticked (unticked = never), and —
        given a count — at least N monsters here (Dan, 2026-11-11: "nuke is aoe spells"; set to 5, it quaked 1)."""
        cfg = self.cfg
        if not (cfg.auto_nuke and cfg.use_area_min):
            return False
        if self.aoe_blocked():
            return False      # AoE safety (a stranger here on a PvP board…): every area spell, openers and fallbacks too
        return n_mobs is None or n_mobs >= max(2, int(cfg.multi_min_mobs or 0))

    PRE_TRIES = 3

    def _pre_attack(self, mobs, rec, tgt) -> bool:
        """The pre-attack spell (PreAttack button): once a fight, before anything else — with at least
        'pre_attack_min_mobs' monsters here. It goes out with combat spells off too: a melee character's room curse
        (wind, pclo) is the whole point (qzyphus, 12-02: "at threshold of X mobs in room, cast room curse
        (successfully) once before normal combat routine"). A fizzle goes again, up to PRE_TRIES casts, and the
        attack waits for the spell's round so it doesn't replace the spell before it fires."""
        cfg, st = self.cfg, self.st
        short = (cfg.pre_attack_spell or "").strip()
        if not short or not cfg.auto_preattack:
            return False
        rnd = float(cfg.spell_round_secs or 4.5) + 1.5
        if self._pre_sent and time.time() - self._pre_sent < rnd and not (
                getattr(self, "_pre_ooc", False) and not st.in_combat and time.time() - self._pre_sent >= self._answer_secs()):
            # (hunt 12-06 fight_openers, Dan 12-06 "instant spells shouldn't cost the round": a room curse cast out of
            #  combat goes off at once — mist's "An opalescent white mist billows…" names neither 'you cast' nor the
            #  spell, so the attack sat out ~6 s. No *Combat Engaged* and no refusal/fizzle by 0.4 s: it's done)
            self.status = f"Letting {short} go off before attacking"
            return True                                    # its round hasn't shown yet: no attack over the top of it
        self._pre_sent = 0.0
        if self._pre_done or self._pre_tries >= self.PRE_TRIES:
            return False
        if self._pre_tries == 0 and st.in_combat:
            return False                                   # the fight's already on: it's for opening one
        if len(mobs) < max(1, int(cfg.pre_attack_min_mobs or 1)):
            return False
        from .spells import spell_kind
        sb_ = self.s.spellbook
        sp = sb_.find(short)
        target = tgt
        if sp is not None:
            kind = spell_kind(sp)
            if kind not in (None, "single"):
                target = ""                                # room spells go out with no target (wind, pclo)
                if self.aoe_blocked():
                    return False                           # a stranger here / unsure who's here
            cost = int(sp.get("ManaCost") or 0)
            if st.max_ma and st.ma - int(self._spell_reserve() or 0) < cost:
                return False
            if rec and kind in (None, "single") and sb_.useless(rec, sp):
                return False
        if not self.slot_free() or not self.ready("pre", 3):
            return True                                    # (a spell already out this round: it'd be refused)
        self._pre_tries += 1
        self._pre_done = True                              # a fizzle line turns this back off (note_line)
        self._pre_sent, self._pre_ooc = time.time(), not st.in_combat
        self.status = f"Opening with {short}" + (f" (try {self._pre_tries})" if self._pre_tries > 1 else "")
        self._pre_cmd = cfg.cast_cmd.format(short=short, target=target).strip()
        self.send(self._pre_cmd)
        return True

    def _answer_secs(self) -> float:
        """How long the game takes to answer a command here: the recent step → room shown median + a little, 0.4-2 s.
        (0.8.258, player report from a board ~1 s away: the pre-attack spell was refused "You have already cast a
        spell this round!", but the refusal landed after the fixed 0.4 s had counted it as cast — straight to melee)"""
        lags = sorted(getattr(self, "step_lags", None) or [])
        lag = lags[len(lags) // 2] if len(lags) >= 3 else getattr(self, "_lag_last", None)
        if lag is None:
            return 0.8
        return max(0.4, min(2.0, float(lag) + 0.3))

    def _pre_name_in(self, low: str) -> bool:
        """The spell's own name in a line ('A black wind sweeps throughout the room!'): its round went off - room
        curses don't all say 'You cast ...', and waiting the whole round for one would stall every fight."""
        sp = self.s.spellbook.find((self.cfg.pre_attack_spell or "").strip())
        name = ((sp or {}).get("Name") or "").lower()
        return bool(name) and name in low

    def _pre_attack_line(self, low: str):
        """The pre-attack spell's round: cast (done), fizzled (again if tries are left), or refused (done)."""
        if not self._pre_sent:
            return
        if "already cast a spell this round" in low and time.time() - self._pre_sent < 3 and \
                getattr(self, "_last_spell_cmd", None) == getattr(self, "_pre_cmd", None):
            # (hunt 12-06 fight_openers) refused, not cast: it goes again once the round's slot is free, no try used
            self._pre_sent, self._pre_done = 0.0, False
            self._pre_tries = max(0, self._pre_tries - 1)
            self._cool["pre"] = 0
            return
        if re.search(r"^you attempt to cast .*(?:but|and) fail|^you fail to cast|^your spell fails|spell fizzles", low):
            self._pre_sent = 0.0
            if self._pre_tries < self.PRE_TRIES:
                self._pre_done = False
                self.log(f"{self.cfg.pre_attack_spell} fizzled — casting it again before attacking")
            else:
                self.log(f"{self.cfg.pre_attack_spell} fizzled {self.PRE_TRIES} times — fighting without it")
        elif low.startswith("you cast ") or low.startswith("you attempt to cast ") or self._pre_name_in(low) or \
                low.strip() in ("your command had no effect.", "you don't have enough mana to cast that spell!") or \
                "no effect in this room" in low or self._own_cast_line(low):
            self._pre_sent = 0.0

    @staticmethod
    def _own_cast_line(low: str) -> bool:
        """Our own cast gesture ("You make a sweeping gesture!" — Paradigm's black wind, then "A cool wind blows
        throughout the room!": neither says 'you cast' nor the spell's name). Player report 12-25: the attack waited
        out the ~2 s fallback, the monsters' round came first and the opening round went by with no swing."""
        from .spelltune import ACTOR_ME_RE
        return bool(ACTOR_ME_RE.match(low)) and low.rstrip().endswith("!")

    def spell_ok(self, sp, n_mobs: int | None = None) -> bool:
        """This attack spell may go out: single-target ones need Cast, area ones Nuke (and enough monsters)."""
        from .spells import spell_kind
        if not sp:
            return False
        if spell_kind(sp) in (None, "single"):
            return self.cast_on()
        return self.area_ok(n_mobs)

    def cast_on(self) -> bool:
        """Single-target attack spells: on with Combat, off without it (Dan, 2026-11-12: "Combat spells should be part
        of the combat area... if attack is off spells are off by default. if attack is on, combat spells are on").
        There's no separate Cast button any more; the old auto_cast setting is left alone and not read."""
        return bool(self.cfg.auto_combat)

    def _my_area_only(self, spells, n_mobs: int | None = None) -> list:
        """The attack spells the auto picks may use: single-target ones only with Cast on, area ones only with Nuke on
        (and enough monsters, given a count). With a multi spell set, that's the only area spell: Evolution kept
        picking swarm over his chaos storm whenever swarm rated a little higher (Revolution, 2026-11-03)."""
        from .spells import spell_kind
        spells = [sp for sp in spells if self.spell_ok(sp, n_mobs)]
        ms = (self.cfg.multi_spell or "").strip().lower()
        if not ms:
            return list(spells)
        return [sp for sp in spells if spell_kind(sp) in (None, "single")
                or ms in ((sp.get("Short") or "").lower(), (sp.get("Name") or "").lower())]

    def _useless_here(self, sp, recs, rec) -> bool:
        """A spell that can't do anything here: a single-target spell judged on the monster it goes at, an area spell
        only when it can't hurt any of them. (Dan, 2026-11-14: a large nightmare and a small gorehoof walked in on
        Miserable — magma blast hurts the nightmare, but the gorehoof is Magical 5, so 'useless against any of them'
        threw magma blast out, the storm was held for 3+ monsters, and the mage swung 'a nightmare' for 8.)"""
        from .spells import spell_kind
        sb = self.s.spellbook
        if spell_kind(sp) in (None, "single"):
            return sb.useless(rec, sp) if rec else all(sb.useless(r, sp) for r in recs)
        return all(sb.useless(r, sp) for r in recs)

    def _engage_anyway(self, mobs, rec):
        """Nothing you have can hurt it (the blood skeletons: Magical 3 and spell immunity 20 — swarm, level 12, does
        nothing): cast something anyway, so you're in the fight and get your share of the party's kill (Dan,
        2026-11-01). The spell you set to 0 mana in Game Data → Spells first, then an area spell, then the cheapest."""
        from .spells import is_attack_spell, spell_kind, fight_spell
        sb = self.s.spellbook
        known = [sp for sp in self._my_area_only(self.s.spell_candidates()) if is_attack_spell(sp)
                 and sp.get("Number") not in sb.refused and fight_spell(sp, [rec])]
        if not known or not [n for n in (self.st.party or {}) if n.lower() != (self.cfg.my_name or "").lower()]:
            return None                          # alone, a spell that can't hurt it is just a wasted round
        mine = {str(k) for k in (getattr(self.cfg, "spell_mana", None) or {})}
        # the strongest you can afford, not the cheapest: a magical monster's line is a spell level, so the bigger
        # spell is the one that may land — and once one lands, MudPilot counts it (and anything stronger) as able to
        # hurt it from then on. The cheapest was vine strike, a level-1 spell, every time (Dan, 2026-11-14: "casting
        # vine strike… it's getting ugly quick")
        avail = (self.st.ma - (self._spell_reserve() or 0)) if self.st.max_ma else 10 ** 6
        level = lambda x: int(x.get("ReqLevel") or x.get("Level") or 0)
        sp = min(known, key=lambda x: (str(x.get("Number")) not in mine, spell_kind(x) == "single",
                                       int(x.get("ManaCost") or 0) > avail, -level(x), int(x.get("ManaCost") or 0)))
        if (rec.get("name") or "").lower() not in self._melee_immune_now() and \
                (rec.get("num"), sp.get("Number")) in getattr(sb, "no_effect", set()):
            # (Dan, 12-11, the chimera with a level-52 paladin along: "mudpilot should always attack unless its
            #  sneaking by" — a mystic and a priest cast spells the game answered "Your spell has no effect on nasty
            #  chimera" every round, so neither was ever in the fight; the mystic's punches landed once Dan typed
            #  'pu ch'.) Once the game says your engage spell has no effect on it, it doesn't get you in the fight; a
            #  swing does — unless your weapon is known not to touch it either. (MME's numbers alone aren't enough:
            #  the bigger spell may still land, 11-14)
            return None
        if self.ready("engage_note", 60):
            self.log(f"Nothing you have can hurt {rec['name']} — casting {sp['Name']} anyway, so you're in the fight "
                     "for your share of the exp")
        kind = spell_kind(sp) or "single"
        return sp, 0, 0.0, kind, "to engage (can't hurt it)"

    def _is_hunted(self, rec) -> bool:
        return bool(self.hunt_target and rec and rec["name"].lower() == self.hunt_target["name"].lower())

    def _bank_rooms(self) -> set:
        """pMUD's default safe rooms are the banks (and the Pier): MME's bank shops, for any board."""
        w = self.s.world
        if getattr(self, "_banks_for", None) is not w:
            self._banks_for = w
            self._banks = set(self.s.trips.banks()) if hasattr(self.s, "trips") else set()
        return self._banks

    def attackable(self):
        st, cfg = self.st, self.cfg
        if not st.view:
            return []
        ign = [x.lower() for x in cfg.ignore_mobs]
        only = [x.lower() for x in cfg.only_mobs]
        out = []
        if st.room and not st.in_combat and (f"{st.room[0]}/{st.room[1]}" in (cfg.safe_rooms or []) or
                                             (getattr(cfg, "banks_safe", True) and st.room in self._bank_rooms())):
            # a safe room (town, quest NPCs): only fight back what's already on you
            return [(sh, self._npc_twin(rec) or rec) for sh, rec in st.view.monsters
                    if self._attacked_me(sh) and not self._quest_npc(rec)]
        bp_ = getattr(self, "_boss_passing", None)
        passing_ = {b_.get("num") for b_ in (bp_[1] or [])} \
            if bp_ and self.walking and time.time() - bp_[2] < 60 else set()
        for shown, rec in st.view.monsters:
            rec = self._npc_twin(rec) or rec     # the NPC alone that's swinging at us is its hostile twin
            if self._quest_npc(rec):
                continue          # the friendly Enigma Lord: one hit and he's gone (board_fixes.QUEST_NPCS)
            if self._is_hunted(rec):
                out.append((shown, rec))
                continue
            if rec and passing_ and rec.get("num") in passing_ and not self._attacked_me(shown):
                continue          # a boss we're timing our way past (livewalk_A 11-29): leave it be unless it starts it
            base = (rec["name"] if rec else shown).lower()
            if any(i and i in base for i in ign):
                continue
            if only and not any(o and o in base for o in only):
                continue
            if rec is None and not only:
                continue  # unknown thing — not in MME, probably an NPC/player
            marked = self._marked_enemy(rec) or self._ordered_here(shown)
            if rec and cfg.skip_zero_exp and rec["exp"] <= 0 and not only and not marked:
                continue
            if rec and rec["exp"] <= 0 and (rec.get("hp") or 0) >= 9999 and not marked:
                continue          # can't be killed (the pyramid's stone sphinx: 9999 HP, 0 exp) — even if it swings
            if rec and not only and not self.hostile(rec) and not self._attacked_me(shown) and not marked:
                continue          # guards, the mayor, shopkeepers — leave them alone unless they start it
            if self._evil_blocked(shown, rec):
                continue          # the game refused it ('turn off your evil warnings'): swinging again does nothing
            if rec and self._too_strong_mob(rec) and not st.in_combat and not self._attacked_me(shown) \
                    and time.time() - getattr(self, "_attacked_at", 0) > 6:
                continue          # ran from it twice lately (fight3 #2): not starting that fight again
            out.append((shown, rec))
        return out

    # ---------------------------------------------------------- Eco travel
    HURRY_RE = re.compile(r"strange feeling that time is running out", re.I)

    def hurrying(self) -> bool:
        """Pyramid level 1 is timed ("You have a strange feeling that time is running out!") — run it."""
        h = getattr(self, "_hurry", None)
        if not h:
            return False
        st, now = self.st, time.time()
        v = st.view
        if v and v.name.lower() == h["area"]:
            h["seen"] = True                         # (the message comes before the pyramid room shows)
        if h.get("up_from") and st.room and st.room != h["up_from"] and h.get("up_seq") != st.view_seq \
                and now - h.get("up_at", 0) < 10:
            h["ups"] = h.get("ups", 0) + 1           # made it up a level
            h["up_from"] = None
            self.log(f"Pyramid: up to level {h['ups'] + 1}")
        # ('?' = a room block the tracker couldn't name: a party telepath landing mid-move did that on level 1 in the
        #  pyramid sim, 2026-12-01, and the timer was dropped 6 s after it started. Only a real room name means we're out)
        if now > h["until"] or (h.get("seen") and v and v.name not in ("(dark)", "", "?") and v.name.lower() != h["area"]) or \
                h.get("ups", 0) >= 2:
            self._hurry = None
            self._no_rest_until = 0
            self.log("Past the timed levels (or out of the pyramid) — back to normal: resting, @wait, fights")
            return False
        return True

    def waiting_off(self) -> bool:
        """NoWait, the pyramid timer, or a room that kills you if you stay: ignore @wait and hurt members."""
        return bool(getattr(self.cfg, "no_wait", False) or self.hurrying() or self.in_deadly())

    DEADLY_RE = re.compile(r"^you are (?:drowning|suffocating|choking)|^you can'?t breathe|^the water fills your lungs",
                           re.I)

    def in_deadly(self) -> bool:
        """In a room you can't stay in (Settings → deadly_rooms; learned when 'You are drowning!' shows)."""
        v = self.st.view
        if not v or not getattr(v, "name", None):
            return False
        names = {n.lower() for n in (getattr(self.cfg, "deadly_rooms", None) or [])}
        return v.name.lower() in names

    def _deadly_line(self, text):
        if not self.DEADLY_RE.search(text.strip()):
            return
        v = self.st.view
        if v and v.name and v.name != "(dark)" and not self.in_deadly():
            self.cfg.deadly_rooms = list(getattr(self.cfg, "deadly_rooms", None) or []) + [v.name]
            self.s.on_settings_changed()
            self.log(f"'{v.name}' kills you if you stay — MudPilot won't stop in it again")
        if not self.walking:
            self._flee_deadly()

    def _flee_deadly(self):
        """Drowning and not walking (stopped, waiting, regrouping): get out — carry on with the trip if there
        is one, else back the way we came."""
        if not self.ready("deadly_flee", 2):
            return
        r = getattr(self, "resume", None)
        if r and self.rego():
            self.log("Drowning — carrying on with the trip to get out")
            return
        st, w = self.st, self.s.world
        here = st.room
        prev = next((k for k in reversed(st.history[:-1]) if k != here), None) if st.history else None
        rr = w.room(here) if here else None
        ex = next((e for e in (rr.exits.values() if rr else []) if prev and e.to == prev), None)
        if ex is None and st.view and st.view.exits:
            d = "U" if "U" in st.view.exits else sorted(st.view.exits)[0]
            self.log(f"Drowning — getting out ({DIR_WORDS.get(d, d)})")
            self.send(d.lower())
            return
        if ex is not None:
            self.log(f"Drowning — back the way we came ({DIR_WORDS.get(ex.dir, ex.dir)})")
            self.send(ex.text_command if ex.kind == "text" and ex.text_command else ex.dir.lower())

    def eco_active(self) -> bool:
        """Eco is on and we're on our way somewhere (Go to, or a path that isn't a loop)."""
        if not (self.cfg.eco_travel and self.walking and self.path and not self.loop):
            return False
        # stopped — resting, meditating, held by an @wait: nothing's being walked past, so fight what's here
        # (Dan, 2026-10-28: PVE meditated next to a fierce orc lieutenant while it beat Buddy to the ground)
        hold = getattr(self.s.remote, "holding", None)
        return not (self.st.resting or self._swap or (hold and hold()))

    def eco_limits(self):
        cfg, st = self.cfg, self.st
        lvl = st.level or cfg.char_level or 1
        # auto: what's worth stopping for grows with you — level × 50, or half a minute of your exp/hr if
        # that's more (two level-47s stopping for a lone 1,100-exp sandworm isn't worth the pause)
        rate = 0.0
        try:
            rate = float(self.s.stats.exp_rate(1800) or 0)
        except Exception:
            pass
        worth = int(cfg.eco_min_exp or 0) or max(lvl * 50, int(rate * 30 / 3600))
        # (Dan, 12-12: "a level 50 dragging a level 10 — if what he's running by is going to do considerable damage to
        #  the level 10 it should still fight": the hit limit is the party's weakest member's, not yours)
        try:
            low = self._weakest_hp() or 0
        except Exception:
            low = 0
        hit = int(cfg.eco_max_hit or 0) or max(25, int((low or st.max_hp or 300) * 0.08))
        return worth, hit

    def eco_note_hit(self, text):
        from .timeline import HIT_RE
        m = HIT_RE.match(text)
        mine = bool(m)
        if not m and self.st.view and self.st.party:
            # a monster hitting a party member counts too: the hit limit is the weakest member's (Dan, 12-12)
            me = (self.cfg.my_name or "").lower()
            for nm in self.st.party:
                if nm.lower() == me:
                    continue
                m = re.match(r"^(?:The |An? )?(.+?) \w+ " + re.escape(nm) + r"\b.*? for (\d+) damage", text, re.I)
                if m:
                    break
        if m and self.st.view:
            nm = m.group(1).lower()
            self._eco_hits = getattr(self, "_eco_hits", {})
            self._eco_hits[nm] = max(self._eco_hits.get(nm, 0), int(m.group(2)))
            if not mine:
                return                      # (what *you* took a round is the pack check's — a member's hits aren't)
            self._eco_taken = [x for x in getattr(self, "_eco_taken", []) if time.time() - x[0] < 10]
            self._eco_taken.append((time.time(), int(m.group(2))))

    # ------------------------------------------------------------ Sneak by (0.8.227.25)
    # Dan, 2026-12-02: "we've all died 100 times trying to sneak 400 rooms and piling up a massive pile of mobs
    # sneaking past 1 prick that sees hidden". A toolbar switch for the next N rooms: sneak every step, walk past
    # what's in the room, and fight only when that's no longer possible — the sneak broke (or never took), a monster
    # here sees hidden (MME ability 57: it would spot us anyway, so fight it before more pile up), or we're hit.
    ABIL_SEE_HIDDEN = 57

    def combat_mode(self) -> str:
        """The Combat button's three ways (Dan, 2026-12-04): 'fight', 'sneak' (Sneak by) or 'run' (Combat off)."""
        if not self.cfg.auto_combat:
            return "run"
        return "sneak" if self.cfg.sneak_by else "fight"

    def _sneak_by_count(self):
        """0.8.227.31: Sneak by stays on until you switch it (it used to switch itself off after sneak_by_rooms)."""
        cfg = self.cfg
        on = bool(cfg.sneak_by and cfg.auto_combat)
        if on and not getattr(self, "_sneak_by_on", False):
            self.log("Sneak by: sneaking past monsters — fighting only if the sneak breaks, one sees hidden, or "
                     "something attacks (and not even then when the room's too stacked to win)")
        self._sneak_by_on = on
        self._sneak_by_left = None
        if not on:
            self._sneak_run = None

    def _sneak_off_for_loop(self, mp):
        """Dan, 2026-12-06: "even if sneaking by should turn on combat when it begins to loop". Sneak by is for getting
        somewhere; the loop is where the fighting is (party Miserable, 12-06: still sneaking on Tidepool after the
        party broke up — 0-2 kills a lap). Loops only: a Go to / errand / boss trip keeps sneaking."""
        cfg = self.cfg
        if not (cfg.sneak_by and cfg.auto_combat):
            return
        cfg.sneak_by = False
        self.log(f"Combat: Fight — the loop is starting ({mp.title}), so Sneak by is off")
        try:
            self.s.on_settings_changed()
        except Exception:
            pass

    def _sneak_stacked(self, mobs):
        """(too stacked?, expected damage, HP it's measured on). Dan, 2026-12-04: "sometimes they'll encounter a room
        with a see hidden monster but its grossly stacked so they'll need to keep running for their life". The same
        sum as the Go to danger check (lair_danger): what the room hits for a round, for as many rounds as the party
        takes to kill it, against the lower of your HP now and the party's weakest max HP, at route_danger_pct."""
        st, d = self.st, self.s.danger
        pct = int(getattr(self.cfg, "route_danger_pct", 60) or 0)
        known = st.known_spells or self.cfg.attack_spells or st.char_class or self.cfg.char_class
        hps = [h for h in (st.hp, self._weakest_hp()) if h and h > 0]
        recs = [r for _sh, r in mobs if isinstance(r, dict)]
        if not pct or not known or not hps or not recs:
            return False, 0.0, 0
        try:
            dpr = sum(d.mob_dpr(r) for r in recs)
            hp_all = sum(int(r.get("hp") or 100) for r in recs)
            try:
                team = sum(int(i.get("dmg") or 0) for i in self.s.partysync.info().values())
            except Exception:
                team = 0
            mine = d.my_dpr(max(recs, key=lambda r: int(r.get("hp") or 0)))
            rounds = math.ceil(hp_all / max(mine + team, 1))
            est = dpr * rounds * 0.5 * d.party_factor()
        except Exception:
            return False, 0.0, 0
        hp = min(hps)
        return est >= hp * pct / 100, est, hp

    def _sneak_running(self) -> bool:
        """Sneak by is running from a room too stacked to fight: walk on out, as with Combat off."""
        r = getattr(self, "_sneak_run", None)
        return bool(r and r == self.st.room and self.walking and self.cfg.sneak_by)

    def _sneak_passing_here(self) -> bool:
        """Sneak by (ours or the leader's) is walking past monsters in this room. Sitting down here breaks the sneak and
        starts the fight it was skipping (2026-12-06 rest_heal hunt, party Miserable: 74 rests/meditates in 28 h beside
        crabs it was sneaking past, 52 turned into a fight within 15 s — once ten crabs; Black Wasteland 22:29 next to
        a terror beast). Rest a room on instead."""
        sp = getattr(self, "_sneak_passing", None)
        return bool(sp and sp[0] == self.st.room and self.st.view and self.st.view.monsters)

    def _sees_hidden(self, rec) -> bool:
        ab = (rec or {}).get("abils") or {}
        return self.ABIL_SEE_HIDDEN in ab or str(self.ABIL_SEE_HIDDEN) in ab

    def hidden_seers(self, room) -> list:
        """Monsters that can turn up in this room (MME lair / group / boss spawns) and see hidden — sneaking won't get
        you past them (Dan, 2026-12-07: warn before a route goes through them; low levels get by some spots only
        sneaking). Names, most exp first."""
        try:
            sp = self.s.world.room_spawns(tuple(room))
        except Exception:
            return []
        recs = {r["num"]: r for r, _how in sp if r and self._sees_hidden(r) and (r.get("exp") or 0) > 0}
        return [r["name"] for r in sorted(recs.values(), key=lambda r: -(r.get("exp") or 0))]

    def _hidden_heads_up(self, mp):
        """A Go to with Combat on Sneak by: say up front which places on the way have monsters that see hidden. Any
        Go to: which lairs on the way are expected to take at least the 'dangerous' share of your HP (the routing
        keeps out of them when there's another way — these are the ones it couldn't)."""
        if self.loop or not str(getattr(mp, "title", "")).startswith("Go to "):
            return
        try:
            self._risk_heads_up(mp)
        except Exception:
            pass
        if self.combat_mode() != "sneak":
            return
        w, places, seen = self.s.world, [], set()
        for stp in mp.steps or []:
            k = tuple(stp.room) if getattr(stp, "room", None) else None
            if not k or k in seen:
                continue
            seen.add(k)
            names = self.hidden_seers(k)
            if names:
                r = w.room(k)
                nm = r.name if r else f"{k[0]}/{k[1]}"
                if not places or places[-1][0] != nm:
                    places.append((nm, set(names)))
                else:
                    places[-1][1].update(names)
        if not places:
            return
        txt = "; ".join(f"{nm} ({', '.join(sorted(ns)[:3])})" for nm, ns in places[:5]) + (" …" if len(places) > 5 else "")
        self.log(f"Heads up: {len(places)} place(s) on the way have monsters that see hidden — Sneak by won't get "
                 f"you past them: {txt}. Preview route… shows them in red")

    ROUTE_WARN_SECS = 10

    def _risk_heads_up(self, mp):
        """Lairs on the way expected to take at least route_danger_pct of the weakest member's max HP (Dan, 12-13:
        "warn if a route is deemed unsafe for any member of the party. Typical ten second cancel otherwise it
        proceeds"). The walk waits ROUTE_WARN_SECS on the warning: Cancel stops the Go to, Go now / no answer walks."""
        lim = int(getattr(self.cfg, "route_danger_pct", 60) or 0)
        if not lim:
            return
        own = self.st.max_hp or 0
        weak = self._weakest_hp() or own
        hp = min(h for h in (own, weak) if h) if (own or weak) else 0
        who = self._weakest_name() if weak and (not own or weak < own) else None
        whose = f"{who}'s" if who else "your"
        w, out, seen = self.s.world, [], set()
        for stp in mp.steps or []:
            k = tuple(stp.room) if getattr(stp, "room", None) else None
            if not k or k in seen:
                continue
            seen.add(k)
            rk = self.room_risk(k, hp=hp)
            if rk and rk[0] >= lim:
                r = w.room(k)
                out.append(f"{r.name if r else k} {k[0]}/{k[1]} (up to {rk[1]}, worst {rk[2]}, ~{rk[0]}% of {whose} HP)")
        if not out:
            return
        msg = (f"{len(out)} dangerous lair(s) on the way" + (f" for {who}" if who else "") + ": "
               + "; ".join(out[:4]) + (" …" if len(out) > 4 else ""))
        self.log(f"Heads up: {msg}. Preview route… shows them in red")
        end = tuple(mp.steps[-1].room) if mp.steps and getattr(mp.steps[-1], "room", None) else None
        wk, now = (end, frozenset(seen)), time.time()
        last = getattr(self, "_route_warned", None)
        if last and last[0] == end and now - last[1] < 600:
            return                      # (a re-plan of the same Go to: warned once already)
        self._route_warned = (end, now)
        ui = getattr(self.s, "on_route_warn", None)
        if ui is None or self.hurrying() or self._rushing():
            return
        self.hold("route warning", f"dangerous route — {self.ROUTE_WARN_SECS} s to cancel")
        self._route_warn_until = time.time() + self.ROUTE_WARN_SECS
        try:
            ui(msg, self.ROUTE_WARN_SECS)
        except Exception:
            self._route_warn_until = 0
            self.release("route warning")

    def route_warn_answer(self, go: bool):
        """The route warning's buttons (or its timer): Go now / no answer → walk on; Cancel → stop the Go to."""
        if not getattr(self, "_route_warn_until", 0):
            return
        self._route_warn_until = 0
        self.release("route warning")
        if not go:
            self.stop("Stopped: you cancelled the Go to at the dangerous-route warning")

    def _sneak_mode(self) -> bool:
        """Sneaking by: leading with Sneak by on, or following a leader that's sneaking by (or with our own auto-sneak)."""
        cfg = self.cfg
        if not cfg.sneak_cmd:
            return False
        if self.walking:
            return bool(cfg.sneak_by and cfg.auto_combat)
        try:
            if self.s.partysync.sneakby_leader():
                return True
        except Exception:
            pass
        return bool(cfg.auto_sneak and (getattr(self.x, "_following", None) or self.x.leader()))

    def _sneak_heal_room(self) -> bool:
        """Dan, 2026-12-09: "healing while sneaking by should only happen in non regen rooms and it should sneak
        immediately after… the second he steps foot into the room". A room with no monsters in it and no lair."""
        st = self.st
        if not st.room or (st.view and st.view.monsters):
            return False
        r = self.s.world.room(st.room)
        return not (r is not None and getattr(r, "lair", None))

    def _member_fighting(self):
        """Sneak by (leading): a party member started a fight in the last 8 s, here or with a monster that's here now
        (it followed us in). Dan, 2026-12-09: "Revolution broke sneak or isn't sneaking and engaged and Miserable kept
        running... that's when it's time to clear the room and start sneaking by again." The member's name, else None."""
        mf = getattr(self, "_member_fight", None)
        st = self.st
        if not mf or time.time() - mf[3] > 8 or not (st.view and st.view.monsters):
            return None
        if mf[2] == st.room and not mf[1]:
            return mf[0]
        if mf[1] and any(sh.lower() == mf[1] or sh.lower().endswith(mf[1]) or mf[1].endswith(sh.lower())
                         for sh, _r in st.view.monsters):
            return mf[0]
        return mf[0] if mf[2] == st.room else None

    def _loud_member(self):
        """A party member walking in seen — 3 times in the last 2 minutes — isn't sneaking (Dan, 12-12: a ranger
        sneaking by with a cleric that walked in 491 times — the monsters see the party anyway, so sneak by fights
        everything, like combat on). One failed sneak now and then isn't enough."""
        st = self.st
        party = {n.lower() for n in (st.party or {})}
        me = (self.cfg.my_name or "").lower()
        now = time.time()
        for who, ts in (getattr(st, "member_loud", None) or {}).items():
            # (report 12-13: solo after the party broke, an old record of Revolution walking in kept sneak by
            #  fighting — "Revolution isn't sneaking" with nobody else there. Only someone in the party now counts)
            if who.lower() != me and who.lower() in party and \
                    sum(1 for x in ts if now - x < 120) >= 3:
                return next((n for n in (st.party or {}) if n.lower() == who.lower()), who.capitalize())
        return None

    def _member_broke(self):
        """A party member whose sneak broke in this room in the last 30 s ('You notice X sneak…'), else None."""
        sb = getattr(self, "_sneak_broke", None)
        if sb and sb[0] == self.st.room and time.time() - sb[2] < 30:
            return sb[1]
        return None

    def _follow_sneak_filter(self, mobs, being_hit, leader):
        """Following a MudPilot leader that's sneaking by: don't start a fight it's walking past (Dan, 2026-12-04 — a
        follower attacking breaks everyone's sneak). Fight when hit, when the leader (or the party) is fighting here,
        or when a sneak broke here and the room isn't too stacked to win."""
        st = self.st
        key = (st.view_seq, st.room)
        lt = getattr(self.x, "_leader_target", None)
        names = ", ".join(sorted({sh for sh, _r in mobs}))
        if being_hit and getattr(self, "_attacked_room", st.room) != st.room and not st.in_combat:
            being_hit = False                        # (hit in the last room: the party walked on — 2026-12-04, the
                                                     #  basilisk's bites started a fight with the next room's monster)
        if lt and lt[0] and not any(sh.lower() == str(lt[0]).lower() for sh, _r in mobs):
            lt = None                                # (the leader's last target was in the room we left)
        if being_hit or st.in_combat:
            why = "being attacked" if being_hit else "in combat"
        elif lt and time.time() - lt[1] < 8:
            why = f"{leader} is fighting"
        elif self._member_broke():
            why = f"{self._member_broke()}'s sneak broke"
            stacked, est, hp = self._sneak_stacked(mobs)
            if stacked:
                if getattr(self, "_sneak_by_said", None) != key:
                    self._sneak_by_said = key
                    self.log(f"Sneak by ({leader}): {why}, but {names} is too much to fight (~{round(est)} damage "
                             f"against {hp} HP) — not starting it")
                return []
        else:
            if getattr(self, "_sneak_by_said", None) != key:
                self._sneak_by_said = key
                self.why("sneak_by_follow", room=st.room, leader=leader, skipped=[sh for sh, _r in mobs])
                self.log(f"Sneak by ({leader}): not attacking {names}")
            return []
        if getattr(self, "_sneak_by_said", None) != key + (why,):
            self._sneak_by_said = key + (why,)
            self.log(f"Sneak by ({leader}): {why} — fighting {names}")
        return mobs

    def _room_unsure(self) -> bool:
        """We cannot see the room well enough to call it empty.

        An empty st.view.monsters means one of two very different things: we looked and there is
        nothing here, or we have not looked since something changed. need_refresh is set on exactly
        the lines that make the picture doubtful — a kill, a *Combat Off*, a monster engaging us —
        and it clears within about 1.5 s once the look comes back, so this delays a sneak by a beat
        rather than stopping it. Only need_refresh: a stale view (the room we just stepped out of) is
        normal while walking, and blocking on that stopped the backstab blade going on between rooms.

        Dragon Nest, 12-17: our own 'eq' printed *Combat Off*, which wiped two live dragons out of
        the list, and every guard downstream read the empty list as "all clear"."""
        return bool(getattr(self.st, "need_refresh", False))

    def _follow_sneak(self):
        """Following a sneaking-by leader — or following with our own Sneak on (Dan, 2026-12-04: Revolution got
        '@auto-sneak on' and still walked in unhidden; a follower never walks a step, so it never sneaked): sneak in
        each room with no monsters, so we move hidden too (once a room). Not when it can't work (Stealth 0 or less,
        a raft, failing over and over, 'You may not sneak right now')."""
        cfg, st = self.cfg, self.st
        if self.walking or not cfg.sneak_cmd or st.sneaking or st.in_combat or st.resting:
            return
        if (st.view and st.view.monsters) or not st.room or self._room_unsure():
            return
        try:
            told = self.s.partysync.sneakby_leader()
        except Exception:
            told = None
        if not told and not (cfg.auto_sneak and (getattr(self.x, "_following", None) or self.x.leader())):
            return
        if getattr(self, "_follow_sneak_room", None) == (st.room, st.view_seq) or                 getattr(self, "_no_sneak_room", None) == st.room or self._sneak_hopeless():
            return
        self._follow_sneak_room = (st.room, st.view_seq)
        self.send(cfg.sneak_cmd)

    def _sneak_by_filter(self, mobs, being_hit):
        cfg, st = self.cfg, self.st
        if getattr(self, "_sneak_run", None) not in (None, st.room):
            self._sneak_run = None                   # (out of the stacked room)
        if not self.walking:
            self._follow_sneak()
        if not self.walking and cfg.auto_combat:
            try:
                leader = self.s.partysync.sneakby_leader()
            except Exception:
                leader = None
            if leader:
                return self._follow_sneak_filter(mobs, being_hit, leader) if mobs else mobs
        if not mobs or not cfg.sneak_by or not cfg.auto_combat or not self.walking:
            return mobs
        if self._bs_pending():
            self._sneak_run = None
            return mobs                              # our own backstab's on its way in: see this fight through
        key = (st.view_seq, st.room)
        names = ", ".join(sorted({sh for sh, _r in mobs}))
        if being_hit and not st.in_combat and getattr(self, "_attacked_room", st.room) != st.room:
            being_hit = False                        # (report 12-13: a dae asp's lunges in the last room, within the
                                                     #  6 s window, read as 'being attacked' in the next one and the
                                                     #  walker backstabbed a whipvine it was sneaking past)
        if being_hit:
            why = "being attacked"
        elif self._loud_member():
            lm = self._loud_member()
            ns = (getattr(self, "_no_sneak_members", None) or {}).get(lm.lower())
            why = f"{lm} isn't sneaking ({ns[0]}" + ")" if ns and time.time() - ns[1] < 1800 else \
                f"{lm} isn't sneaking (walks in seen)"
            why += " — the party can't sneak by"
        elif self._member_broke():
            why = f"{self._member_broke()}'s sneak broke (noticed sneaking in)"
        elif self._member_fighting():
            why = f"{self._member_fighting()} is fighting here — clearing the room"
        elif not st.sneaking:
            why = "not sneaking here (it broke or couldn't be done)"
        else:
            seers = sorted({sh for sh, rec in mobs if self._sees_hidden(rec)})
            why = f"{', '.join(seers)} sees hidden" if seers else None
        key = key + (why,)                           # (a sneak breaking after we'd walked past: said too)
        if why is None:
            if getattr(self, "_sneak_by_said", None) != key:
                self._sneak_by_said = key
                self.why("sneak_by", room=st.room, skipped=[sh for sh, _r in mobs])
                self.log(f"Sneak by: sneaking past {names}")
            return []
        stacked, est, hp = self._sneak_stacked(mobs)
        if stacked and not self._held_now():
            self._sneak_run = st.room
            if getattr(self, "_sneak_by_said", None) != key:
                self._sneak_by_said = key
                self.why("sneak_run", room=st.room, est=round(est), hp=hp, mobs=[sh for sh, _r in mobs])
                self.log(f"Sneak by: {why}, but {names} is too much to fight (~{round(est)} damage against {hp} HP) "
                         "— running on")
            return []
        self._sneak_run = None
        if getattr(self, "_sneak_by_said", None) != key:
            self._sneak_by_said = key
            self.log(f"Sneak by: {why} — fighting {names}")
        return mobs

    HOLD_ABILS = (74, 71)       # MME: held / paralysed / entangled / knocked down (74), stunned / asleep (71)

    def mob_holds(self, rec) -> str:
        """The name of a hold / knock-down / stun this monster can put on you (MME's attacks: a spell it casts, or
        one a hit carries — the hill troll's shoulder bash is a knockdown), or ''."""
        if not rec:
            return ""
        cache = self.__dict__.setdefault("_holds_cache", {})
        key = rec.get("num") or rec.get("name")
        if key in cache:
            return cache[key]
        spells = getattr(self.s.world, "spells", None) or {}
        found = ""
        for a in ((rec.get("attack_data") or {}).get("att") or []):
            ids = [a.get("hit_spell")] + ([a.get("acc")] if a.get("type") == 2 else [])
            for sid in ids:
                sp = spells.get(sid) if sid else None
                if sp and any(int(ab[0]) in self.HOLD_ABILS for ab in (sp.get("abils") or []) if ab):
                    found = sp.get("Name") or "a hold"
                    break
            if found:
                break
        cache[key] = found
        return found

    def _eco_filter(self, mobs):
        """Eco travel: walk past bandits, thugs and little spiders — they'd only scratch you — and stop
        for what's worth it (sandworms at 40+) or what actually hurts. Below the Eco HP % (or once one
        hits harder than the limit) everything on you is fought as usual."""
        # (the timed pyramid: the leader runs past them — followers fight what's on them as they go. Every
        #  character gets the 'time is running out' message, and nobody attacked anything: Dan, 2026-11-04)
        following = bool(getattr(self.x, "_following", None))
        if mobs and ((self.hurrying() and not following) or self.in_deadly()):
            st = self.st
            if st.max_hp and st.hp_pct() < int(self.cfg.eco_hp_pct or 60):
                return mobs
            if getattr(self, "_hurry_said", None) != st.view_seq:
                self._hurry_said = st.view_seq
                self.log("Timed pyramid: running past " + ", ".join(sorted({sh for sh, _r in mobs})))
            return []
        if not mobs or not self.eco_active():
            return mobs
        st = self.st
        # (a party member fighting the little ones that follow us is fine — Dan: they kill them on the run. What
        #  leaves them behind is a knock-down, and that holds the walk: see 'member down' in note_line)
        worth, hit = self.eco_limits()
        if st.max_hp and st.hp_pct() < int(self.cfg.eco_hp_pct or 60):
            return mobs
        me = (self.cfg.my_name or "").lower()
        if any(n.lower() != me and int((i or {}).get("hp") or 100) < int(self.cfg.eco_hp_pct or 60)
               for n, i in (st.party or {}).items()):
            return mobs                     # a member's hurt: fight what's here, same as when you are (Dan, 12-12)
        hits = getattr(self, "_eco_hits", {})
        in_party = len(st.party or {}) > 1
        held_names, aggr_names = set(), set()
        keep, skip = [], []
        for shown, rec in mobs:
            name = (rec["name"] if rec else shown).lower()
            avg = ((rec or {}).get("attack_data") or {}).get("mme_avg") or 0
            seen = max([v for k, v in hits.items() if name in k or shown.lower() in k] or [0])
            ct = getattr(self, "_cast_target", None)
            fighting = st.in_combat and ct and ct.lower() in shown.lower()
            mt = (getattr(self, "_melee_target", None) or "").lower()
            if not fighting and mt and getattr(self, "_melee_on", False) and mt in (name, shown.lower()) and \
                    (st.in_combat or time.time() - getattr(self, "_attack_sent_at", 0) < 3.5):
                # (report 12-11, ranger: sat down to wait for the party, a lizard walked in — Eco is off while resting,
                #  so the backstab went out; standing up turned Eco back on and the walk left mid-fight. A monster we've
                #  already swung at is in the fight, like one we've cast at: finish it)
                fighting = True
            # (Dan, 12-10: "in a party, not ignore monsters that can hold, or knock you off your feet" — one held or
            #  knocked down as we run past is left behind; killing it keeps the party together)
            holder = in_party and getattr(self.cfg, "eco_fight_holders", True) and self.mob_holds(rec)
            if holder:
                held_names.add(f"{shown} ({holder})")
            aggr = self.is_aggressive(rec, shown)    # (12-12 report: attacks on sight — never walked past)
            if aggr:
                aggr_names.add(shown)
            if self._is_hunted(rec) or fighting or (rec and rec["exp"] >= worth) or avg >= hit or seen >= hit \
                    or holder or aggr or time.time() - getattr(self, "_aggro", {}).get(shown.lower(), 0) < 30:
                keep.append((shown, rec))           # (one already swinging at you is in the fight: finish it)
            else:
                skip.append((shown, rec))
        if skip and not keep and st.max_hp and int(self.cfg.eco_pack_pct or 0):
            # one locust is nothing; ten following you are. What counts is what they actually do to you — at
            # level 50 a room of orc rogues mostly misses — so: the last round's damage (6 s) against the limit
            took = sum(d for t, d in getattr(self, "_eco_taken", []) if time.time() - t < 6)
            if took >= st.max_hp * int(self.cfg.eco_pack_pct) / 100:
                if getattr(self, "_pack_said", None) != st.room:
                    self._pack_said = st.room
                    self.log(f"Eco: {len(mobs)} here hit you for {took} last round "
                             f"(≥ {self.cfg.eco_pack_pct}% HP) — clearing the room")
                keep, skip = list(mobs), []
        if held_names and getattr(self, "_holder_said", None) != st.room:
            self._holder_said = st.room
            self.log("Eco: fighting " + ", ".join(sorted(held_names)) + " — it can hold or knock someone down, and "
                     "the party stays together")
        if aggr_names and getattr(self, "_aggr_said", None) != st.room:
            self._aggr_said = st.room
            self.log("Eco: fighting " + ", ".join(sorted(aggr_names)) + " — it attacks on sight")
        if keep and skip:
            # stopping here anyway (the leader's worth it): take the whole room — an area spell gets them all
            # for the price of one, and the rest would only keep swinging at you while you fight
            keep, skip = list(mobs), []
        if skip and getattr(self, "_eco_said", None) != (st.view_seq if not keep else None, st.room):
            self._eco_said = (st.view_seq if not keep else None, st.room)
            self.why("eco_skip", room=st.room, skipped=[sh for sh, _r in skip], kept=[sh for sh, _r in keep],
                     worth=worth, hit=hit)
            if not keep:
                names = ", ".join(sorted({sh for sh, _r in skip}))
                self.log(f"Eco: walking past {names} (under {worth:,} exp, hits under {hit})")
        return keep

    # MME alignment: 0 Good, 1 Evil, 2 Chaotic evil, 3 Neutral, 4 Lawful good, 5 Neutral evil, 6 Lawful evil
    GOOD_ALIGNS, NEUTRAL_ALIGNS = {0, 4}, {3}

    def _evil_refused_line(self, why="your evil warnings are on"):
        """'To do this action, you must turn off your evil warnings.' — the game won't let this character swing at a
        good monster (report 12-15: 'aa Dhelvanen' every 3.5 s for minutes with 'Also attack good monsters' ticked).
        The target goes on a this-session leave-alone list; nothing in settings changes."""
        ac = getattr(self, "_attack_cmd", None)
        if not ac or time.time() - (ac[1] or 0) > 6:
            return
        words = str(ac[0] or "").split()
        sh = None
        if self.st.view and len(words) > 1:
            tail = " ".join(words[1:]).lower()
            for shown, rec in self.st.view.monsters:
                for nm in {shown.lower(), ((rec or {}).get("name") or "").lower(), self.target_word((shown, rec)).lower()}:
                    if nm and (tail == nm or nm.endswith(tail) or tail.endswith(nm)):
                        sh = ((rec or {}).get("name") or shown).lower()
                        break
                if sh:
                    break
        if not sh and len(words) > 1:
            sh = " ".join(words[1:]).lower()
        if not sh:
            return
        ref = self.__dict__.setdefault("_evil_refused", set())
        if sh not in ref:
            ref.add(sh)
            # (Dan, 12-17: "if the game won't let me attack good monsters it shouldn't continuously retry" — one
            #  refusal on a good monster covers every good monster this session, not just that one)
            rec = next((r for _s, r in ((self.st.view.monsters if self.st.view else None) or [])
                        if r and (r.get("name") or "").lower() == sh), None) or self.s.world.monster_names.get(sh)
            if rec and int(rec.get("align") or 0) in self.GOOD_ALIGNS:
                if not getattr(self, "_good_refused", False):
                    self._good_refused = True
                    self.log(f"The game won't let you attack {sh} ({why}) — leaving every good monster alone "
                             f"this session")
            else:
                self.log(f"The game won't let you attack {sh} ({why}) — leaving it alone this session")
        self._attack_cmd = None

    def _evil_blocked(self, shown, rec) -> bool:
        if getattr(self, "_good_refused", False) and rec and int(rec.get("align") or 0) in self.GOOD_ALIGNS:
            return True
        ref = getattr(self, "_evil_refused", None)
        if not ref:
            return False
        return ((rec or {}).get("name") or shown).lower() in ref or shown.lower() in ref

    def _boss_refused(self, b) -> bool:
        """Hunt 12-20 (fight2): a good boss the game won't let you attack this session (_evil_blocked: 'won't let you
        attack templar (your evil warnings are on)' — every good monster) that won't go for you either (you're not
        evil): nothing to stop before, wall off or get ready for. Dimebag (attack good on), 12-20 10:38 refused the
        templar, then 10:59 'Going round Mayor Godfrey, boatman's room (107 more rooms, 239 steps)' — to get to the
        raft seller, round two good NPCs it could no longer fight; 13:49 / 16:04 round the Mayor again."""
        try:
            return bool(b) and self._evil_blocked(b.get("name") or "", b) and not self._me_evil()
        except Exception:
            return False

    def hostile(self, rec) -> bool:
        """Good/Lawful good (guards, the mayor) → you'd get evil points: leave them.
        Neutral (wild turkey, shopkeepers, healers) → not hostile: leave them.
        Evil → fair game. Anything that attacks you is fought back regardless.
        Your own Enemy / Neutral / Friend for it (Game Data → Monsters, '@enemy <name>') comes first."""
        from .gamerules import eff
        mf = getattr(self.s, "monfind", None)
        if mf is not None and mf.holds_off(rec.get("name")):
            return False                 # @find: located, not fought (it's still fought back if it attacks)
        att = eff(self.cfg, "monster_attitude").get((rec.get("name") or "").lower())
        if att in ("enemy", "passive"):
            return True
        if att in ("neutral", "friend", "run"):
            return False
        al = int(rec.get("align") or 0)
        if al in self.GOOD_ALIGNS:
            return bool(self.cfg.attack_good)
        if al in self.NEUTRAL_ALIGNS:
            return bool(self.cfg.attack_neutral)   # neutral (wild turkey, shopkeepers…) isn't hostile
        return True

    def _passive(self, shown, rec) -> bool:
        """Set Passive (Game Data → Monsters): it won't start a fight, and isn't fighting us now."""
        from .gamerules import eff
        nm = ((rec or {}).get("name") or shown or "").lower()
        return eff(self.cfg, "monster_attitude").get(nm) == "passive" and not self._attacked_me(shown)

    def _passive_pick(self, mobs):
        """Passive monsters (12-24, Dan: the Rhudaur monks, the pyramid's stronghold guards — 'they will attack when
        provoked, but otherwise are harmless'): one at a time. While anything else is here, or one's already on us,
        the idle ones wait; resting (or under a rest line) they're left alone and the rest goes on with them in the
        room. So six monks = kill one, rest, kill the next, not 'six monsters, too many'."""
        idle = [m for m in mobs if self._passive(*m)]
        if not idle:
            return mobs
        busy = [m for m in mobs if m not in idle]
        if busy:
            return busy
        if self.st.resting or self._under_rest_line():
            return []
        return idle[:1]

    _lure = None           # a lure under way (see _lure_tick)
    LURE_WAIT = 6.0        # longest wait for the gap between rounds before going anyway
    LURE_GIVE_UP = 2       # lures in a row that brought nothing out: stop luring this room for a while
    LURE_REST_SECS = 600

    def _lure_tick(self, mobs, being_hit) -> bool:
        """12-24 (Dan): "Luring works best when running in mid round, engaging, and getting out before the round goes
        off." More monsters here than Settings → Combat 'Lure when mobs >': wait for a round to go off, attack one
        with the plain attack (a backstab keeps you sneaking and nothing follows), step straight back the way we came,
        fight what followed there, then walk back in — and again while there are still too many. True = this tick
        is the lure's."""
        cfg, st, now = self.cfg, self.st, time.time()
        lu = getattr(self, "_lure", None)
        if lu is None:
            n = int(getattr(cfg, "lure_above", 0) or 0)
            if n <= 0 or len(mobs) <= n or not cfg.auto_combat or not self.walking or not self.path:
                return False
            if st.party and len(st.party) > 1 and not self.x.leading():
                return False                       # a follower goes where the leader goes
            if self.in_deadly() or self._rushing() or not st.room or len(st.history) < 2:
                return False
            if st.in_combat and now - getattr(self, "_room_at", (None, now))[1] > 4:
                return False                       # already in a fight here a while: just fight it
            back = st.history[-2]
            if back == st.room:
                return False
            if time.time() < (getattr(self, "_lure_off", {}) or {}).get(st.room, 0):
                return False                       # nothing came out the last few times: fight it as usual
            w = self.s.world
            here, there = w.room(st.room), w.room(back)
            out = next((d for d, ex in (here.exits.items() if here else []) if ex.to == back and ex.kind == "normal"), None)
            inn = next((d for d, ex in (there.exits.items() if there else []) if ex.to == st.room and ex.kind == "normal"),
                       None)
            if not out or not inn or (st.view and st.view.exits and out not in st.view.exits):
                return False
            self._lure = lu = {"phase": "wait", "room": st.room, "back": back, "out": out, "in": inn, "t": now,
                               "n": len(mobs)}
            self.log(f"{len(mobs)} monsters here (lure above {n}) — luring some out to the room {DIR_WORDS.get(out, out).lower()}")
        ph = lu["phase"]
        if ph == "wait":
            if st.room != lu["room"]:
                self._lure = None
                return False
            left = self.s.clock.left()
            if left is not None and not (left[1] >= 0.55 and left[0] > 1.0) and now - lu["t"] < self.LURE_WAIT:
                self.status = "Luring — waiting for the round to go off"
                return True
            tgt = self.target_word(mobs[0]) if mobs else ""
            atk = (cfg.attack_cmd or "a {target}").format(target=tgt)
            self.send(atk.strip())
            self.send(lu["out"].lower())
            lu.update(phase="out", t=now)
            self.status = f"Luring {tgt} — stepping {DIR_WORDS.get(lu['out'], lu['out']).lower()}"
            return True
        if ph == "out":
            if st.room == lu["back"]:
                if mobs or st.in_combat:
                    lu.update(phase="fight", t=now)
                    self._lure_none = 0
                    self.log(f"Lured {', '.join(sh for sh, _r in mobs) or 'a monster'} out")
                    return False                   # fight it here (the walk waits: walk())
                p = float(getattr(self.s.clock, "period", 5.0) or 5.0)
                if now - lu["t"] > p + 3:
                    self._lure_none = getattr(self, "_lure_none", 0) + 1
                    if self._lure_none >= self.LURE_GIVE_UP:
                        self.__dict__.setdefault("_lure_off", {})[lu["room"]] = now + self.LURE_REST_SECS
                        self._lure_none = 0
                        self.log("Nothing followed — fighting that room as usual for a while")
                    self.send(lu["in"].lower())
                    lu.update(phase="return", t=now)
                self.status = "Luring — seeing what follows"
                return True
            if now - lu["t"] > 5:
                self._lure = None                  # the step out never happened (a door, held): fight as usual
                self.__dict__.setdefault("_lure_off", {})[lu["room"]] = now + self.LURE_REST_SECS
                self.log("Couldn't step out to lure — fighting here")
                return False
            return True
        if ph == "fight":
            if mobs or st.in_combat or st.resting or self._under_rest_line() or st.room != lu["back"]:
                if st.room != lu["back"] and not st.in_combat and not mobs:
                    self._lure = None              # moved off (a run, a Go to): the lure's over
                return False                       # fight / loot / rest as usual; the walk waits
            self.send(lu["in"].lower())
            lu.update(phase="return", t=now)
            self.status = "Lured ones done — going back in"
            return True
        if ph == "return":
            if st.room == lu["room"] or now - lu["t"] > 6:
                self._lure = None
                return False
            return True
        self._lure = None
        return False

    def _run_from_here(self):
        """The name of a monster in this room whose attitude is Run (Dan 12-14: 'there's a couple monsters that should
        be run by default… the gigantic black ooze'), or None. A party follower leaves it to the leader (its @panic
        brings everyone along)."""
        st = self.st
        mons = (st.view.monsters if st.view else None) or []
        if not mons or not st.room:
            return None
        if st.party and len(st.party) > 1 and not self.x.leading():
            return None
        from .gamerules import eff
        att = eff(self.cfg, "monster_attitude")
        for _sh, rec in mons:
            nm = ((rec or {}).get("name") or _sh or "").lower()
            if att.get(nm) == "run":
                return nm
        return None

    def _quest_npc(self, rec) -> bool:
        """rec is this room's quest NPC (board_fixes.QUEST_NPCS) — never attacked, never in an area spell."""
        if not rec or not self.st.room:
            return False
        from .board_fixes import quest_npc
        t = quest_npc(self.s.world, self.st.room)
        if t and rec.get("num") == t[1]:
            return not self._npc_twin(rec)
        # (Dan, 12-21: Omni killed the sleazy shopkeeper in Dark-Elf City — MME calls him evil, so he was fair game; he
        #  hands out the glowing key for the opal brooch, and dead he can't. An NPC MME says gives an item (talk / ask /
        #  trade: world.npc_gives) and that's worth no exp is never started on — unless you've marked it Enemy)
        if (rec.get("exp") or 0) <= 0 and rec.get("num") in self._giver_npcs() and not self._marked_enemy(rec):
            return not self._npc_twin(rec)
        return False

    def _giver_npcs(self) -> set:
        w = self.s.world
        c = getattr(w, "_giver_npc_cache", None)
        if c is None or c[0] is not getattr(w, "npc_gives", None):
            nums = {g.get("monster") for lst in (getattr(w, "npc_gives", None) or {}).values() for g in (lst or [])
                    if isinstance(g, dict) and g.get("monster")}
            c = w._giver_npc_cache = (getattr(w, "npc_gives", None), nums)
        return c[1]

    NPC_TURNED_SECS = 30

    def _npc_twin(self, rec):
        """Review 2026-11-29: the friendly Enigma Lord (#755) never swings; once hit he turns into the hostile one
        (#921) under the same name, alone in the room — read as the NPC, so never fought while it kicked us. The room's
        quest NPC that swung at us (or a party member) lately while the only one of its name here → its twin's
        record, else None. Lapses 30 s after the last swing."""
        tw = getattr(self, "_npc_turned", None)
        if not rec or not tw or tw[0] != self.st.room or time.time() - tw[1] > self.NPC_TURNED_SECS:
            return None
        return tw[2] if rec.get("num") == tw[3] else None

    def _note_npc_turned(self, sl):
        """'sl' (a shown name) just swung at us or the party: if it's the room's quest NPC, alone, it's the twin."""
        st = self.st
        from .board_fixes import quest_npc
        t = quest_npc(self.s.world, st.room) if st.room else None
        if not t:
            return
        same = [r for sh, r in st.view.monsters if sh.lower() == sl]
        if len(same) != 1 or not same[0] or same[0].get("num") != t[1]:
            return                                   # two of that name: gamestate tells the twin from the NPC
        w = self.s.world
        alts = [a for a in (getattr(w, "dup_names", None) or {}).get((same[0].get("name") or "").lower(), [])
                if a.get("num") != t[1]]
        if alts:
            twin = max(alts, key=lambda a: (a.get("in_game") or 0, a.get("exp") or 0))
            self._npc_turned = (st.room, time.time(), twin, t[1])

    def _attacked_me(self, shown) -> bool:
        # (Qzyphus 12-07: one male slave he hit himself punched back, and for 2 minutes every male slave — the rest of
        # that room, then a lone one two streets away — was 'attacking us'. It's by name, so: this room only, and
        # the fight's *Combat Off* clears it; one still swinging is noted again at its next swing)
        sl = shown.lower()
        t = getattr(self, "_aggro", {}).get(sl)
        if not (t and time.time() - t < 120):
            return False
        r = getattr(self, "_aggro_room", {}).get(sl)
        if not (r is None or self.st.room is None or r == self.st.room):
            return False
        # (Grimor 12-23, 0.8.310: emerald guardians set to Friend slashed Dimebag; the party stepped out, and a minute
        #  later Grimor walked back in alone and MudPilot opened with 'aa emerald guardian' — two guardians, dead in
        #  one round.) One you've marked Friend / Neutral / Run is fought back only while it's swinging at you, or
        #  for a few seconds after it went for one of the party — not on sight later
        try:
            from .gamerules import eff
            att = eff(self.cfg, "monster_attitude").get(sl)
        except Exception:
            att = None
        if att in ("friend", "neutral", "run") and getattr(self, "_aggro_who", {}).get(sl) != "me" \
                and time.time() - t > self.MATE_AGGRO_SECS:
            return False
        return True

    MATE_AGGRO_SECS = 8

    def _note_aggro(self, text):
        """Remember a non-hostile mob that hits or attacks us, so we defend ourselves."""
        st = self.st
        if not st.view or not st.view.monsters:
            return
        low = text.lower()
        me = (self.cfg.my_name or "").lower()
        mates = [n.lower() for n in (st.party or {}) if n.lower() != me]
        mate = next((n for n in mates if re.search(r"\b(?:at|attacks|hits|slashes|bites|stabs|smashes|crushes|claws|"
                                                  r"punches|kicks|lashes|whips|burns|strikes|stings)\s+"
                                                  + re.escape(n) + r"\b", low)), None)
        if mate:
            # it's on a party member: eco doesn't walk past it (Buddy, level 1, behind a level-55 leader)
            for shown, _rec in st.view.monsters:
                sl = shown.lower()
                if low.startswith((sl, "the " + sl, "a " + sl, "an " + sl)):
                    self._aggro = getattr(self, "_aggro", {})
                    self._aggro[sl] = time.time()
                    self.__dict__.setdefault("_aggro_room", {})[sl] = st.room
                    if self.__dict__.setdefault("_aggro_who", {}).get(sl) != "me" or \
                            time.time() - self._aggro.get(sl, 0) > 120:
                        self._aggro_who[sl] = "mate"
                    self._note_npc_turned(sl)
                    rest_ = low[low.index(sl) + len(sl):].split()
                    if '"' not in low and not NPC_REPLY_RE.search(low) and \
                            not (rest_ and rest_[0] in self.FRIENDLY_VERBS):
                        self._learn_aggressive(shown, _rec, victim=mate)
            return
        if not re.search(r"\byou\b.*(?:damage|!)|attacks you|at you", low):
            return
        if '"' in low:
            return                                   # it's talking ('The bishop says, "Have you found the chalice?"')
        if NPC_REPLY_RE.search(low):
            return                                   # "old sea captain has nothing to tell you!" — an answer to an ask
        for shown, _rec in st.view.monsters:
            sl = shown.lower()
            if low.startswith((sl, "the " + sl, "a " + sl, "an " + sl)) and " you" in low[len(sl):]:
                rest = low[low.index(sl) + len(sl):].split()
                if rest and rest[0] in self.FRIENDLY_VERBS:
                    continue                         # "The bishop smiles at you hopefully" — Buddy smashed him
                    # for it, turning in the chalice (Dan, 2026-11-05)
                self._aggro = getattr(self, "_aggro", {})
                self._aggro[sl] = time.time()
                self.__dict__.setdefault("_aggro_room", {})[sl] = st.room
                self.__dict__.setdefault("_aggro_who", {})[sl] = "me"
                self._note_npc_turned(sl)
                self._learn_aggressive(shown, _rec)
                # (0.8.227.11, Dan: meditating, a crab walked in and swung for three rounds before MudPilot fought
                #  back — every swing missed, and 'being hit' was only an HP drop; with min mobs 3 a lone crab
                #  wasn't worth starting on.) A swing at you, hit or miss, is being attacked.
                self._attacked_at = time.time()
                self._attacked_room = self.st.room

    # ---- monsters that attack on sight (12-12 report: Eco walked past ones that then swung). MME has no such flag
    #  (evil alignment covers nearly everything Eco is for), so: learned — one that swings at us or a party member
    #  before any of us went for it. Kept per board (aggressive_monsters.json); Eco never walks past those.
    PROVOKE_SECS = 60

    def _aggr_file(self):
        from . import config as _cfgmod
        return os.path.join(_cfgmod.board_dir(self.s.settings.board), "aggressive_monsters.json")

    def _aggr_names(self) -> dict:
        d = self.__dict__.get("_aggr_set")
        if d is None:
            d = {}
            try:
                import json
                with open(self._aggr_file(), encoding="utf-8") as f:
                    d = {str(k).lower(): v for k, v in (json.load(f) or {}).items()}
            except Exception:
                d = {}
            self._aggr_set = d
        return d

    def is_aggressive(self, rec, shown="") -> bool:
        """Learned: this monster has attacked us / the party unprovoked."""
        nm = ((rec or {}).get("name") or shown or "").lower()
        if not (nm and nm in self._aggr_names()):
            return False
        # (Dan, 12-23: "guards are non hostile unless evil" — the elite guardsman was learned on 12-22 when it cleaved
        #  an evil member of another player's party, and Town Square then read as a dangerous lair for Tommy.) A good
        #  monster goes only for evil characters: attacks on sight only when this party has one — or when it went for
        #  one of us who isn't (learned since: a {"t", "victim"} entry; the old bare-time ones can't tell)
        if self._good_rec(rec) and not self._party_evil() and not isinstance(self._aggr_names()[nm], dict):
            return False
        return True

    def _good_rec(self, rec) -> bool:
        return bool(rec) and rec.get("align") is not None and int(rec.get("align") or 0) in self.GOOD_ALIGNS

    def _evil_name(self, name) -> bool | None:
        """Game Data → Players' alignment for a character: True evil, False not, None not known."""
        try:
            p = self.s.players.get(name, create=False)
        except Exception:
            p = None
        a = ((p or {}).get("alignment") or "").lower()
        if not a:
            return None
        return any(x in a for x in self.EVIL_ALIGNS)

    def _note_provoke(self, text):
        """We or a party member went for a monster here ('You swing at …', 'Grimor moves to attack …', an area
        spell): its swing back isn't 'attacks on sight'."""
        st = self.st
        if not st.view or not st.view.monsters or not text:
            return
        low = text.lower().strip()
        me = (self.cfg.my_name or "").lower()
        first = re.sub(r"'s$", "", low.split()[0].rstrip(",.!")) if low.split() else ""
        ours = first in ("you", "your") or first == me or \
            any(first == n.lower() for n in (st.party or {}))
        if not ours:
            return
        pv = self.__dict__.setdefault("_provoked_at", {})
        now = time.time()
        if len(pv) > 400:
            # (memgrow 12-21: one entry per monster and room ever hit, kept for good; only the last PROVOKE_SECS count)
            for k in [k for k, t in pv.items() if now - t >= self.PROVOKE_SECS]:
                del pv[k]
        if re.search(r"\beveryone\b|sweeping gesture|your foes|\bgestures\b|\bchants\b|\binvokes\b", low):
            pv[("*", st.room)] = now
        for m in st.view.monsters:
            shown, rec = m if isinstance(m, tuple) else (str(m), None)
            for nm in {shown.lower(), ((rec or {}).get("name") or "").lower()} - {""}:
                if nm in low:
                    pv[(shown.lower(), st.room)] = now

    def _provoked(self, sl) -> bool:
        pv = getattr(self, "_provoked_at", None) or {}
        now, room = time.time(), self.st.room
        return any(now - pv.get((k, room), 0) < self.PROVOKE_SECS for k in (sl, "*"))

    def _learn_aggressive(self, shown, rec, victim=None):
        """shown swung at us / a party member: if none of us went for it first, it attacks on sight."""
        sl = shown.lower()
        if self._provoked(sl) or self._quest_npc(rec):
            return
        good = self._good_rec(rec)
        if good:
            # (Dan, 12-23) a guard / good monster goes for evil characters: on an evil member — or one we don't know
            # the alignment of — that's them, not the monster. On us or a member known not to be evil: it's real
            if (self._me_evil() if victim is None else self._evil_name(victim) is not False):
                return
        nm = ((rec or {}).get("name") or shown).lower()
        d = self._aggr_names()
        if nm in d and not (good and not isinstance(d[nm], dict)):
            return
        d[nm] = {"t": int(time.time()), "victim": victim or "me"} if good else int(time.time())
        try:
            import json
            from . import jsonfile             # (atomic: a crash mid-write lost the list — 12-20)
            jsonfile.save(self._aggr_file(), d, indent=0, sort_keys=True)
        except Exception:
            pass
        self.log(f"{nm} attacks on sight — Eco won't walk past it")

    FRIENDLY_VERBS = FRIENDLY_VERBS
    HURT_HINT_RE = re.compile(r"\byou\b.*(?:damage|!)|attacks? you|at you|\byour?\b.*\b(?:burn|sear|scorch|poison|"
                              r"bleed|drain|hurt|wound|blood)", re.I)

    # (0.8.201, bug hunt: "You slap / jumpkick / critically … / surprise …" weren't ours, so the stall watchdog fired
    # mid-fight; any "You <verb> … for N damage!" is our own hit, as combatlog reads it)
    OWN_ATTACK_RE = re.compile(r"^you (?:make a|cast|draw|attempt|hit|miss|swing|slash|stab|bash|smash|punch|kick|"
                               r"strike|crush|lunge|fire|shoot|backstab|fail|slap|jumpkick|critically|surprise|glow|summon|raise your palm)"
                               r"|^your (?:spell|attack|blow|strike)|^you (?!gain\b|lose\b)[a-z].* for \d+ damage!"
                               # 0.8.224 (real logs: 103 of 106 watchdog re-sends came mid-spell): the game's spell lines
                               r"|^your (?!.*\bheal)[a-z].* for \d+ damage!|^.*\byour foes for \d+ damage"
                               r"|^you raise your hands|^you move your hands|^your foes .* for \d+ damage"
                               r"|^you reach out and touch|\bdrains .* of life for \d+ damage",
                               re.I)

    def _stall_check(self, now):
        """pMUD's stall watchdog: still being hit, but no attack of ours for a while (a repeating spell can stop
        without a *Combat Off*) — attack again rather than stand there."""
        st, cfg = self.st, self.cfg
        secs = float(cfg.stall_secs or 0)
        if not secs or not st.in_combat or now - self._attacked_at > 6:
            return
        ac = getattr(self, "_attack_cmd", None)
        last = max(getattr(self, "_own_attack_at", 0), getattr(self, "_cast_sent_at", 0),
                   getattr(self, "_area_armed", 0) or 0, getattr(self, "_last_hit_at", 0) or 0,
                   getattr(self, "_attack_sent_at", 0) or 0, ac[1] if ac else 0)
        # (bug hunt 2026-11-29: the attack we just sent counts — melee only sets _attack_sent_at, and a laggy
        #  *Combat Off* zeroes _area_armed; Buddy's watchdog fired 59 times right after a fresh smash)
        if now - last < secs:
            return
        if self.ready("stall_said", 20):
            self.log(f"No attack of ours {f'for {now - last:.0f} s' if last else 'yet'} while being hit — attacking again")
        self._cast_target, self._last_spell, self._area_armed = None, None, 0
        self._cool["cast"] = 0
        self._cast_sent_at = now

    def fight(self, mobs):
        st, cfg = self.st, self.cfg
        now_ = time.time()
        if now_ < getattr(self, "_sys_out_until", 0) and now_ - (getattr(st, "_sys_sent", 0) or 0) < 6:
            return                                  # a sys goto is going out: no re-engaging in the meantime
        ka = getattr(self, "_kill_at", 0)
        if ka and now_ - ka < 3 and st.view is not None and (st.view.t or 0) < ka:
            # something just died: this monster list is from before — wait for the room to show again rather than
            # cast into an empty room ("Your spell has no effect in this room!", 192 times in one of Evolution's runs)
            return
        ms = getattr(st, "move_sent_at", 0)
        if ms and now_ - ms < 4 and not st.in_combat and (st.view is None or ms > (st.view.t or 0)) and \
                any(e[0] == "move" for e in (st.pending or [])):
            # a step's gone out and the next room isn't in yet: this list is the room we're leaving (report 12-13:
            # 'e', then 'bs fierce dark mage' — "Your command had no effect", the mage was a room behind)
            return
        ac0 = getattr(self, "_attack_cmd", None)
        if st.in_combat and getattr(self, "_bs_try", None) and ac0 and self.BS_RE.match(str(ac0[0] or "")):
            self._bs_wait = now_                    # the backstab started the fight: did it land? (as below)
            self._bs_try = None
        bw0 = getattr(self, "_bs_wait", None)
        if st.in_combat and bw0 and now_ - bw0 <= self._bs_land_secs() and not (st.max_hp and st.hp_pct() < 50):
            # our backstab's still to land: nothing else this fight until it does (0.8.227.105 regression, report
            # 12-13: a spell picked here was held by send() — but fight() then marked melee off, and the next tick
            # sent 'bs' again: *Combat Off* / *Engaged*, the backstab thrown away and the usual weapon back on)
            self.status = f"Backstabbing {mobs[0][0] if mobs else ''}".strip()
            return
        self._stall_check(now_)
        ac_ = getattr(self, "_attack_cmd", None)
        if not st.in_combat and self.x._casts_this_fight and \
                now_ - max(ac_[1] if ac_ else 0, getattr(self, "_last_spell_at", 0) or 0) > 8:
            # out of combat and nothing sent at a monster for a while: a new fight, whatever *Combat Off* we missed
            # (or took for our own) — 'Max casts' starts over rather than opening on melee
            self.x._casts_this_fight = 0
        # Cast = single-target attack spells, Nuke = area spells (Dan, 2026-11-11: "nuke is aoe spells")
        # (a boss with a respawn timer: Max casts is a scripting saver — no limit there; Dan 12-20)
        nuke = (self.cast_on() or cfg.auto_nuke) and (self.x.may_cast_attack() or
                                                    self.boss_spends(mobs[0][1] if mobs else None))
        if not nuke and self.x.last_cast_pending(float(cfg.spell_round_secs or 4.5) + 1.5):
            # 'Max casts' just used up: let that last cast's round go off before the attack replaces it (Grimor
            # 12-02, Max casts 1: "harm kobold thief" then "a kobold thief" at once — the spell never fired)
            self.status = f"Letting the spell go off at {mobs[0][0]} before melee"
            return
        n_mobs = len(mobs)
        area_ok = nuke and self.area_ok(n_mobs)
        mob = mobs[0]
        tgt = self.target_word(mob)
        rec = mob[1]
        # dangerous fight: curse first (e.g. mystic mist), then the hardest-hitting spells
        risky = self.fight_is_dangerous(mobs)
        sb_ = self.s.spellbook
        if risky and cfg.danger_opener_spell and nuke and not getattr(self, "_danger_open_done", False):
            if self._danger_opener(mobs, risky):
                return
        # opener: cast once at the start of each fight
        if self._pre_attack(mobs, rec, tgt):
            return
        # overkill (Grimor, 12-02): a nearly dead monster is finished with a cheaper spell or melee, not the big one
        ok_ = self._overkill(mobs, rec, risky) if nuke else None
        if ok_ == "melee":
            nuke = False
        elif ok_ == "cheaper" and self._overkill_cheaper(mobs, mob, rec, tgt):
            return
        # your own choice for this monster (Game Data → Monsters, double-click) beats everything automatic
        ov = self.monster_spell(rec)
        aoe_no = self.aoe_blocked()
        # (a blank Area spell = the best one you know, picked below — Dan, 2026-11-05: Revolution's 'fire' for drooling
        # geists and nightshades kept him on single-target in full rooms for days, because this asked for multi_spell)
        crowded = not aoe_no and (cfg.multi_spell or cfg.auto_spells) and area_ok
        if ov and crowded and ov.lower() != (cfg.multi_spell or "").lower():
            from .spells import spell_kind
            if spell_kind(self.s.spellbook.find(ov) or {}) in (None, "single"):
                ov = None         # a single-target pick for this monster: a crowded room still gets the area spell
        if ov and not self.spell_ok(self.s.spellbook.find(ov), n_mobs) and self.s.spellbook.find(ov):
            ov = None             # its switch is off (Cast for a single-target spell, Nuke for an area one)
        # (Dan, 12-18: the hydra pit — the hydra and six heads; the boss rule sent necromantic bolt at the hydra, every
        #  head "moves to protect hydra", and three heads ripped Miserable for 611 before a second round. "he shoulda
        #  nuked." A crowded room gets the area spell, as a per-monster pick already does — the boss rule is for a lone
        #  boss or one with a guard or two)
        if ov is None and nuke and rec and not crowded and self._boss_big_spell(mob, rec, tgt, len(mobs), aoe_no):
            return
        if ov is not None and nuke:
            if self._cast_override(ov, mob, rec, tgt, len(mobs)):
                return
        elif ov is not None and not nuke:
            ov = None
        # area spell when the room is crowded enough
        floor_held = None                     # the area spell's mana floor said no: the auto pick keeps to it too
        ms_sp = self.s.spellbook.find(cfg.multi_spell) if cfg.multi_spell else None
        ms_recs = [m[1] for m in mobs if m[1]]
        # (0.8.201, bug hunt: the multi spell went out with only a mana check — swarm at three blood skeletons it
        # can't touch every round until the mana was gone, and one the character hasn't learned resent every 2 s)
        # (0.8.227.14, Dan: "He's not using quak... on 3 monsters or more" — earthquake is a level-28 spell, under the
        # level-30 floor a level-50+ full caster keeps to, so Revolution's own Area spell was dropped without a word
        # and he cast inferno at one crab of four. The floor is for the automatic picks, not the spell you chose.)
        ms_ok = bool(ms_sp) and ms_sp.get("Number") not in self.s.spellbook.refused and \
            not (ms_recs and all(self.s.spellbook.useless(r, ms_sp) for r in ms_recs))
        ms_name = cfg.multi_spell
        if ov is None and not aoe_no and cfg.multi_spell and area_ok:
            fb = self._area_fallback(ms_sp, ms_ok, ms_recs)
            if fb:
                ms_sp, ms_name, ms_ok = fb, fb.get("Short") or cfg.multi_spell, True
            elif ms_ok and ms_sp and ms_recs:
                # no other area spell to fall back on: one MME says does nothing here (resisted 100%+ — lightning
                # heals storm giants) isn't cast at all; the single-target pick takes over (bug hunt 11-29, deaths 7:
                # PVE 11-26 cast chain lightning for 55 s at storm giants, 896 HP to dead, no kill)
                from .spells import calc
                lvl_, sc_ = int(st.level or cfg.char_level or 0), self.spellcasting()
                if calc(ms_sp, lvl_, None, sc_, cfg.spell_dmg_bonus).round_dmg > 0 and \
                        sum(calc(ms_sp, lvl_, r, sc_, cfg.spell_dmg_bonus).round_dmg for r in ms_recs) <= 0:
                    ms_ok = False
        if ov is None and not aoe_no and cfg.multi_spell and area_ok and ms_ok and st.in_combat:
            fin = self._area_finisher(ms_sp, mobs)
            if fin:
                ms_sp, ms_name = fin, fin.get("Short") or ms_name
        if ov is None and not aoe_no and cfg.multi_spell and area_ok and ms_ok:
            sp = ms_sp
            cost = int(sp.get("ManaCost", 0)) if sp else 0
            # the big area spell mustn't take you under half the rest line (esto at 70 from 129 left you at
            # 25 with the fight still going) — unless this fight is dangerous, then spend it
            floor = int(self._spell_reserve() or 0)
            if st.max_ma and cfg.rest_below_ma and not risky:
                floor = max(floor, int(st.max_ma * cfg.rest_below_ma / 200))
            if not st.max_ma or st.ma - floor >= cost:
                if st.in_combat and getattr(self, "_area_armed", 0) and \
                        getattr(self, "_area_armed_num", None) in (None, (sp or {}).get("Number")):
                    return        # the game repeats it every round; re-sending only toggles combat and loses one
                    #               (a different one — the cheaper finisher, _area_finisher — goes out)
                if not st.in_combat and time.time() - (getattr(self, "_area_armed", 0) or 0) < 3.5:
                    return        # (0.8.224, real logs — 1,513 times: just sent, no *Combat Engaged* yet)
                if self.ready("cast", cfg.spell_round_secs if st.in_combat else 2.0):
                    self.status = f"Casting {ms_name} ({len(mobs)} mobs)"
                    self.x.counted_cast()
                    self.why("cast", spell=ms_name, target=None, area=True, mobs=len(mobs),
                             in_combat=st.in_combat)
                    self._area_armed = time.time()
                    self._area_armed_num = (sp or {}).get("Number")
                    self._last_spell, self._cast_target = None, None   # single-target picks re-arm after it
                    self._attack_cmd = (cfg.cast_cmd.format(short=ms_name, target="").strip(), time.time())
                    self._al_answered = {}
                    self.s.spellbook.note_cast(rec, sp)    # (0.8.201: so 'no effect' / 'refused' get learned)
                    self.send(self._attack_cmd[0])
                return
            floor_held = floor
        self._area_armed = 0
        if nuke and self.cast_on() and rec and len(mobs) == 1 and \
                self._drain_heal(mob, rec, tgt, risky):
            return
        if ov is None and nuke and rec and self._set_spell(mobs, mob, rec, tgt, aoe_no):
            return
        pick = None
        if ov is not None and not getattr(self, "_ov_useless", False):
            nuke = False                        # set to melee (or its spell can't go out right now): swing
        self._ov_useless = False
        avail = st.ma - self._spell_reserve() if st.max_ma else 10 ** 6
        saving = self.mana_saving() and not (risky and cfg.danger_big_spells)   # a dangerous fight gets the big spells
        listed_ok = None
        if cfg.auto_spells and cfg.attack_spells and rec and nuke:
            # (Dan, 12-11) your own spell first; the others you know only when this monster resists it too much
            lst0 = [x for x in cfg.attack_spells
                    if (self.s.spellbook.find(x) or {}).get("Number") not in self.s.spellbook.refused
                    and self.spell_ok(self.s.spellbook.find(x), n_mobs)
                    and not self.s.spell_too_low(self.s.spellbook.find(x))]
            if saving:
                lst0.sort(key=lambda x: int((self.s.spellbook.find(x) or {}).get("ManaCost", 0) or 0))
            listed_ok = self.s.spellbook.choose(lst0, rec, st.level or cfg.char_level, avail, cfg.spell_min_pct / 100,
                                                self.spellcasting(), cfg.spell_dmg_bonus)
        if cfg.auto_spells and not listed_ok and self.s.spell_candidates() and rec and nuke:
            recs = [m[1] for m in mobs if m[1]]
            mode = "damage" if cfg.spell_pick == "damage" and not saving else "mana"

            def pick_auto(excl=()):
                sb_ = self.s.spellbook
                cands_ = [sp_ for sp_ in self._my_area_only(self.s.spell_candidates(), n_mobs)
                          if not self._useless_here(sp_, recs, rec)]
                return self.s.spellbook.auto_pick(cands_, recs, st.level or cfg.char_level,
                                                  avail, cfg.spell_min_pct / 100, self.spellcasting(),
                                                  cfg.spell_dmg_bonus, mode,
                                                  area_min=max(2, cfg.multi_min_mobs) if cfg.use_area_min else 0,
                                                  exclude=excl)
            got = pick_auto()
            if got and got[3] != "single" and (aoe_no or floor_held is not None):
                from .spells import spell_kind
                # someone outside the party is here: single-target only. Under the area spell's mana floor: no area
                # spell that would take us below it (esto at 70 with 129 left and a floor of 120 went out anyway)
                area = tuple(sp["Number"] for sp in self.s.spell_candidates() if spell_kind(sp) not in (None, "single")
                             and (aoe_no or int(sp.get("ManaCost") or 0) > st.ma - floor_held))
                got = pick_auto(area)
            got = self._dial_back(got, rec, risky, mode, pick_auto)
            if not got and (self._caster_only() or self._no_melee(rec)):
                # (0.8.201, bug hunt: a level-50+ druid / priest, which _no_melee() keeps from swinging, got neither
                # this nor melee against a high-MR monster — it stood there 'waiting for mana' with full mana)
                # 0.8.184: nothing over the minimum (the hanging tree resists comet, chain lightning blocked by
                # strangers here) — a mage still casts the spell that hurts it most (magma blast), never swings
                # (Dan, 2026-11-12: "it'll certainly hit harder than melee… if he's resistant… use magm")
                from .spells import spell_kind
                sb_ = self.s.spellbook
                cands_ = [sp_ for sp_ in self._my_area_only(self.s.spell_candidates(), n_mobs)
                          if not self._useless_here(sp_, recs, rec)]
                area_ = tuple(sp_["Number"] for sp_ in cands_ if aoe_no and spell_kind(sp_) not in (None, "single"))
                got = sb_.auto_pick(cands_, recs, st.level or cfg.char_level, avail, 0.0, self.spellcasting(),
                                    cfg.spell_dmg_bonus, "damage",
                                    area_min=max(2, cfg.multi_min_mobs) if cfg.use_area_min else 0, exclude=area_)
                if got and float(got[1] or 0) <= 0:
                    got = None                       # nothing hurts it: melee after all
            if got:
                sp, eff, ratio, kind, note = got
                self._cast_pick(sp, eff, ratio, note, mob, rec, "" if kind != "single" else tgt, len(mobs))
                return
        elif cfg.attack_spells and rec and nuke:
            lst = [x for x in cfg.attack_spells
                   if (self.s.spellbook.find(x) or {}).get("Number") not in self.s.spellbook.refused
                   and self.spell_ok(self.s.spellbook.find(x), n_mobs)
                   and not self.s.spell_too_low(self.s.spellbook.find(x))]
            if saving:                          # cheapest first while saving mana
                lst.sort(key=lambda x: int((self.s.spellbook.find(x) or {}).get("ManaCost", 0) or 0))
            pick = self.s.spellbook.choose(lst,
                                           rec, st.level or cfg.char_level, avail,
                                           cfg.spell_min_pct / 100, self.spellcasting(), cfg.spell_dmg_bonus)
            if not pick and (not cfg.spell_fallback_melee or self._caster_only() or self._no_melee(rec)):
                # 0.8.184: a mage never melees while a spell can hurt it (Dan, 2026-11-12: Miserable PVE swung at
                # the hanging tree: no spell rated over the minimum, area spells blocked by strangers in the room).
                # A below-par spell beats a mage's fists; melee only when no spell hurts it or none is affordable
                rows = self.s.spellbook.evaluate(lst, rec, st.level or cfg.char_level,
                                                 self.spellcasting(), cfg.spell_dmg_bonus)
                caster = self._caster_only() or self._no_melee(rec)     # (0.8.201, bug hunt: same as above)
                pick = next(((r[0], r[1], r[2], r[3], r[5]) for r in rows if r[2] > 0 and
                             (not caster or (int((r[0] or {}).get("ManaCost", 0) or 0) <= avail
                                             and not self.s.spellbook.useless(rec, r[0])))), None)
        if not pick and rec and nuke and (cfg.attack_spells or (cfg.auto_spells and self.s.spell_candidates())):
            alt = self._can_hit_fallback(mobs, rec, avail)
            if alt:
                sp, eff, ratio, kind, note = alt
                self._cast_pick(sp, eff, ratio, note, mob, rec, "" if kind != "single" else tgt, len(mobs))
                return
        if pick:
            sp, rated, eff, ratio, src = pick
            self._cast_pick(sp, eff, ratio, f"rated {rated}, {src}", mob, rec, tgt, len(mobs))
            return
        if (cfg.attack_spells or cfg.auto_spells) and rec and self._last_spell is not None:
            self.spell_info = f"No spell ≥{cfg.spell_min_pct}% vs {rec['name']} — melee"
            self._last_spell = None
        nm = ((rec or {}).get("name") or mob[0]).lower()
        immune = self._melee_immune_now()
        if (nm in immune or self._needs_better_weapon(rec)) and self._swap_weapon_for(rec, nm, mob[0]):
            return                                      # wielding one that can hurt it: fight() swings next tick
        if nm in immune:
            # "Your weapon has no effect against this monster" — swinging at it forever does nothing.
            # (0.8.201, bug hunt: this sat below the 'already fighting' check, so after our own swing it was never
            # reached and the bot kept "Fighting ghost" with no effect; and with the ghost first in the list it
            # froze there and never swung at the orc next to it, or walked on)
            others = [m for m in mobs if ((m[1] or {}).get("name") or m[0]).lower() not in immune]
            mt = (getattr(self, "_melee_target", None) or "").lower()
            if st.in_combat and self._melee_on and mt and mt != nm and any(
                    ((m[1] or {}).get("name") or m[0]).lower() == mt for m in others):
                self.status = f"Fighting {mt}"          # already swinging at one the weapon can hurt
                return
            if st.in_combat and (not others or (self._melee_on and (not mt or mt == nm))):
                self.status = f"Your weapon can't hurt {mob[0]} — leaving it"
                if self.ready("break_off", 10):
                    self.send(cfg.break_cmd or "brea")
                    self._melee_on = False
                return
            if not others:
                self.status = f"Your weapon can't hurt {mob[0]} — leaving it"
                return False                            # nothing here it can hurt: tick() walks on
            mob = others[0]                             # swing at the first one the weapon can hurt
            tgt, rec = self.target_word(mob), mob[1]
        if st.in_combat and self._melee_on and getattr(self, "_melee_target", None) and \
                not getattr(self, "_bs_wait", None):
            # (Dan's call 12-13: a monster set to 'First' in Game Data → Monsters that walks in mid-fight takes the
            #  attack — the shadow came in a moment before the sorceress and the party stayed on the shadow)
            from .gamerules import eff as _eff
            ord_ = _eff(cfg, "monster_order") or {}
            mt_ = str(self._melee_target).lower()
            # (Dan, 12-20: also one that spawns no more over one that does — "A small gibbering horror crawls out
            #  of the gibbering horror's corpse!" mid-fight: switch to the small one, the room doesn't fill up)
            spawn_ = nm != mt_ and self.x.target_rank((mob[0], rec)) < self.x.target_rank((mt_, None)) and \
                any(((m[1] or {}).get("name") or m[0]).lower() == mt_ for m in mobs)
            if nm != mt_ and ((ord_.get(nm) == "first" and ord_.get(mt_) != "first") or spawn_) and \
                    self.ready("first_switch", 4):
                self.log(f"{mob[0]} is set to go first — switching from {self._melee_target}" if not spawn_ or
                         ord_.get(nm) == "first" else
                         f"{mob[0]} before {self._melee_target} — killing that one only adds more")
                atk = cfg.attack_cmd.format(target=tgt)
                self.send(atk)
                self._melee_target = (rec or {}).get("name") or mob[0]
                self._attack_cmd = (atk, time.time())
                self._attack_sent_at = time.time()
                self.status = f"Fighting {mob[0]}"
                return
        if st.in_combat and self._melee_on:
            ac_ = getattr(self, "_attack_cmd", None)
            if getattr(self, "_bs_try", None) and ac_ and self.BS_RE.match(ac_[0]):
                self._bs_wait = time.time()              # the backstab started the fight: did it land?
                self._bs_count(mob[0], landed=False)
            self._bs_try = None                          # (the backstab — or the attack — got the fight going)
            bw = getattr(self, "_bs_wait", None)
            if bw and time.time() - bw > self._bs_land_secs():
                self._bs_wait = None
                if cfg.bs_run_on_fail:
                    self.log(f"Backstab on {mob[0]} didn't land — running (Run if the backstab fails)")
                    self._bs_follow = None
                    self.flee()
                    return
            if getattr(self, "_bs_wait", None):
                self.status = f"Backstabbing {mob[0]}"
                return                                   # the backstab's still to land: nothing that would cancel it
            if getattr(self, "_bs_back", None) and time.time() - getattr(self, "_bs_landed_at", 0) > 0.8 \
                    and self.ready("bs_back", 3.0):
                # (12-12, Dan: keep the backstab blade after a fight; "switch to melee weapon when it knows it can't
                #  bs or has just bs'd and has more killing to do") — still fighting after the backstab: usual weapon
                self._bs_unswap()
            fol = getattr(self, "_bs_follow", None)
            if fol and time.time() - fol[1] < 30 and self.ready("bs_follow", 2.0):
                # the backstab landed: on with the melee command (bash / smash…) for the rest of the fight
                self._bs_follow = None
                self.send(fol[0])
                self._attack_cmd = (fol[0], time.time())
            self.status = f"Fighting {mob[0]}"
            return
        if self._no_melee(rec):
            # a level-50+ caster never swings unless the monster is immune to all its magic (Dan, 2026-11-14) —
            # out of mana it waits for the next spell rather than punch for 8
            if self._mana_backoff(mob, rec):
                return
            self.status = f"Not meleeing {mob[0]} — waiting for mana / a spell that hurts it"
            if self.ready("no_melee_note", 60):
                self.log(f"Not meleeing {mob[0]}: a caster at your level only swings at a monster immune to all your "
                         "magic")
            return
        if not st.in_combat and time.time() - getattr(self, "_attack_sent_at", 0) < 3.5:
            return        # waiting for *Combat Engaged* from the last attack
        if not st.in_combat and time.time() < getattr(self, "_attack_backoff_until", 0):
            self.status = f"Attack on {mob[0]} came out as speech — waiting, then trying again"
            return        # (0.8.202: the last attack was said aloud — see note_line)
        if self.ready("attack", 2.0):
            self.status = f"Attacking {mob[0]} ({len(mobs)} here)"
            self._attack_sent_at = time.time()
            self._melee_target = (rec or {}).get("name") or mob[0]
            atk = cfg.attack_cmd.format(target=tgt)
            atk = self._opening_attack(atk, tgt, len(mobs))
            if cfg.backstab_weapon and re.match(r"^\s*(?:bs|backstab)\b", atk, re.I):
                pre, back_ = self._bs_swap(cfg.backstab_weapon)
                if pre and st.sneaking:
                    # (12-13 report: the blade was set while sneaking — the swap waits for the next kill, as changing
                    #  gear ends a sneak — and this fight opened with a plain 'a'. Sneaking, backstab with what's in hand;
                    #  the blade goes on after the kill, before the next sneak)
                    if self.ready("bs_inhand_note", 60):
                        self.log(f"Backstabbing with what's in hand — {cfg.backstab_weapon} goes on after this fight "
                                 "(changing gear now would end the sneak)")
                elif pre:
                    # (12-12) changing gear here ends the sneak, and the game won't let you sneak again with a
                    # monster in the room — a backstab now would only be a plain attack with the wrong weapon. The
                    # blade goes on before the sneak, while walking (walk: _bs_ready); this fight's a plain one
                    self._bs_try, self._bs_follow = None, None
                    atk = getattr(self, "_bs_plain", None) or f"a {tgt}"
                    self._bs_unswap()
                else:
                    self._bs_back = back_ or getattr(self, "_bs_back", None)
            else:
                self._bs_unswap()                           # no backstab this time: the usual weapon first
            self.send(atk)
            self._attack_cmd = (atk, time.time())
            self._al_answered = {}
            self._melee_on = True

    BS_LAND_SECS = 4.0        # no "You surprise …" this long after the backstab started the fight: it failed

    def _bs_land_secs(self) -> float:
        """How long a backstab gets to land. It goes off on the next combat round, which can be a whole round away
        (12-12, a ranger's report "still not always waiting for bs to land": Paradigm's rounds are 5 s, so a 'bs' sent
        just after a round gave up at 4 s, the usual weapon went on — ending the fight — and attack last sent a plain
        'a'). At least a round plus a second's slack."""
        period = float(getattr(getattr(self.s, "clock", None), "period", 5.0) or 5.0)
        return max(self.BS_LAND_SECS, period + 1.0)

    BS_RE = re.compile(r"^\s*(?:bs|backstab)\b", re.I)
    PLAIN_ATTACK_RE = re.compile(r"^\s*(?:a|at|att|atta|attack|k|ki|kil|kill)\s", re.I)

    def _opening_attack(self, atk: str, tgt: str, n_mobs: int) -> str:
        """The attack that starts a fight. With 'Open with a backstab' on: the backstab command (when the room's
        small enough), and the melee command — bash, smash… — once it lands. A backstab that didn't start a fight
        (not sneaking, seen coming) falls back to the melee command for that monster. The box decides: with it
        unticked, a melee command of 'bs {target}' is a plain attack (12-12, a ranger's report "equipping bs weapon
        when bs is off" — it used to count as backstabs on and swapped to the backstab blade)."""
        cfg = self.cfg
        self._bs_follow = None
        plain = atk
        if cfg.bs_attacks:
            bs = (cfg.bs_cmd or "bs {target}").format(target=tgt)
        elif self.BS_RE.match(atk):
            self._bs_try = None
            return f"a {tgt}"
        else:
            return atk
        if self.BS_RE.match(plain):
            plain = f"a {tgt}"
        self._bs_plain = plain
        lim = int(cfg.bs_max_mobs or 0)
        tried = getattr(self, "_bs_try", None)
        if (lim and n_mobs > lim) or (tried and tried[0] == tgt and time.time() - tried[1] < 20):
            return plain
        if self._bs_hopeless(tgt):
            return plain
        st = self.st
        if not st.sneaking and (getattr(st, "hidden_room", None) is None or st.hidden_room != st.room):
            # 12-12, a ranger's reports: 'bs' went out right after another kill / with the monster already swinging
            # — not sneaking, so Paradigm starts a plain fight with the backstab blade in hand (shield off, swapped
            # back after). Not sneaking or hidden here: the melee command, no swap
            return plain
        self._bs_try = (tgt, time.time())
        if not self.PLAIN_ATTACK_RE.match(plain + " "):
            self._bs_follow = (plain, time.time())   # bash / smash / jumpkick… once the backstab's in
        return bs

    # ---- smart backstab (Dan, 12-15: "It skips bs'ing monsters that it wont hit anyway. Some of them have real high
    #      perception and are almost impossible to backstab") — off by default (Settings → Combat)
    BS_SMART_TRIES = 5          # backstabs that started a fight before it judges a monster
    BS_SMART_RATE = 0.2         # landing fewer than this: skipped
    BS_SMART_RETRY = 15         # …but every this-many skips it tries once more (stealth goes up with levels)

    def _bs_file(self):
        from . import config as _cfgmod
        return os.path.join(_cfgmod.DATA_DIR, "bs_stats.json")

    def _bs_stats(self) -> dict:
        d = getattr(self, "_bs_stats_d", None)
        if d is None:
            import json
            try:
                with open(self._bs_file(), encoding="utf-8") as f:
                    d = json.load(f)
            except (OSError, ValueError):
                d = {}
            if not isinstance(d, dict):
                d = {}                          # (wrong-shaped file — bug hunt 12-20)
            self._bs_stats_d = d
        me = (self.cfg.my_name or "me").lower()
        if not isinstance(d.get(me), dict):
            d[me] = {}
        return d[me]

    def _bs_save(self):
        import json
        try:
            tmp = self._bs_file() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._bs_stats_d, f, indent=1)
            os.replace(tmp, self._bs_file())
        except OSError:
            pass

    def _bs_count(self, name, landed: bool):
        """A backstab that started a fight (landed=False, counted as a try) or its "You surprise…" (landed=True)."""
        st_ = self._bs_stats()
        if landed:
            name = getattr(self, "_bs_counted", None)
            if not name:
                return
            self._bs_counted = None
            rec = st_.setdefault(name, [0, 0, 0])
            rec[1] = min(rec[0], rec[1] + 1)
        else:
            name = re.sub(r"\s+", " ", str(name or "")).strip().lower()
            if not name:
                return
            rec = st_.setdefault(name, [0, 0, 0])
            rec[0] += 1
            self._bs_counted, self._bs_counted_at = name, time.time()
        self._bs_save()

    def _bs_hopeless(self, tgt: str) -> bool:
        """Smart backstab on, and this monster dodges nearly every backstab: open with the melee command instead."""
        if not getattr(self.cfg, "bs_smart", False):
            return False
        v_ = self.st.view
        names = [m[0] for m in (v_.monsters if v_ else [])]
        t = (tgt or "").lower()
        name = next((n.lower() for n in names if t and (n.lower() == t or t in n.lower().split())), None) \
            or (names[0].lower() if len(names) == 1 else None)
        if not name:
            return False
        st_ = self._bs_stats()
        rec = st_.get(name)
        if not rec or rec[0] < self.BS_SMART_TRIES or rec[1] >= self.BS_SMART_RATE * rec[0]:
            return False
        while len(rec) < 3:
            rec.append(0)
        rec[2] += 1
        if rec[2] >= self.BS_SMART_RETRY:
            rec[2] = 0
            self._bs_save()
            self.log(f"Smart backstab: trying {name} again ({rec[1]} of {rec[0]} landed so far)")
            return False
        self._bs_save()
        if self.ready(f"bs_skip_{name}", 300):
            self.log(f"Smart backstab: not backstabbing {name} — only {rec[1]} of {rec[0]} landed")
        return True

    def _bs_rearm_tick(self, now):
        """(12-12, Dan: "ideally the bs weapon gets eq'd soon as the last fight ended before it even leaves the
        room") — after *Combat Off*, once the room's clear: the backstab blade back on, ready for the next sneak."""
        self._bs_off_tick(now)
        t = getattr(self, "_bs_rearm", 0)
        if not t or self.st.in_combat or now - t <= 1.0:
            return
        v_ = self.st.view
        if v_ and v_.monsters:
            if now - t > 120:
                self._bs_rearm = 0
            return
        self._bs_rearm = 0
        cfg = self.cfg
        if cfg.auto_sneak and cfg.bs_attacks:
            self._bs_ready()

    def _bs_off_tick(self, now):
        """(12-12, a ranger's report "equipping bs weapon when bs is off") — "Open each fight with a backstab" just
        unticked: the usual weapon goes back on now, out of a fight, not at the next fight in the monster's room."""
        on = bool(self.cfg.bs_attacks)
        was = getattr(self, "_bs_was_on", None)
        self._bs_was_on = on
        if was and not on:
            self._bs_off_at = now
        t = getattr(self, "_bs_off_at", 0)
        if not t:
            return
        if on or now - t > 300:
            self._bs_off_at = 0
            return
        if self.st.in_combat or self._bs_pending(now):
            return                                     # (mid-fight a gear change ends it: after the fight)
        self._bs_off_at = 0
        self._bs_rearm = 0
        if self._bs_unswap():
            self.log("Backstabs off — your usual weapon back on")

    def _sneak_holds_gear(self, cmd) -> bool:
        """Swapping gear ends a sneak (Dan, 12-12): while sneaking out of a fight, gear changes wait for the next kill
        (the fight ends the sneak anyway). Under half HP they go — a regen swap or a heal item can't wait."""
        st = self.st
        if not st.sneaking or st.in_combat:
            return False
        if st.max_hp and st.hp_pct() < 50:
            return False
        if getattr(self, "_sneak_gear_said", None) != st.room:
            self._sneak_gear_said = st.room
            self.log(f"Sneaking — holding '{cmd}' till the next kill (changing gear ends a sneak)")
        return True

    def _bs_holds(self, cmd) -> bool:
        """A spell or an attack while our backstab is still to land throws it away (12-12, a ranger's report "bless
        interrupted bs": 'bs tunnel horror' → 'grze' → *Combat Off*; then 'bs' again → 'a tunnel horror' → lost again).
        Held — it goes out on a later tick — unless we're under half HP (a heal can't wait)."""
        try:
            if not self._bs_pending():
                return False
        except Exception:
            return False
        st = self.st
        if st.max_hp and st.hp_pct() < 50:
            return False
        if getattr(self, "_bs_hold_said", None) != getattr(self, "_bs_wait", None):
            self._bs_hold_said = getattr(self, "_bs_wait", None)
            self.log(f"Backstab still to land — holding '{cmd}' till it does")
        return True

    def _bs_pending(self, now=None) -> bool:
        """Our own backstab is still to land (sent, or started the fight, under a round and a second ago). Walking on
        now throws it away (12-12, a ranger's report: Sneak by stepped out of the room between 'bs small sandworm' /
        *Combat Engaged* and the backstab going off)."""
        now = now or time.time()
        lim = self._bs_land_secs()
        bw = getattr(self, "_bs_wait", None)
        if bw and now - bw < lim:
            return True
        bt = getattr(self, "_bs_try", None)
        ac = getattr(self, "_attack_cmd", None)
        return bool(bt and ac and self.BS_RE.match(str(ac[0] or "")) and now - bt[1] < lim
                    and (self.st.in_combat or now - bt[1] < 3.5))

    def _bs_ready(self):
        """Walking with backstabs on: the backstab blade goes on (off-hand off if it must) before the sneak — in
        the monster's room the swap would end the sneak, and you can't sneak again with it there (12-12)."""
        bw = self.cfg.backstab_weapon
        if not bw or self.st.sneaking or not self.ready("bs_ready", 5):
            return                                     # (already sneaking: the swap would end it — after the next kill)
        if self._bs_missing(bw):
            return
        from .gamestate import wielded
        held = getattr(self, "_held", None) or wielded(self.st.carrying or "") or ""
        if held.lower() == bw.lower():
            return
        pre, back = self._bs_swap(bw)
        if pre:
            for c_ in pre:
                self.send(c_)
            self._bs_back = back or getattr(self, "_bs_back", None)
            self.st.sneaking = False                   # (the 'eq' ends it: sneak again after)

    def _bs_unswap(self):
        """Holding the backstab blade and about to fight without a backstab: the usual weapon (and off-hand item)
        back on. The blade stays on between fights — the next fight most likely opens with a backstab."""
        back = getattr(self, "_bs_back", None)
        if not back:
            bw = (self.cfg.backstab_weapon or "").lower()
            main = self.cfg.main_weapon or getattr(self, "_bs_main", "")
            if not bw or not main or (getattr(self, "_held", None) or "").lower() != bw:
                return False
            off = getattr(self, "_bs_off", "")
            sh_ = (getattr(self.cfg, "bs_shield", "") or "").strip()
            back = ([f"remove {sh_}"] if sh_ and getattr(self, "_bs_shield_on", False) else []) + \
                self._bs_free_hand(main, sh_ if getattr(self, "_bs_shield_on", False) else "") + \
                [f"eq {main}"] + ([f"eq {off}"] if off else [])   # (holding it after a restart)
        self._bs_back = None
        self._bs_unswap_at = time.time()
        self._bs_shield_on = False
        for c_ in (back if isinstance(back, list) else [f"eq {back}"]):
            self.send(c_)
        return True

    def _bs_missing(self, bw) -> bool:
        """The backstab blade isn't in the pack (sold, given away, the setting names one we don't have) — by the last
        'i', with no gear change since. Hunt 12-20: _bs_ready sent 'eq <blade>' every 5 s of walking and re-sneaked
        each time (the 'eq' was taken to end the sneak), and every fight opened with a plain attack."""
        st = self.st
        if not bw or not (st.carrying or "").strip() or getattr(self, "_inv_stale", False):
            return False
        from .itemspells import _carried
        have = [n.lower() for n in _carried(st.carrying)]
        b = bw.strip().lower()
        if any(n == b or n.startswith(b) for n in have):
            return False
        if self.ready("bs_missing_note", 600):
            self.log(f"Backstab weapon '{bw}' isn't in your inventory — backstabbing with what's in hand")
        return True

    def _bs_swap(self, bs: str):
        """(commands before a backstab, commands to put things back after). 0.8.227.89, a ranger's report
        (12-11): a two-handed backstab blade never went on over the shield ("You may not ready a 2-handed weapon
        with your darkwood shield worn!") — the off-hand item comes off first and goes back on after. Already
        holding the blade (a backstab that didn't land left it in hand): no 'eq' — it sent 'eq heartseeker' every
        attack ("You do not have heartseeker left unequipped") — and the usual weapon still goes back after."""
        from .gamestate import wielded, worn_list
        carrying = self.st.carrying or ""
        held = getattr(self, "_held", None) or wielded(carrying) or ""   # (the last 'You are now holding' wins)
        if held.lower() != bs.lower() and self._bs_missing(bs):
            return [], []
        worn = worn_list(carrying)
        gear = getattr(self.s.world, "gear", None) or {}
        by_name = {(g.get("name") or "").lower(): g for g in gear.values()}
        two = int((by_name.get(bs.lower()) or {}).get("WeaponType") or 0) in (1, 3) or \
            bs.lower() in getattr(self, "_bs_two", set())
        pre = []
        # (Dan, 12-20: "with a 1 handed bs weapon a shield is often useful… eq bs item and shield, then remove shield
        #  and eq smash weapon after bs fires whether or not it lands or whiffs") — Shield with the backstab weapon
        shield = "" if two else (getattr(self.cfg, "bs_shield", "") or "").strip()
        if held.lower() == bs.lower():
            main = self.cfg.main_weapon or getattr(self, "_bs_main", "") or ""
            off = getattr(self, "_bs_off", "") if (two or self.cfg.bs_remove_shield or shield) else ""
        else:
            main = self.cfg.main_weapon or held
            # (12-12, the same ranger on 0.8.227.101: the shield went on by hand after the last 'i', so the listing
            #  said it wasn't worn and every swap sent a bare 'eq heartseeker' into "You may not ready a 2-handed
            #  weapon with your darkwood shield worn!". Wear/remove lines since that 'i' count, and so does the item
            #  the game named in that refusal)
            seen = getattr(self, "_wear_seen", None) or {}
            off = next((n for n, sl in worn if "off" in sl.lower() and seen.get(n.lower()) is not False), "") or \
                next((n for n in getattr(self, "_off_items", ()) if seen.get(n.lower()) is True), "")
            if shield and off.lower() == shield.lower():
                off = ""                              # already wearing it: it stays on, and stays after (1-handed main)
                self._bs_shield_on = False
            else:
                off = off if (two or self.cfg.bs_remove_shield or shield) else ""
            if off:
                pre.append(f"remove {off}")          # a two-hander won't go on over an off-hand item
            pre.append(f"eq {bs}")
            if shield and off.lower() != shield.lower() and not (
                    any(n.lower() == shield.lower() and "off" in sl.lower() and seen.get(n.lower()) is not False
                        for n, sl in worn) or seen.get(shield.lower()) is True):
                pre.append(f"eq {shield}")
                self._bs_shield_on = True
        if main and main.lower() == bs.lower():
            main = ""
        self._bs_main, self._bs_off = main or getattr(self, "_bs_main", ""), off
        back = ([f"remove {shield}"] if shield and getattr(self, "_bs_shield_on", False) else []) + \
            (self._bs_free_hand(main, shield if getattr(self, "_bs_shield_on", False) else "", off) if main else []) + \
            ([f"eq {main}"] if main else []) + ([f"eq {off}"] if off else [])
        return pre, back

    def _bs_free_hand(self, main, removing="", gone=""):
        """['remove <off-hand item>'] when the usual weapon is two-handed and an off-hand item is worn with the blade
        (put on by hand, not the Shield-with-the-backstab-weapon one). 12-20, omniv1 (stock): blades of balance as
        the usual weapon, the jeweled adamantite longsword as the blade and a blackened wrist guard worn with it —
        every fight sent 'eq blades of balance' into "You may not ready a 2-handed weapon with your blackened wrist
        guard worn!" and fought on with the blade."""
        g = (getattr(self.s.world, "gear", None) or {})
        by_name = {(x.get("name") or "").lower(): x for x in g.values()}
        ml = (main or "").lower()
        if not ml or not (int((by_name.get(ml) or {}).get("WeaponType") or 0) in (1, 3)
                          or ml in getattr(self, "_bs_two", set())):
            return []
        from .gamestate import worn_list
        seen = getattr(self, "_wear_seen", None) or {}
        skip = {(removing or "").lower(), (gone or "").lower(), ""}
        out = []
        for n, sl in worn_list(self.st.carrying or ""):
            if "off" in sl.lower() and seen.get(n.lower()) is not False and n.lower() not in skip:
                out.append(n)
        for n in getattr(self, "_off_items", ()) or ():
            if seen.get(n.lower()) is True and n.lower() not in skip and n.lower() not in {o.lower() for o in out}:
                out.append(n)
        if out and self.ready("bs_free_hand_note", 600):
            self.log(f"{main} takes both hands — {', '.join(out)} comes off first (set it as 'Shield with the "
                     "backstab weapon' to have it go back on with the blade)")
        return [f"remove {n}" for n in out[:1]]

    CASTER_ONLY = ("mage",)

    RESIST_SKIP = 50          # a monster this resistant (%) to a spell's element: don't use that spell on it

    def _real_reason_not(self, sp, rec) -> str | None:
        """A real reason not to cast the spell you set (Dan, 2026-11-14: "mudpilot should be automatically using the
        spell that's set unless it has a real good reason not to… if the monster is 50% immune or better to the
        element… Seems like when it tries to do too much thinking on its own it fucks it up"). Only: the game said
        "no effect", it resists the element by half or more, it's below a level-50 caster, the game refused it,
        or you can't afford it. Not MME's Magical rule, not damage ratings, not saving mana."""
        sb, st, cfg = self.s.spellbook, self.st, self.cfg
        if not sp:
            return "not a spell MudPilot knows"
        if sp.get("Number") in sb.refused:
            return "the game won't let you cast it"
        if rec and (rec.get("num", 0), sp.get("Number")) in sb.no_effect:
            return "it had no effect on it"
        if self.s.spell_too_low(sp):
            return "too low a spell at your level"
        if rec:
            from .spells import calc
            c = calc(sp, st.level or cfg.char_level, rec, self.spellcasting(), cfg.spell_dmg_bonus)
            if c.resist_pct >= self.RESIST_SKIP:
                return f"it resists that element {c.resist_pct}%"
            if c.round_dmg <= 0 and calc(sp, st.level or cfg.char_level, None, self.spellcasting(),
                                         cfg.spell_dmg_bonus).round_dmg > 0:
                return "it can't hurt it at all (spell immunity, or the wrong kind of monster)"
        cost = int(sp.get("ManaCost") or 0)
        if st.max_ma and st.ma - (self._spell_reserve() or 0) < cost:
            return "no mana"
        return None

    def _set_spell(self, mobs, mob, rec, tgt, aoe_no) -> bool:
        """Your attack spell list (Options → Spells), in your order: the first one with no real reason against it
        goes out. Everything automatic only comes in when none of yours can."""
        cfg = self.cfg
        from .spells import spell_kind
        n = len(mobs)
        for short in cfg.attack_spells or []:
            sp = self.s.spellbook.find(short)
            if not sp or not self.spell_ok(sp, n):
                continue
            single = spell_kind(sp) in (None, "single")
            if not single and (aoe_no or not self.area_ok(n)):
                continue                        # an area spell on your list: only where area spells are allowed
            if single and not aoe_no and (cfg.multi_spell or cfg.auto_spells) and self.area_ok(n):
                continue                        # a crowded room: the area spell (yours, or the best one) comes first
            if self._real_reason_not(sp, rec):
                continue
            from .spells import calc
            lvl = self.st.level or cfg.char_level
            eff = calc(sp, lvl, rec, self.spellcasting(), cfg.spell_dmg_bonus).round_dmg
            rated = calc(sp, lvl, None, self.spellcasting(), cfg.spell_dmg_bonus).round_dmg or 1
            self._cast_pick(sp, eff, eff / rated, "your attack spell", mob, rec,
                            tgt if spell_kind(sp) in (None, "single") else "", n)
            return True
        return False

    def _no_melee(self, rec) -> bool:
        """A level-50+ full caster whose spells (any of them, cheap ones included) can still hurt this monster."""
        s, cfg = self.s, self.cfg
        if not (cfg.attack_spells or (cfg.auto_spells and s.spell_candidates())) or int(self.st.level or cfg.char_level or 0) < s.LOW_SPELL_FROM                 or not s.full_caster() or not rec:
            return False
        x = getattr(self, "x", None)
        if not (self.cast_on() or cfg.auto_nuke) or (x is not None and not x.may_cast_attack()):
            # (0.8.201, walk check: no spell can go out — Combat off at a guard, or max_off_casts used up — so the
            #  no-melee rule left a mage standing at the deranged priest for the full 300 s, neither casting nor
            #  swinging. When it can't cast, it swings)
            return False
        from .spells import is_attack_spell
        sb = s.spellbook
        mine = [sp for sp in s.known_spell_dicts() if is_attack_spell(sp) and sp.get("Number") not in sb.refused]
        # (livewalk_C 11-29: Nuke on + Combat off at the deranged priest 16/356 — single-target spells are off without
        #  Combat and one monster is too few for an area spell, so nothing could go out, yet it still wouldn't swing.
        #  Only the spells that may go out right now count)
        v_ = self.st.view
        mine = self._my_area_only(mine, len((v_.monsters if v_ else None) or []) or 1)
        return any(not sb.useless(rec, sp) for sp in mine)

    def _mana_backoff(self, mob, rec) -> bool:
        """0.8.223 (Dan, m1617c N1): a level-50+ caster that won't swing (_no_melee) and hasn't the mana for any spell
        that hurts this monster backs off a room and rests to full — standing there neither swinging, resting nor
        moving lasted minutes, until a hang-up. Not a follower (that's the leader's call); not with Rest off."""
        st, cfg, s = self.st, self.cfg, self.s
        if not getattr(cfg, "mana_backoff", False):
            return False        # (Dan 12-14: off by default — "most the time monster follow and you end up just making
            #                     a pile if it keeps running". Settings → Moving → Running)
        if not cfg.auto_rest or not st.max_ma or st.ma is None:
            return False
        if st.party and not self.x.leading():
            return False
        from .spells import is_attack_spell
        sb = s.spellbook
        hurt = [sp for sp in s.known_spell_dicts()
                if is_attack_spell(sp) and sp.get("Number") not in sb.refused and not sb.useless(rec, sp)]
        # only spells it would really cast: never a too-low one, and your Attack spells when one of them hurts it
        # (loops_sim 12-01, and data-PVE 11-24 "the cheapest spell that hurts it is 1": a level-63 mage never casts a
        #  1-mana spell, so between 1 and its real spell's cost it stood in the fight neither casting nor backing off)
        hurt = [sp for sp in hurt if not s.spell_too_low(sp)]
        usual = {(sb.find(x) or {}).get("Number") for x in (cfg.attack_spells or [])} if not cfg.auto_spells else set()
        hurt = [sp for sp in hurt if sp.get("Number") in usual] or hurt
        costs = [int(sp.get("ManaCost") or 0) for sp in hurt]
        res_ = 0 if self.monster_spell_all_mana(rec) else int(self._spell_reserve() or 0)
        if not costs or st.ma - res_ >= min(costs):
            return False                             # a spell that hurts it is affordable: it casts
        to_ = self._backoff_room()
        if to_ is None or self._lair_room(to_):
            # (Dan 12-14: "only if the room you're walking back into is not a regen room") — resting in a lair just
            # meets the next spawn
            if self.ready("mana_backoff_lair", 60):
                self.log(f"Out of mana for {mob[0]} — not backing off: the way out leads into a lair room")
            return False
        if not self.ready("mana_backoff", 20):
            return False
        self.log(f"Out of mana for {mob[0]} (MA {st.ma}/{st.max_ma}, the cheapest spell that hurts it is {min(costs)}) "
                 f"— backing off a room to rest")
        self._msg_rest_full = time.time()            # (rest to full: Rest below MA may be off)
        self.flee(count=False)
        return True

    def _backoff_room(self):
        """The room flee() would take us to (back the way we came, else the first exit shown), or None."""
        st, cfg = self.st, self.cfg
        here = st.room
        room = self.s.world.room(here) if here else None
        if not room:
            return None
        shown = set(st.view.exits) if st.view and st.view.exits else None
        last = st.history[-2] if len(st.history) >= 2 else None
        if last and cfg.go_back_if_running and any(ex.to == last and ex.visible and (shown is None or d in shown)
                                                   for d, ex in room.exits.items()):
            return tuple(last)
        for d in sorted(shown or [], key=lambda d: DIRS.index(d) if d in DIRS else 99):
            ex = room.exits.get(d)
            if ex is not None:
                return tuple(ex.to)
        return None

    def _lair_room(self, key) -> bool:
        """MME lists monsters that regenerate in this room (a lair: '(Max N): …')."""
        r = self.s.world.room(key) if key else None
        return bool(r and re.match(r"\(Max \d+\)", (r.lair or "").strip()))

    def _caster_only(self) -> bool:
        """A class whose melee is hopeless next to its spells (a mage): it casts whatever hurts, never swings
        while a spell can (Dan, 2026-11-12: 'A mage should never use melee unless they cant hit')."""
        cls = (self.st.char_class or self.cfg.char_class or "").strip().lower()
        return cls in self.CASTER_ONLY

    def _aoe_friendly(self) -> list:
        """Monsters here we don't attack (never-attack list, guards / neutral NPCs / good ones with attacking those
        off) that an area spell would hit anyway (0.8.201, Dan). Not unknown things (players / NPCs MME lacks are
        the AoE safety's job), not what can't be killed (the stone sphinx), not one that's attacking us."""
        st, cfg = self.st, self.cfg
        if not st.view or not st.view.monsters:
            return []
        ign = [x.lower() for x in (cfg.ignore_mobs or []) if x]
        only = [x.lower() for x in (cfg.only_mobs or []) if x]
        out = []
        for shown, rec in st.view.monsters:
            if self._quest_npc(rec):
                out.append(shown)                    # a quest NPC you talk to (board_fixes.QUEST_NPCS)
                continue
            if not rec or self._unkillable(rec) or self._is_hunted(rec):
                continue
            base = (rec.get("name") or shown).lower()
            if any(i in base for i in ign):
                out.append(shown)
            elif self._passive(shown, rec):
                out.append(shown)                    # (an area spell would set every passive one on us)
            elif not (only and any(o in base for o in only)) and not self.hostile(rec) and \
                    not self._attacked_me(shown):
                out.append(shown)
        return out

    def aoe_blocked(self) -> str | None:
        """pMUD's AoE safety: no area spells while someone outside the party is in the room (a PvP board
        reads an area spell as an attack), while we don't know who's here, or just after the party broke."""
        cfg, st = self.cfg, self.st
        # (0.8.201, bug hunt / Dan: an area spell hits everything in the room — a guard, a neutral shopkeeper or
        # something on your never-attack list got hit and fought back. Held while one's here, whatever AoE safety
        # says; the single-target spells still go out)
        fr = self._aoe_friendly()
        if not cfg.aoe_safety and not fr:
            return None
        why = f"{', '.join(fr)} here (not a target)" if fr else None
        if why:
            pass
        elif not st.view or time.time() - (st.view.t or 0) > 120:
            why = "not sure who's in the room"
        else:
            party = {n.lower() for n in st.party} | {(cfg.my_name or "").lower()}
            others = [p.split()[0].strip(".,") for p in (st.view.players or [])
                      if p.split() and p.split()[0].strip(".,").lower() not in party]
            if others and cfg.pvp_realm and not getattr(self.s, "pvp_off_seen", 0):
                # on a PVE realm an area spell can't touch another player (nor where the game says 'PVP Disabled')
                why = f"{', '.join(others)} in the room (not in the party)"
            elif time.time() - getattr(self.x, "_party_broke_at", 0) < 5:
                why = "the party just broke up"
            elif cfg.pvp_realm and hasattr(self.x, "walked_in") and self.x.walked_in():
                # Dan, 2026-11-18: Miserable logged back in where he'd hung up, straight into Revolution's
                # repeating tempest — single-target from the moment someone walks in, before the room list catches up
                why = f"{self.x.walked_in()} just walked in"
        if why and getattr(self, "_aoe_said", None) != (st.room, why):
            self._aoe_said = (st.room, why)
            self.log(f"No area spells: {why}")
        return why

    def _boss_big_spell(self, mob, rec, tgt, n, aoe_no) -> bool:
        """A boss with a respawn timer (MME's regen time): the hardest-hitting spell you know that can hurt it, with
        no setup — even with no attack spells set (Dan, 12-14: "for easy setup for any boss with a regen timer to just
        always use the hardest hitting spell" — a priest who melees everything swung at chimera and wraithlord when
        godstrike hurts them). Your own pick for it in Game Data → Monsters still wins (checked before this). Mana
        kept back for heals (Min mana for combat spells) isn't, since 12-20 (boss_spends)."""
        cfg, st = self.cfg, self.st
        if not getattr(cfg, "boss_big_spell", True) or not float(rec.get("regen_h") or 0) > 0:
            return False
        from .spells import spell_kind
        sb = self.s.spellbook
        cands = [sp for sp in self.s.spell_candidates(all_known=True)
                 if sp.get("Number") not in sb.refused and self.spell_ok(sp, n) and not sb.useless(rec, sp)
                 and not (aoe_no and spell_kind(sp) not in (None, "single"))]
        if not cands:
            return False
        avail = st.ma if st.max_ma else 10 ** 6       # (12-20: a boss gets all of it — not the healing reserve)
        # (rated as your attack list is: its resists and what casts have shown — not the raw numbers, which had
        #  magma blast over comet on the hanging tree)
        got = sb.choose([sp.get("Short") for sp in cands if sp.get("Short")], rec, st.level or cfg.char_level, avail,
                        0.0, self.spellcasting(), cfg.spell_dmg_bonus)
        if not got or float(got[2] or 0) <= 0:
            return False
        sp, _rated, eff, ratio, _src = got
        # (0.8.254, player report: a level-50 ranger with no attack spells set cast acid jet — ~80 a round — at the
        #  deranged priest instead of its ~200-a-round melee, and died.) Only when the spell out-hits your own melee:
        #  what your rounds have really done this session, else (nothing seen yet) only a full caster
        if not (self._caster_only() or self._no_melee(rec)):
            cl = getattr(self.s, "combatlog", None)
            seen = float(getattr(cl, "my_round_avg", 0.0) or 0.0) if getattr(cl, "my_rounds", 0) >= 10 else 0.0
            if (seen and float(eff) < seen) or (not seen and not self.s.full_caster()):
                return False
        kind = spell_kind(sp) or "single"
        self._cast_pick(sp, eff, ratio, "hardest-hitting: a boss with a respawn timer", mob, rec,
                        "" if kind != "single" else tgt, n)
        return True

    def monster_spell(self, rec):
        """Your per-monster pick: None = automatic, "" = melee only, else a spell's short name."""
        from .gamerules import eff
        ms = eff(self.cfg, "monster_spells")
        if rec and any(t.get("melee") and t["monster"] == (rec.get("name") or "").lower()
                       for t in (getattr(self.s.world, "room_tasks", None) or {}).values()):
            return ""                                # the floating key: spells don't touch it — melee only
        name = (rec.get("name") or "").lower() if rec else ""
        if name and name not in ms:
            from .board_fixes import MELEE_ONLY
            if name in MELEE_ONLY:
                return ""                            # (jeweled viper: immune to magic — Dan, 12-08)
        if not rec or not ms:
            return None
        if name in ms:
            return (ms[name] or {}).get("spell", "")
        from .spelltune import family
        fam = family(name)
        e = ms.get(fam)
        if e and e.get("variants"):
            return e.get("spell", "")
        return None

    def boss_spends(self, rec) -> bool:
        """A boss with a respawn timer (MME's regen time): your mana-saving settings — Min mana for combat spells /
        'only above N%' and Max casts — are for scripting, not for this. Dan, 12-20: "makes sense for a priest to cast
        when he's got lots of mana but save a good portion for healing… for bosses that doesn't apply". Rides on
        'Bosses with a respawn timer: always the hardest-hitting spell'."""
        return bool(rec) and bool(getattr(self.cfg, "boss_big_spell", True)) and float(rec.get("regen_h") or 0) > 0

    def monster_spell_all_mana(self, rec) -> bool:
        """Your per-monster pick says 'cast it even below Min mana for combat spells' (Dan, 12-20: a priest with
        'attack spells only above 80% mana' stopped godstriking the frost hydra at 80% — for a boss he wants it all)."""
        from .gamerules import eff
        ms = eff(self.cfg, "monster_spells") or {}
        name = ((rec or {}).get("name") or "").lower()
        if not name:
            return False
        if self.boss_spends(rec):
            return True
        e = ms.get(name)
        if e is None:
            from .spelltune import family
            e = ms.get(family(name))
            if not (e and e.get("variants")):
                return False
        return bool((e or {}).get("all_mana"))

    def _cast_override(self, short, mob, rec, tgt, n) -> bool:
        """Cast your chosen spell on this monster. False → melee instead (melee only, no mana, unknown spell)."""
        st, cfg = self.st, self.cfg
        if not short:
            self.spell_info = f"{rec['name']}: melee only (your setting)"
            return False
        sp = self.s.spellbook.find(short)
        if not sp:
            self.spell_info = f"{rec['name']}: your spell '{short}' isn't known — melee"
            return False
        if self.s.spell_too_low(sp):
            self.spell_info = f"{rec['name']}: {sp['Name']} is too low a spell at your level — picking a real one"
            self._ov_useless = True
            return False
        sb_ = self.s.spellbook
        why_not = self._real_reason_not(sp, rec)
        if why_not and why_not != "no mana":
            self.spell_info = f"{rec['name']}: {sp['Name']} — {why_not}; trying a spell that can"
            self._ov_useless = True
            return False
        if ((rec or {}).get("num", 0), sp.get("Number")) in sb_.no_effect:
            # only the game's own "no effect" overrules your pick for a monster — not MME's Magical rule, which had
            # Evolution quaking a single copsewight instead of the elemental fury he'd set (Dan, 2026-11-14)
            self.spell_info = f"{rec['name']}: {sp['Name']} had no effect on it — trying a spell that can"
            self._ov_useless = True               # (not 'melee': a magical monster shrugs that off too)
            return False
        cost = int(sp.get("ManaCost") or 0)
        need = cost
        reserve = 0 if self.monster_spell_all_mana(rec) else self._spell_reserve()
        ac = getattr(self, "_attack_cmd", None)
        aw = (cfg.attack_cmd or "").split()
        if st.in_combat and ac and aw and (ac[0] or "").split()[:1] == aw[:1] and st.max_ma:
            # already swinging this fight (there wasn't the mana for it): switching costs a round (*Combat Off* /
            # *Engaged*), so only for at least two rounds' worth (Grimor, 2026-12-03: MA 16 → 'aa', a regen tick to
            # 20 → 'turn', a round later MA 16 → 'aa' again — reserve 15, turn 2 mana × 2 casts a round)
            need = max(cost, 2 * self._round_mana(sp))
        if st.max_ma and st.ma - reserve < need:
            if need > cost and st.ma - reserve >= cost:
                self.spell_info = (f"{rec['name']}: staying on melee this fight — {sp['Name']} needs "
                                   f"{need} mana over your reserve to be worth switching")
            elif reserve >= st.max_ma:
                # (Grimor, 2026-12-03: "not enough mana for turn undead with max (34) mana" — he'd set 40 meaning 40%;
                #  it's mana points kept back, and 40 of 34 means no attack spell ever) Say so, not "not enough mana"
                self.spell_info = (f"{rec['name']}: Min mana for combat spells ({self._spell_reserve()}) is more "
                                   f"than your max mana ({st.max_ma}) — melee")
                if self.ready("reserve_over_max", 600):
                    self.log(f"No attack spells: Settings → Min mana for combat spells is {self._spell_reserve()} "
                             f"mana points, more than your max mana ({st.max_ma}). It's points, not %. Set it lower "
                             f"(0 = spend it all) to cast {sp['Name']}.")
            else:
                self.spell_info = f"{rec['name']}: not enough mana for {sp['Name']} — melee"
            return False
        from .spells import calc
        lvl = st.level or cfg.char_level       # (0.8.201, bug hunt: the game's level wins over a stale setting)
        eff = calc(sp, lvl, rec, self.spellcasting(), cfg.spell_dmg_bonus).round_dmg
        rated = calc(sp, lvl, None, self.spellcasting(), cfg.spell_dmg_bonus).round_dmg or 1
        self._cast_pick(sp, eff, eff / rated, "your choice for this monster", mob, rec, tgt, n)
        return True

    @staticmethod
    def _round_mana(sp) -> int:
        """Mana a full round of it costs: several casts a round for a quick spell (magma blast, 166 energy: 6 × 5)."""
        e = int(sp.get("EnergyCost") or 0)
        return max(1, int(sp.get("ManaCost") or 0) * (int(1000 / e) if 0 < e <= 500 else 1))

    def _kill_mana(self, row, rec) -> float:
        """Mana to kill this monster with this spell: casts needed for its HP × mana a cast. A quick spell stops when
        it dies (2 magma blasts finish what a second sphere of implosion would cost 25 for — Dan, 2026-11-03).
        No HP known: a round's mana for a round's damage."""
        sp, dmg = row[0], float(row[1] or 0)
        e = int(sp.get("EnergyCost") or 0)
        casts = int(1000 / e) if 0 < e <= 500 else 1
        per_cast = dmg / casts if casts else dmg
        hp = float((rec or {}).get("hp") or 0)
        if not hp or per_cast <= 0:
            return self._round_mana(sp) / max(dmg, 1)
        return math.ceil(hp / per_cast) * max(1, int(sp.get("ManaCost") or 0))

    def _overkill(self, mobs, rec, risky):
        """Grimor (12-02): "a target mob hp overkill threshold to switch to melee". With one monster here that has
        Overkill % of its HP or less left (its MME HP less the damage we've done to it), "melee" swings instead of
        casting and "cheaper" casts the cheapest spell that should still kill it this round. Not for bosses or
        dangerous fights (finish those fast); a caster that doesn't swing gets "cheaper" instead of "melee"."""
        cfg = self.cfg
        mode = (getattr(cfg, "overkill_mode", "off") or "off").lower()
        if mode not in ("cheaper", "melee") or not rec or len(mobs) != 1 or risky or rec.get("boss"):
            return None
        cl = getattr(self.s, "combatlog", None)
        left = cl.hp_left(rec) if cl else None
        hp = int(rec.get("hp") or 0)
        pct = max(0, min(100, int(getattr(cfg, "overkill_pct", 25) or 0)))
        if left is None or not hp or left > hp * pct / 100:
            return None
        if mode == "melee" and (self._caster_only() or self._no_melee(rec) or
                                (rec.get("name") or "").lower() in self._melee_immune_now()):
            mode = "cheaper"
        self._overkill_left = left
        if mode == "melee" and self.ready("overkill_said", 20):
            self.log(f"Finishing {rec['name']} with melee — about {left} HP left (Overkill under {pct}%)")
        return mode

    def _overkill_cheaper(self, mobs, mob, rec, tgt) -> bool:
        """The cheapest single-target spell expected to do at least the HP it has left this round, if it's cheaper
        than the spell going now. False = nothing cheaper will do: the normal pick carries on."""
        from .spells import spell_kind
        st, cfg, sb = self.st, self.cfg, self.s.spellbook
        left = getattr(self, "_overkill_left", 0) or 0
        avail = st.ma - self._spell_reserve() if st.max_ma else 10 ** 6
        names = list(self.s.spell_candidates()) if cfg.auto_spells else list(cfg.attack_spells or [])
        cur = self.s.world.spells.get(self._last_spell) if self._last_spell is not None else None
        cur_cost = int((cur or {}).get("ManaCost") or 0) or 10 ** 6
        best = None
        for sp, rated, eff, ratio, c, src in sb.evaluate(names, rec, st.level or cfg.char_level,
                                                         self.spellcasting(), cfg.spell_dmg_bonus):
            cost = int(sp.get("ManaCost") or 0)
            if spell_kind(sp) != "single" or eff < max(left, 1) or ratio < cfg.spell_min_pct / 100 or \
                    cost > avail or cost >= cur_cost or sp.get("Number") in sb.refused or sb.useless(rec, sp) or \
                    not self.spell_ok(sp, len(mobs)) or self.s.spell_too_low(sp):
                continue
            if best is None or cost < best[0]:
                best = (cost, sp, eff, ratio)
        if best is None:
            return False
        _cost, sp, eff, ratio = best
        if self._last_spell != sp["Number"] and self.ready("overkill_said", 20):
            self.log(f"Finishing {rec['name']} with {sp['Name']} — about {left} HP left (Overkill under "
                     f"{int(getattr(cfg, 'overkill_pct', 25) or 0)}%)")
        self._overkill_force = True
        try:
            self._cast_pick(sp, eff, ratio, f"finishing it, ~{left} HP left", mob, rec, tgt, len(mobs))
        finally:
            self._overkill_force = False
        return True

    def _dial_back(self, got, rec, risky, mode, pick):
        """Spell efficiency: k steps down the ladder of usable single-target spells for this monster
        (the spell tuner decides k from how the fights go). Dangerous fights and bosses: hardest spell."""
        tune = getattr(self.s, "spelltune", None)
        if not got or not tune or mode != "damage" or risky or rec.get("boss") or got[3] != "single":
            return got
        k = tune.level(rec.get("name", ""))
        cheap = int(self.cfg.spell_cheap_below_exp or 0)
        if cheap and float(rec.get("exp") or 0) < cheap:
            k = max(k, int(self.cfg.spell_eff_max_steps or 0) or 2)   # trash: the cheapest spell that still works
        floor = got[1] * max(0, min(100, int(self.cfg.spell_eff_floor_pct or 0))) / 100
        most = max(0, int(self.cfg.spell_eff_max_steps or 0))
        ladder, excl = [got], set()
        while len(ladder) <= max(k, 1) and len(ladder) <= most:   # one past k: the tuner learns if a weaker one exists
            excl.add(ladder[-1][0]["Number"])
            nxt = pick(tuple(excl))
            if not nxt or nxt[3] != "single":
                break
            if nxt[1] < floor:
                break                                # never down to a toy spell (magic missile at level 47)
            if self._kill_mana(nxt, rec) * STEP_DOWN_GAIN > self._kill_mana(ladder[-1], rec):
                break                                # not really cheaper to kill it with: keep the harder spell
            ladder.append(nxt)
        tune.note_ladder(rec.get("name", ""), len(ladder))
        return ladder[min(k, len(ladder) - 1)]

    # ---------------------------------------------------------- mana throttle
    def mana_saving(self) -> bool:
        """Mana is getting near the rest line: use the most mana-efficient spells so the fights
        keep going and mana regen catches up, instead of sitting down to meditate."""
        st, cfg = self.st, self.cfg
        if not cfg.mana_throttle or not st.max_ma or not cfg.rest_below_ma:
            return False
        on = st.ma_pct() < cfg.rest_below_ma + int(cfg.mana_throttle_band or 0)
        if on != getattr(self, "_saving_mana", False):
            self._saving_mana = on
            self.log("Mana getting low — switching to cheaper spells to keep going" if on
                     else "Mana back up — full-damage spells again")
        return on

    def cheapest_attack_cost(self) -> int:
        cfg = self.cfg
        if cfg.auto_spells:
            sps = self.s.spell_candidates()
        else:
            sps = [self.s.spellbook.find(x) for x in cfg.attack_spells or []]
        costs = [int(sp.get("ManaCost", 0) or 0) for sp in sps if sp and sp.get("Number") not in self.s.spellbook.refused]
        costs = [c for c in costs if c > 0]
        return min(costs) if costs else 0

    def mana_rest_can_wait(self) -> bool:
        """Mana is under 'rest below' but HP is fine: keep walking on cheap spells while there's
        mana for a few of them (and never below half the rest line)."""
        st, cfg = self.st, self.cfg
        if not cfg.mana_throttle or not st.max_ma:
            return False
        cheap = self.cheapest_attack_cost()
        if not cheap:
            return False
        floor = max(cfg.rest_below_ma / 2, 100.0 * (3 * cheap + int(self.cfg.spell_mana_reserve or 0)) / st.max_ma)
        return st.ma_pct() >= floor

    def _drain_heal(self, mob, rec, tgt, risky) -> bool:
        """Dan: the last monster, a weak one, and you're down to where you'd rest after the fight — drain it
        (dtch: a little mana for 50-100 HP) to come out of the fight not needing that rest. Not on one that's
        kicking your ass (kill that as fast as you can), not on undead (nothing to drain), not with the mana
        you'd rest for. True = cast (or waiting to)."""
        cfg, st = self.cfg, self.st
        # (judged by how hard it hits below, not by 'dangerous' — MME flags a giant spider as a boss)
        if not getattr(cfg, "drain_heal", True) or not st.max_hp or not st.max_ma:
            return False
        sp = self.s.spellbook.find((getattr(cfg, "drain_spell", "") or "dtch").strip())
        if not sp or sp.get("Number") in self.s.spellbook.refused or self.s.spellbook.useless(rec, sp):
            return False
        short = (sp.get("Short") or "").lower()
        # not one of yours (only mages have deathtouch). Until this session's 'spells' list is read: last session's,
        # else what the class can learn (Dan, 2026-11-04: Buddy, a Paladin, sent 'dtch serpent' right after a relog)
        known = st.known_spells if st.known_spells is not None else (cfg.known_spells or None)
        if known is not None:
            if short not in {str(k).lower() for k in known}:
                return False
        else:
            from .spells import class_spells
            cname = (st.char_class or cfg.char_class or "").lower()
            cls = next((k for k, v in self.s.world.classes.items() if v.get("Name", "").lower() == cname), 0)
            if not cls or sp["Number"] not in {c["Number"] for c in class_spells(self.s.world, cls, 0)}:
                return False
        # drain up to your rest max or 90%, whichever is lower, then back to a real spell (Dan, 2026-11-14)
        goal = min(90, int(cfg.rest_until_hp or 100))
        if st.hp * 100 / st.max_hp >= goal:
            return False
        nm_ = (rec.get("name") or "").lower()
        ab_ = rec.get("abils") or {}
        if rec.get("undead") or 109 in ab_ or "109" in ab_ or nm_ in getattr(self, "_drain_immune", set()):
            return False                             # undead / NonLiving (elementals): nothing to drain — PVE died
            # dtch'ing a surf elemental, "Your spell has no effect", HP 537 → dead (2026-10-29)
        dr = getattr(self, "_drain_track", None)
        if dr and dr[0] == nm_ and time.time() - dr[3] < 40 and st.hp < dr[1] and dr[2] >= 2:
            self._drain_immune = getattr(self, "_drain_immune", set()) | {nm_}
            self.log(f"Draining {rec.get('name')} isn't working (HP {dr[1]} → {st.hp} over {dr[2]} drains) — "
                     "killing it instead")
            return False
        avg = float(((rec.get("attack_data") or {}).get("mme_avg")) or 0)
        hits = getattr(self, "_eco_hits", {})
        seen = max([v for k, v in hits.items() if (rec.get("name") or "").lower() in k] or [0])
        # (12-24, a level-19 mage's report: the old 'hits for over 6% of max HP' rule never let a 199-HP mage drain a
        #  salamander — 36 a round, while his dtch does ~39 and heals it. A monster that out-hits the drain is still
        #  killed the fast way; one the drain out-heals is drained)
        try:
            from .spells import calc
            heal = calc(sp, st.level or cfg.char_level, rec, self.spellcasting(), cfg.spell_dmg_bonus).round_dmg
        except Exception:
            heal = 0
        if max(avg, seen / 2) >= max(heal, st.max_hp * 0.06):
            return False                             # it hurts: the hardest-hitting spell, kill it fast
        cost = int(sp.get("ManaCost") or 0)
        # (12-24, Dan: the drain is a heal — it may use the mana kept back from attack spells. It stops at the
        #  rest-for-mana line; 'rest below mana' 0 (never rest for mana) is no line, not 30%)
        floor = int(st.max_ma * int(cfg.rest_below_ma or 0) / 100)
        if st.ma - cost < floor:
            return False
        if not self.ready("cast", cfg.spell_round_secs if st.in_combat else 2.0):
            return True
        self.status = f"Draining {mob[0]} ({sp.get('Name')}) — HP {st.hp}/{st.max_hp}, back over {goal}% before it dies"
        if self.ready("drain_note", 30):
            self.log(self.status)
        self.why("cast", spell=short, target=(rec or {}).get("name"), area=False, note="drain heal", hp=st.hp, mobs=1)
        self._last_spell = sp["Number"]
        self._cast_sent_at, self._cast_target, self._cast_area = time.time(), (rec or {}).get("name"), False
        self.s.spellbook.note_cast(rec, sp)
        self.x.counted_cast()
        dr = getattr(self, "_drain_track", None)
        fresh = dr and dr[0] == nm_ and time.time() - dr[3] < 40      # (the same fight: drains a round apart)
        self._drain_track = (nm_, dr[1], dr[2] + 1, time.time()) if fresh else (nm_, st.hp, 1, time.time())
        self.send(cfg.cast_cmd.format(short=short, target=tgt).strip())
        self._melee_on = False
        return True

    def _danger_opener(self, mobs, risky) -> bool:
        """0.8.227.10 (Dan: "mist stone giant chieftain… that's a room curse, not a targeted curse — the correct
        response is just mist. I'd also like to be able to use multiples, 1 per round… Mist first round, stnk second
        round. If the main boss resists the first cast, mist again the second round, ignoring whether any of the
        little guys resist"). 'Dangerous fight: curse first' takes a list ("mist, stnk"): one a round, in order. A
        room curse (MME: every monster here) goes out with no target. The main monster — the boss, else the one
        we're fighting — resisting it means the same spell again next round (3 tries at most); anyone else
        resisting doesn't count. True while the opener still has a cast to make (this round or the next)."""
        cfg, st = self.cfg, self.st
        sb_ = self.s.spellbook
        seq = [w for w in re.split(r"[,;\s]+", str(cfg.danger_opener_spell or "").strip()) if w]
        boss = next((m for m in mobs if (m[1] or {}).get("boss")), mobs[0])
        d = getattr(self, "_dopen", None)
        if not d or d.get("room") != st.room or d.get("seq") != seq:
            d = self._dopen = {"seq": seq, "i": 0, "sent": 0.0, "tries": 0, "resisted": False, "room": st.room,
                               "main": (boss[0] or "").lower()}
        if d["sent"]:
            # the last curse is out and the main monster took it: the attack spell goes now (Dan, 2026-12-06: "Mist is
            # an instant spell and mudpilot should immediately nuke… after" — PVE Miserable waited for the round
            # clock, 1-4.6 s, and lost a whole round in the Old Mine; an attack spell sent now engages and fires on the
            # next round, as 'mist' then 'esto' 1.3 s later did). A wait of 0.4 s lets the resist line arrive first
            last_ = d["i"] >= len(seq) - 1
            if last_ and not (d["resisted"] and d["tries"] < 3):
                if time.time() - d["sent"] < 0.4:
                    return True
                self._danger_open_done = True
                self._cool["cast"] = 0
                return False
            if time.time() - d["sent"] < 1.0 or not self.slot_free():
                return True                          # this round's curse is out: the next one goes next round
            if not (d["resisted"] and d["tries"] < 3):
                d["i"], d["tries"] = d["i"] + 1, 0
            d["sent"], d["resisted"] = 0.0, False
        n_mobs = len(mobs)
        from .spells import spell_kind
        while d["i"] < len(seq):
            sp = sb_.find(seq[d["i"]])
            # (an area curse waits for the AoE safety too: a stranger, a guard, the Wooden Hut's friendly Enigma Lord)
            area_ = bool(sp) and (int(sp.get("Targets") or 0) in (0, 6, 10) or spell_kind(sp) in ("divided", "full"))
            dead_ = (getattr(self, "_dopen_dead", None) or {}).get(seq[d["i"]].lower(), 0) >= 2
            if sp and not dead_ and self.spell_ok(sp, n_mobs) and not sb_.useless(boss[1], sp) and \
                    not (area_ and self.aoe_blocked()):
                break
            d["i"], d["tries"] = d["i"] + 1, 0       # unknown, too dear, or no use on the boss: the next one
        if d["i"] >= len(seq):
            self._danger_open_done = True
            return False
        if not st.in_combat and not d.get("cmd") and not self.slot_free():
            # this round's spell already went (a bless, a heal): engage now — a swing still fits in this round — and
            # the curse goes next round (report 12-15: 'armr' on walking in, then nothing till the next round for
            # 'disf': a whole round without an attack. Dan: "he can bless then engage in the same round")
            return False
        if not self.slot_free() or not self.ready("dopen", 1.5):
            return True
        short = seq[d["i"]]
        from .spells import spell_kind
        area = spell_kind(sp) in ("divided", "full") or int(sp.get("Targets") or 0) in (0, 6, 10)
        tgt = "" if area else self.target_word(boss)
        again = d["tries"] > 0
        d["sent"], d["tries"] = time.time(), d["tries"] + 1
        d["cmd"] = cfg.cast_cmd.format(short=short, target=tgt).strip()
        self.status = (f"Dangerous fight ({risky}) — {short}" + (" again (it resisted)" if again else "")
                       + (f" ({d['i'] + 1} of {len(seq)})" if len(seq) > 1 else ""))
        self.log(self.status)
        self.send(d["cmd"])
        return True

    def _danger_resist_line(self, text):
        """The opener's main monster resisted this round's curse ("The stone giant chieftain resists!")."""
        d = getattr(self, "_dopen", None)
        if not d or not d.get("sent") or time.time() - d["sent"] > 5 or not d.get("main"):
            return
        low = text.lower()
        mine = time.time() - d["sent"] < 3 and getattr(self, "_last_spell_cmd", None) == d.get("cmd")
        if time.time() - d["sent"] < 3 and low.strip() == "your command had no effect.":
            # (report 12-15: 'disf' — divine disfavour, a spell learned from an item — got this on every fight all
            #  day: not a spell this character can cast. Twice and it's dropped from the opener for the session)
            seq_ = d.get("seq") or []
            sh_ = seq_[d["i"]].lower() if d["i"] < len(seq_) else None
            if sh_:
                bad = self.__dict__.setdefault("_dopen_dead", {})
                bad[sh_] = bad.get(sh_, 0) + 1
                if bad[sh_] == 2:
                    self.log(f"Dangerous-fight opener '{sh_}': the game says 'Your command had no effect' — not a "
                             "spell you can cast? Leaving it out this session (Settings → Combat to change it)")
        if mine and "already cast a spell this round" in low:
            # (hunt 12-06 fight_openers: PVE Miserable 12-06, 7 of 56 openers — mist went out a second after a bless
            #  and the game said "You have already cast a spell this round!": the curse never went up, but counted as
            #  cast and the nuke went on without it.) Not cast: the same curse again once the slot's free, no try used
            d["sent"], d["tries"] = 0.0, max(0, d["tries"] - 1)
            self._cool["dopen"] = 0
            return
        if mine and re.search(r"you attempt to cast [^,!]*,? (?:but|and) fail|you fail to cast|spell fizzles", low):
            d["resisted"] = True                     # a fizzle: not up — the same curse again (a try, 3 at most)
            return
        if d["main"] in low and re.search(r"\bresists?\b|\bunaffected\b|no effect|shrugs off", low):
            d["resisted"] = True

    def fight_is_dangerous(self, mobs) -> str | None:
        """Why this fight counts as dangerous (for the curse opener), or None. Decided once per fight."""
        cfg, st = self.cfg, self.st
        if not (cfg.danger_opener_spell or cfg.danger_big_spells):
            return None
        if getattr(self, "_risky", None) is not None and getattr(self, "_risky_key", None) == st.room:
            return self._risky or None
        recs = [r for _s, r in mobs if r]
        why = ""
        if cfg.danger_opener_mobs and len(mobs) >= int(cfg.danger_opener_mobs):
            why = f"{len(mobs)} monsters"
        elif any(r.get("boss") for r in recs):
            why = "a boss"
        elif st.max_hp and st.hp:
            from .danger import fight_estimate
            est = fight_estimate(self.s.danger, recs)
            if est >= st.hp * int(cfg.danger_opener_pct or 50) / 100:
                why = f"~{est:.0f} damage expected"
        self._risky, self._risky_key = why, st.room
        return why or None

    def spellcasting(self) -> int:
        """Your Spellcasting: what the game showed last ('st'), else the Combat tab's number."""
        return int(self.st.spellcasting or self.cfg.spellcasting or 0)

    def _cast_pick(self, sp, eff, ratio, note, mob, rec, tgt, n):
        st, cfg = self.st, self.cfg
        now = time.time()
        if cfg.bs_weapon_for_spells and getattr(self, "_bs_back", None):
            # still holding the backstab blade (it missed, or the fight went on): the normal weapon before casting
            w_, self._bs_back = self._bs_back, None
            self._bs_shield_on = False
            for c_ in (w_ if isinstance(w_, list) else [f"eq {w_}"]):
                self.send(c_)
        self._area_cast_t = now if not tgt else 0     # the game repeats it each round (see extras: a player walks in)
        # MajorMUD repeats your attack spell every round by itself. Sending it again restarts the
        # fight ("*Combat Off*" / "*Combat Engaged*") and loses a round — so only re-send when the
        # spell or target changes, or our hits have stopped coming.
        same = self._last_spell == sp["Number"] and getattr(self, "_cast_target", None) == (rec or {}).get("name")
        landing = now - max(getattr(self, "_last_hit_at", 0), getattr(self, "_cast_sent_at", 0)) < \
            float(cfg.spell_round_secs) * 2.2
        if now < getattr(self, "_cast_block_until", 0):
            return        # "You have already cast a spell this round!" — the next round, not before
        same_target = getattr(self, "_cast_target", None) == (rec or {}).get("name")
        cur_t = getattr(self, "_cast_target", None)
        # the game is repeating the drain spell (death touch) but the drain is done — at the rest max / 90%: switch
        # now, or it drains every round to 100% (Dan, 2026-11-14: Miserable PVE 75% → 84 → 91 → 99% on dtch)
        dsp = self.s.spellbook.find((getattr(cfg, "drain_spell", "") or "dtch").strip())
        drain_done = bool(dsp) and self._last_spell == dsp.get("Number") and sp.get("Number") != dsp.get("Number")
        alive = bool(cur_t and st.view and any((r or {}).get("name") == cur_t for _s, r in st.view.monsters))
        # ...unless what we'd cast now is far better: out of mana it settles for magic missile, and once the mana
        # is back that one wasted round beats two minutes of 35-damage rounds (PVE died that way, 2026-11-02:
        # magm wanted, mmis kept, mana 384, HP 632 → dead).
        much_better = eff >= 2 * (getattr(self, "_cast_eff", None) or eff + 1) or drain_done
        # an area spell the game is repeating that isn't allowed any more (a stranger walked in, the room dropped
        # under the 'at least N'): send the new choice, which stops the repeat — don't keep it going
        area_stale = bool(getattr(self, "_cast_area", False)) and sp.get("Number") != self._last_spell             and not self.area_ok(n)
        # The game is already repeating our spell: an area spell (esto) hits everyone, and a single-target one
        # keeps going at its monster while that's still here. Re-sending — because the room list came back
        # in a different order, or the picker now prefers another monster — only toggles *Combat Off* /
        # *Combat Engaged* and wastes the round.
        ovk = getattr(self, "_overkill_force", False)       # (overkill: switching down mid-fight is the point)
        if st.in_combat and self._last_spell is not None and landing and \
                (getattr(self, "_cast_area", False) or alive) and not same and not much_better and not area_stale and not ovk:
            cur = self.s.world.spells.get(self._last_spell) or {}
            cost = int(cur.get("ManaCost") or 0)
            if not st.max_ma or st.ma - self._spell_reserve() >= cost:
                self.status = f"Casting {cur.get('Name', 'spell')} ({n} here)"
                self.why("keep_casting", spell=cur.get("Short"), wanted=sp.get("Short"), target=cur_t,
                         why="the game is repeating it — not re-sending")
                return
        if st.in_combat and same_target and self._last_spell is not None and self._last_spell != sp["Number"] \
                and now - getattr(self, "_cast_sent_at", 0) < 20 and not much_better and not area_stale and not ovk:
            cur = self.s.world.spells.get(self._last_spell) or {}
            cost = int(cur.get("ManaCost") or 0)
            if not st.max_ma or st.ma - self._spell_reserve() >= cost:
                # mid-fight: the game keeps repeating the current spell; changing it now restarts the fight
                # (*Combat Off*) and loses a round. The new choice starts with the next monster.
                self.status = f"Casting {cur.get('Name', 'spell')} at {mob[0]} ({n} here)"
                return
        if st.in_combat and same and landing:
            self.status = f"Casting {sp['Name']} at {mob[0]} ({n} here)"
            return
        if not st.in_combat and now - getattr(self, "_cast_sent_at", 0) < 3.5:
            self.status = f"Casting {sp['Name']} at {mob[0]} — waiting for the fight to start"
            return        # just cast it: a second one before *Combat Engaged* restarts the fight
        self.spell_info = f"{sp['Name']} on {rec['name']}: {eff} dmg/round ({ratio:.0%} of rated, {note})"
        if self._last_spell != sp["Number"]:
            if self._last_spell is not None:
                c, f = self.s.spellbook.tries.get(sp["Number"], (0, 0))
                seen = f", casts landed {c - f}/{c}" if c >= 6 else ""
                self.log(f"Switching spell → {sp['Name']} ({eff} dmg/round, {ratio:.0%} effective vs {rec['name']}, "
                         f"{note}, Spellcasting {self.spellcasting()}{seen})")
            self._last_spell = sp["Number"]
        if self.ready("cast", cfg.spell_round_secs if st.in_combat else 2.0):
            self.status = f"Casting {sp['Name']} at {mob[0]} ({n} here)"
            self._cast_sent_at, self._cast_target = time.time(), (rec or {}).get("name")
            self._cast_area = not tgt
            self._cast_eff = eff
            self.why("cast", spell=sp.get("Short") or sp["Name"], target=(rec or {}).get("name"), area=not tgt,
                     dmg=eff, pct=round(ratio, 2), note=note, mobs=n, in_combat=st.in_combat)
            self.s.spellbook.note_cast(rec, sp)
            self.x.counted_cast()
            self._attack_cmd = (cfg.cast_cmd.format(short=sp.get("Short") or sp["Name"], target=tgt).strip(), now)
            self._al_answered = {}                 # a fresh attack of ours: answer whoever joins it
            self.send(self._attack_cmd[0])
        self._melee_on = False

    def _search_blockers(self) -> list:
        """Monsters here that stop Search each room (shown names): one we'd fight, one attacking us, or one that
        attacks on sight. Shopkeepers, town NPCs and ones set not to be attacked don't; Eco's walk-pasts do — clear first (12-12
        report: the Nekojin village's tent was never searched — its elder and guardians never get fought)."""
        st = self.st
        mons = [m if isinstance(m, tuple) else (str(m), None)
                for m in ((st.view.monsters if st.view else None) or [])]
        if not mons:
            return []
        try:
            # (Dan, 12-12: clear the room first, then search — searching with monsters standing there loses rounds. So
            #  anything we could fight blocks it, Eco's walk-pasts too: only ones we never fight don't)
            fight = {sh for sh, _r in (self.attackable() or [])}
            return [sh for sh, rec in mons if sh in fight or self._attacked_me(sh) or self.is_aggressive(rec, sh)]
        except Exception:
            return [sh for sh, _r in mons]          # (can't tell: as before — not with monsters here)

    def _search_blocked(self) -> bool:
        """Search each room can't go here yet: monsters that count (above) — said once a room, in the log."""
        st = self.st
        bl = self._search_blockers()
        if not bl:
            return False
        if getattr(self, "_search_why_room", None) != st.room:
            self._search_why_room = st.room
            self.log("Search each room: not searching here yet — " + ", ".join(sorted(set(bl))) + " here")
        return True

    def _search_due(self) -> bool:
        """Search each room has a search to send in this room now (an 'abil' re-read waits for it)."""
        st, cfg = self.st, self.cfg
        if not (cfg.auto_search and st.room) or st.in_combat:
            return False
        if st.room == self._searched_room and not getattr(self, "_search_left", 0) \
                and not getattr(self, "_search_look", 0):
            return False
        try:
            return not self.x.in_any_stash(st.room) and not self._search_blockers()
        except Exception:
            return False

    def _follow_settling(self, now) -> bool:
        """Following someone else's walk and only just in this room (under 1.2 s): Search each room waits."""
        st = self.st
        try:
            following = bool(st.party) and len(st.party) > 1 and not self.x.leading() and not self.walking
        except Exception:
            following = False
        ra = getattr(self, "_room_at", (None, 0))
        return following and ra[0] == st.room and now - ra[1] < 1.2

    def misc_tick(self) -> bool:
        """Auto-light in dark rooms, auto-hide while resting, auto-search rooms MME says hide an exit."""
        st, cfg = self.st, self.cfg
        if self._dark_light():
            return True
        if st.in_combat:
            return False
        if not st.resting:
            self._hidden_seq = -1
        elif cfg.auto_hide and self._hidden_seq != st.room and not getattr(st, "meditating", False) \
                and self.ready("hide", 30):
            # once a rest per room — not every 30 s (each Enter's room view counted as a new room) — and never while
            # meditating: hiding stands you up from it (Qzyphus, 12-08: 'hide' every 30 s cut nearly every meditate
            # after one tick, ~45-50% mana, and the walk went on)
            self._hidden_seq = st.room
            self.send(cfg.hide_cmd)
            return True
        if cfg.auto_search and st.room and not self.x.in_any_stash(st.room) and not st.in_combat \
                and not self._search_blocked():
            # (Dan, 12-08: search a room only once it's cleared — not with monsters still standing in it. 12-12: the
            #  ones we'd never fight and that won't attack us — shopkeepers, town NPCs — don't count; Eco's walk-pasts do)
            # (never a stash room: searching turns the hidden stash into loot — 0.8.201, bug hunt)
            # every room, once (Search each room × times): hidden gold and items (Dan, 2026-11-07). Hidden exits on
            # the way are searched by the walker whatever this says ('search north' till it's found — _search_gate)
            if st.room != self._searched_room:
                self._searched_room, self._search_left = st.room, max(int(cfg.search_count or 1), 1)
                self._search_answered = True          # a new room's first search never waits on the last room's
                self._search_look = 0
            if getattr(self, "_search_left", 0):
                # (12-23 report, a follower: searching the moment it walked in behind the leader, with the game saying
                #  'Why don't you slow down' — the search queued ahead of its attack and the fight was over before
                #  the attack went. Hold searches 4 s after the game says we're too fast, and when following, let the
                #  room settle 1.2 s first: its monsters and the party's attacks show, and a fight goes first)
                now_ = time.time()
                if now_ - getattr(self, "_too_fast_at", 0) < 4:
                    return True
                if self._follow_settling(now_):
                    return False
                # Grimor, 2026-12-02: 'Search each room 2 times' searched only every 2nd room — a 2 s gap between
                # searches skipped the next room and the walk moved on before the 2nd. Now: the next search goes as
                # soon as the last one is answered (2 s at most), and the walk waits for this room's searches.
                if not (getattr(self, "_search_answered", True) or self.ready("search", 2)):
                    return True
                self._cool["search"] = time.time()
                self._search_answered = False
                self._search_left -= 1
                self.send("search")
                if not self._search_left:
                    self._search_look = time.time()   # look once it's answered (below)
                return True
            # (12-25 report: the look went out with the last search, came back before the search's 'You notice 63
            #  silver nobles… here' and the walk moved on without picking it up. Now the walk waits for the last
            #  search's answer (3 s at most), then looks: what it turned up shows, and loot / the Get button take it)
            lk = getattr(self, "_search_look", 0)
            if lk:
                if getattr(self, "_search_answered", True) or time.time() - lk > 3:
                    self._search_look = 0
                    self.send("")
                return True
        return False

    def set_mode(self, mode: str):
        """MegaMUD manual/auto defaults: apply that mode's switches when walking starts/stops."""
        cfg = self.cfg
        if mode == self._mode:
            return
        self._mode = mode
        if cfg.ignore_mode_defaults:
            return
        d = (cfg.mode_defaults or {}).get(mode) or {}
        changed = False
        for k, v in d.items():
            if k in ("no_hang", "no_wait", "hands_off", "sneak_by", "auto_search", "pvp_mode", "auto_light"):
                continue                              # never switched by a mode — only by you (Search: Dan,
                                                      # 2026-12-05 — stays on until you turn it off; Light: Dan 12-20,
                                                      # Tank's Light went off every time a walk started or stopped)
            if k == "auto_combat" and getattr(self, "run_pin", False):
                continue                              # a Run / Sneak trip owns Combat till it's over (report 12-08:
                                                      # Run picked again mid-walk → stop/start → Combat back on)
            if hasattr(cfg, k) and getattr(cfg, k) != v:
                setattr(cfg, k, v)
                changed = True
        if changed:
            self.s.on_settings_changed()

    def locate_off(self) -> bool:
        """'pro' given up on for now: 3 misses IN A ROW. Any answer it understood starts the count again (Dan,
        2026-11-29: one 'You are stunned!' reply in the Dark Pit was the 3rd miss of the whole day, 'pro' went off for
        the session, and every pit after that stopped the loop — 'couldn't find the path for 60s', Rego, again)."""
        ok = self.st.locate_ok
        if ok != getattr(self, "_locate_ok_mark", 0):
            self._locate_ok_mark = ok
            self._locate_failed = 0
            self._no_locate = False                  # (it answered after all)
        if not ok and not getattr(self.s.world, "paradigm", True):
            # (Dan, 2026-12-08) a stock board's 'pro' is your profile settings — no 'Location:' line — and it went out
            # mid-fight ('pro' → 17 lines of Display Mode / Talking speed…, then hung up at 9/41 HP). Off Paradigm it's
            # never sent by MudPilot; if the board does give a room number (you typed it and it answered), it's back on
            if not getattr(self, "_no_locate", False):
                self._no_locate = True
                self.log(f"Not Paradigm: '{(self.cfg.locate_cmd or '').strip()}' doesn't give a room number here — "
                         "going by the room tracker")
            return True
        return self._locate_failed >= 3

    def maybe_locate(self) -> bool:
        """Lost or unsure which room this is? Ask the board (`pro` on Dan's board) instead of guessing."""
        st, cfg = self.st, self.cfg
        cmd = (cfg.locate_cmd or "").strip()
        dark = time.time() - getattr(st, "dark_at", 0) < 20
        if not cmd or self.locate_off() or st.in_combat or st.pending or not (st.view or dark)                 or self.in_deadly() or self.x.stunned():
            return False
        if st.room:
            self._unsure_since = 0.0
            lc = getattr(st, "located", None)
            if not lc or lc[0] != st.room:
                self._known_since_locate = True   # moved on from where the last 'pro' answered: a new question
            return False
        now = time.time()
        if not self._unsure_since:
            self._unsure_since = now
        # a couple of seconds for the normal tracker to narrow it down by itself first. 15 s between asks only when
        # the room was never known since the last one (bug hunt 11-29: every short Dark Pit lap stood ~15 s in the
        # empty pit waiting on this, 199 laps / ~20 min in 2 days)
        min_gap = 3 if getattr(self, "_known_since_locate", False) else 15
        if now - self._unsure_since < 2.5 or now - self._locate_at < min_gap:
            return False
        if self._locate_at and st.locate_ok == self._locate_seen and                 now - getattr(self, "_stun_seen", 0) > 15:
            self._locate_failed += 1          # the last `pro` didn't give a room we could read (stunned doesn't count)
            if self._locate_failed >= 3:
                if not st.locate_ok:
                    self._no_locate = True        # never a room number this session: a Rego doesn't bring it back
                self.log(f"'{cmd}' didn't return a room number 3 times — not asking until it answers or Rego")
                return False
        self._locate_seen = st.locate_ok
        self._locate_at = now
        self._known_since_locate = False
        st.locate_until = now + 4
        self.status = f"Checking location ({cmd})"
        self.send(cmd)
        return True

    QUEST_CMD_RE = re.compile(r"^\s*(?:say|ask|give|push|pull|press|twist|turn|raise|lift|touch|use|place|put|"
                              r"drop|offer|pray|kneel|read|insert|ring|light|search|dig)\b", re.I)

    QUEST_POKE_GAP = 600      # a quest-style command re-reads 'abil' at most this often
    FLAGS_ASK_GAP = 120       # …a party member's '@flags' question at most this often

    def note_quest_cmd(self, cmd, from_bot=False):
        """A command that might finish a quest step (said by you or the bot): read 'abil' again shortly. Leading,
        the party's MudPilots check theirs too for a while (Dan, 2026-11-09: tell me when his flag goes up).
        Only on Paradigm, where 'abil' lists quest flags — a stock board's is race abilities and Coin Handling,
        and re-reading it after every say/drop/read was ~3 'abil's in 90 s for nothing (Dan, 2026-12-08)."""
        if not getattr(self.s.world, "paradigm", True) and not self._has_quest_flags():
            return                                # (a stock board that does have quest flags — Omni — still counts)
        if from_bot and re.match(r"^\s*(?:drop|put)\b", cmd or "", re.I):
            return                                # MudPilot's own junk drops / stashing, not a quest step
        if from_bot and not getattr(getattr(self.s, "remote", None), "_in_do", False) and \
                not re.match(r"^\s*(?:say|ask)\b", cmd or "", re.I):
            # (Dan, 12-14: "miserable on omni still uses abil a lot... it shouldn't, or at least shouldn't hardly
            #  ever" — every one was after something MudPilot did itself: 'search e' for a hidden exit, a route's
            #  'touch rod barrier' / 'pull lever', 'drop log' stashing the raft, 'give log to dimebag', 'use potion
            #  of levitation'. Its own walking and errands aren't quest steps; what you type is, and what a leader
            #  has you do (@do), and talking to someone ('ask sphinx stars'). A way on behind a quest flag still
            #  re-reads — that's set where it's walked)
            return
        if self._party_give(cmd):
            return                                # handing a party member something isn't a quest step
        if self.QUEST_CMD_RE.match(cmd or "") and not self._spell_at_monster(cmd) and not self._routine_cmd(cmd):
            self._quest_poke = time.time()            # (12-11: no 'quest watch' on the followers any more)

    def _party_give(self, cmd) -> bool:
        """'give 50 gold Tommy' / 'give log to dimeb': to a party member or another player here, not to an NPC."""
        m = re.match(r"^\s*give\s+.+?\s+(?:to\s+)?(\w+)\s*$", cmd or "", re.I)
        if not m:
            return False
        w = m.group(1).lower()
        names = set(self.st.party or {}) | set(getattr(getattr(self.st, "view", None), "players", None) or [])
        return len(w) >= 3 and any((n or "").split()[0].lower().startswith(w) for n in names if (n or "").split())

    def _routine_cmd(self, cmd) -> bool:
        """Auto-search's bare 'search' in every room and 'use <weapon>' (a bless off something worn or wielded) are
        routine, not quest steps: each one re-read 'abil' (Grimor, 2026-12-05: 26 'abil's in one screen, every one
        after an auto-search or 'use black flail'). An ability-gated text exit on a route still re-reads (walk)."""
        c = (cmd or "").strip().lower()
        if c in ("search", "sea", "sear", "searc"):
            return True
        if self._map_cmd_here(c):
            return True
        if re.match(r"^drop\s+\d+\s+(?:copper|silver|gold|platinum|runic)", c):
            return True                       # (the coin-weight drop on the way: Buddy 12-07 'drop 5 silver nobles')
        mr = re.match(r"^read\s+(.+)$", c)
        if mr and self._spell_scroll(mr.group(1)):
            return True                       # (learning a spell from a shop scroll: Grimor 12-10 'read disr')
        mu = re.match(r"^use\s+(.+)$", c)
        if mu:
            from .gamestate import worn_list
            want = mu.group(1).split()
            for n, _slot in worn_list(getattr(self.st, "carrying", "") or ""):
                words = n.lower().split()
                if n.lower() == mu.group(1) or (want and words and words[-1] == want[0]) or \
                        all(any(w.startswith(x) for w in words) for x in want):
                    return True
        return False

    def _spell_scroll(self, what) -> bool:
        """'read disr' / 'read divine f' names a 'scroll of …' (the spell scrolls the magic shops sell): learning a
        spell, not a quest step. Grimor, 2026-12-10: buying and reading scrolls at the Blue Tower sent 'abil' a few
        seconds after every 'read'. 'read sign' / 'read book' / 'read plaque' still re-read."""
        want = [x for x in (what or "").lower().split() if x not in ("scroll", "of")]
        if not want:
            return (what or "").strip().lower().startswith("scroll")
        names = getattr(self.s.world, "item_names", None) or {}
        for n in names:
            if not n.startswith("scroll of "):
                continue
            words = n[len("scroll of "):].split()
            if all(any(w.startswith(x) for w in words) for x in want):
                return True
        return False

    def _map_cmd_here(self, c) -> bool:
        """A command the map knows as a way on from this room — an exit's own text ('go hatch', 'climb rope') or an
        action that opens one ('push sarcophagus', 'pull lever') — is walking, not a quest step. Each one re-read
        'abil', and leading, put the whole party on a 10-minute quest watch ('abil' every 30 s): Grimor 12-07 after
        'push sarcophagus'; Dan 12-07, Buddy typing 'abil' 3-4 times a minute after the Lost City hatch. A way on
        that's behind a quest flag (Ability: … gate) still counts — that's where a flag can change."""
        w = self.s.world
        rooms = set()
        if self.st.room:
            rooms.add(tuple(self.st.room))
        try:
            if self.walking and self.path is not None and 0 <= self.idx < len(self.path.steps):
                stp = self.path.steps[self.idx]
                if stp.room:
                    rooms.add(tuple(stp.room))
        except Exception:
            pass
        if not rooms:
            return False
        try:
            gate = w.ABIL_GATE_RE
            if rooms & set(w.action_rooms(c)):
                # the exits those actions open: any behind a quest flag → not routine
                for key, r in w.rooms.items():
                    for ex in r.exits.values():
                        for a in getattr(ex, "actions", None) or []:
                            at = tuple(a["at"]) if a.get("at") else key
                            if at in rooms and any((x or "").strip().lower() == c for x in a.get("cmds") or []):
                                if gate.search(ex.etype or ""):
                                    return False
                return True
            for rm in rooms:
                r = w.room(rm)
                for ex in (r.exits.values() if r else ()):
                    if ex.kind == "text" and ex.accepts(c):
                        return not gate.search(ex.etype or "")
        except Exception:
            return False
        return False

    def _spell_at_monster(self, cmd) -> bool:
        """'turn fierce zombie' is a Cleric's turn-undead spell at a monster in the room, not a quest step like
        'turn stand' — it mustn't send 'abil' after every cast (Grimor, 2026-12-04)."""
        parts = (cmd or "").strip().lower().split(None, 1)
        if len(parts) < 2:
            return False
        verb, rest = parts[0], parts[1].split()[0]
        try:
            known = (getattr(self.s, "known_spell_dicts", None) or (lambda: []))()
            if not any((sp.get("Short") or "").lower() == verb for sp in known) and \
                    not any((sp.get("Short") or "").lower() == verb for sp in self.s.world.spells.values()):
                return False
        except Exception:
            return False
        view = getattr(self.st, "view", None)
        for shown, _rec in (getattr(view, "monsters", None) or ()):
            if any(w.startswith(rest) for w in str(shown).lower().split()):
                return True
        return False

    QUEST_WATCH_EVERY = 30        # while a quest watch is on: read 'abil' this often (in a quiet moment)
    LOGIN_QUIET = 20              # the first read of a session: not before this long in the game...
    LOGIN_LATE = 300              # ...and say so once if no quiet moment has come by now

    def flag_step_read_due(self, now=None) -> bool:
        """A quest-style command of ours since the last 'abil' read, with a party member's '@flags' question around
        it: the leader had us do the step ('/Grimor @do ask sergeant saracen') and asks again ~10 s later. Read now,
        whatever the gaps, and with the NPC standing here. Qzyphus 12-12, Small Pyramid entrance: the guard sergeant
        and his guards counted as 'monsters here' (and the 120 s gap since the last read) so the follower never
        re-read, answered DaoLordQuest 1 again, and the trip was refused — it walked straight in on the next try."""
        rd = getattr(self, "_abil_read", None)
        if not (rd and rd[0] == "done"):
            return False
        now = now or time.time()
        poke = getattr(self, "_quest_poke", 0) or 0
        asked = getattr(self, "_flags_poke", 0) or 0
        return poke > rd[1] and asked > 0 and asked > poke - 60 and 2 < now - poke < 120

    def _quiet_for_abil(self, now, npcs_ok=False):
        """A dull moment to type 'abil': nothing to fight, nobody strange here, not hurt, not resting, not running.
        None = quiet, else why not (Dan: not straight after hanging up on PvP or getting in with low HP).
        npcs_ok: monsters standing here don't count (the quest NPC just talked to; nothing to fight — see
        flag_step_read_due)."""
        st = self.st
        if st.in_combat or st.pending or st.resting or not st.last_prompt or now - st.last_prompt > 3:
            return "busy"
        v = st.view
        if v and v.monsters and not npcs_ok:
            return "monsters here"
        party = {n.lower() for n in (st.party or {})} | {(self.cfg.my_name or "").lower()}
        if v and any((p or "").split()[0].lower() not in party for p in (v.players or []) if (p or "").split()):
            return "a stranger here"
        if st.max_hp and st.hp_pct() < 80:
            return "hurt"
        if self._search_due():
            return "searching first"                  # (12-12: a follower's search went out after the abil, one room on)
        try:
            if self.hurrying():
                return "hurrying"
        except Exception:
            pass
        return None

    def flag_name(self, a) -> str:
        w = self.s.world
        return self.st.abil_names.get(int(a)) or (getattr(w, "abil_names", {}) or {}).get(int(a)) or f"ability {a}"

    def _has_quest_flags(self) -> bool:
        """This character's abil showed at least one quest flag (so this board has them — Omni does)."""
        try:
            return any(self.is_quest_flag(k) for k in (self.cfg.known_abils or {}))
        except Exception:
            return True

    def is_quest_flag(self, a) -> bool:
        # 'granted' also holds things like ManaRegen(145): only quest flags — the ones exit gates check, or
        # named as quests (DaoLordQuest, GoodQuest…)
        w = self.s.world
        gates = getattr(w, "_gate_abils", None)
        if gates is None:
            gates = w._gate_abils = {int(m.group(1)) for r in w.rooms.values() for ex in r.exits.values()
                                     for m in w.ABIL_GATE_RE.finditer(ex.etype or "")}
        return int(a) in gates or "quest" in self.flag_name(a).lower()

    def flag_text(self, a, v) -> str:
        nm = self.flag_name(a)
        return (f"{nm} ({a})" if not nm.startswith("ability ") else nm) + f" = {v}"

    def _new_quest_flags(self, gained: dict, old: dict | None = None):
        """A quest flag appeared or changed: log it, and tell the party - their MudPilots say who went up (Dan,
        2026-11-09); a MegaMUD leader gets the old '{Quest flag: ...}' telepath."""
        gained = {a: v for a, v in gained.items() if self.is_quest_flag(a)}
        if not gained:
            return
        old = old or {}
        txt = ", ".join(self.flag_text(a, v) + (f" (was {old[a]})" if a in old else "") for a, v in gained.items())
        self.log(f"New quest flag: {txt}")
        try:
            told = self.s.partysync.tell_quest(gained)
        except Exception:
            told = set()
        leader = getattr(self.x, "_following", None)
        if leader and leader.lower() != (self.cfg.my_name or "").lower() and leader.lower() not in told:
            self.send(f"/{leader} {{Quest flag: {txt}}}"[:126])

    def _take_abil_answer(self, now) -> bool:
        """Take in the answer to an 'abil' we sent (4 s after it, once it's all in). Runs every tick, wherever you are:
        it used to wait for a room with no monsters and no items, so in Town Square (small sign, large sign) the answer
        was never saved - Evolution asked the Grey Lord 'box' (NeutralQuest 4 -> 5) and every Go to to Annora still
        planned with 4 (2026-11-05). True = just taken in."""
        st, cfg = self.st, self.cfg
        rd = getattr(self, "_abil_read", None)
        if not (rd and rd[0] == "sent" and now - rd[1] > 4):
            return False
        granted = {str(aid): v for (src, aid), (v, t) in st.abil_rows.items() if src == "granted" and t >= rd[1]}
        if (getattr(st, "abil_seen_at", 0) or 0) < rd[1]:
            self._abil_unanswered = getattr(self, "_abil_unanswered", 0) + 1
            if self._abil_unanswered == 2 and self.abil_off():
                self.log("This board doesn't answer 'abil' — not reading quest flags this session")
        if (getattr(st, "abil_seen_at", 0) or 0) >= rd[1]:
            # the board answered: a quest flag it didn't list isn't yours (any more). Grimor, 2026-12-02: an empty
            # GrantedAbilities was never taken in, so flags from the character the window opened as (Qzyphus) stayed
            # and Go to planned 'ask Jorah transport' (NeutralQuest 2+) — the game ignored it, over and over
            stale = [k for k, (v, t) in st.abil_rows.items() if k[0] == "granted" and t < rd[1]]
            for k in stale:
                st.abil_rows.pop(k, None)
            if stale:
                self.s.world.forget_routes()
            if not granted and cfg.known_abils:
                cfg.known_abils = {}
                self.s.on_settings_changed()
        if granted:
            old = dict(cfg.known_abils or {})
            cfg.known_abils = granted
            self.s.on_settings_changed()
            gained = {a: v for a, v in granted.items() if old and old.get(a) != v}
            if gained or not old:
                self.s.world.forget_routes()      # quest gates may have opened: plan afresh
            if gained:
                self._new_quest_flags(gained, {a: old[a] for a in gained if a in old})
            elif not getattr(self, "_flags_logged", False):
                self.log(f"Read your quest flags ({len(granted)}) — routing knows which quest gates you've opened")
            self._flags_logged = True
            try:
                self.s.partysync.quest_read(granted)   # a teammate who doesn't know ours yet gets them once
            except Exception:
                pass
        self._abil_read = ("done", now)
        return True

    def abil_off(self) -> bool:
        """'abil' sent twice and never answered this session: a board without it (stock MajorMUD says 'Your command
        had no effect.'). Every say/ask/give/push… and every half hour sent it again (stock_boards 2026-12-06)."""
        # (hunt 12-06 stock_sim: or two 'abil's of any kind - a bless's 'abil 145' check - answered 'no effect')
        return (getattr(self, "_abil_unanswered", 0) >= 2 or getattr(self, "_abil_noeffect", 0) >= 2) and \
            not getattr(self.st, "abil_seen_at", 0)

    def _read_quest_flags(self) -> bool:
        """pMUD: read your whole ability table once a session (quest flags among it) so routing knows which
        quest gates are open before it plans — and keep it for next time."""
        now = time.time()
        if self._take_abil_answer(now):
            return False
        if self.abil_off():
            return False
        rd = getattr(self, "_abil_read", None)
        if rd and rd[0] == "done" and not getattr(self.s.world, "paradigm", True) and getattr(self.st, "abil_seen_at", 0) \
                and not self._has_quest_flags():
            return False                              # (stock board: one answer a session is plenty — no quest flags)
            # (12-12, Dan on Omni: "all the boys are on the same quest flag" — but Omni does have quest flags
            #  (PhoenixQuest 133): the members never read theirs again, answered @flags with PhoenixQuest 1 / 2 from
            #  hours before, and the leader's Go to Morukai was refused. Only a board whose abil shows none is skipped)
        step = self.flag_step_read_due(now)
        if rd and rd[0] == "done":
            # read again a few seconds after a quest-style command (say / ask / give / push…), or every half hour:
            # that's how a new quest flag gets noticed
            # (Dan, 12-11: "still way too much abil spam, lets dial that back quite a bit" — 11 in 3 hours, from a
            #  30-minute timer, a 30 s 'quest watch' on every follower after any say/give, and every quest-style
            #  command. Now: once on entering the realm; then only when asked — a party member's @flags (at most
            #  every FLAGS_ASK_GAP) or a quest-style command of yours (at most every QUEST_POKE_GAP))
            poke = getattr(self, "_quest_poke", 0)
            asked = getattr(self, "_flags_poke", 0)
            if not (step or (asked > rd[1] and now - asked > 4 and now - rd[1] > self.FLAGS_ASK_GAP) or
                    (poke > rd[1] and now - poke > 4 and now - rd[1] > self.QUEST_POKE_GAP)):
                return False
            rd = None
        if rd:
            return False
        first = not getattr(self, "_abil_read", None)
        inside = now - max(self.s._connected_at, getattr(self.s, "_entered_at", 0) or 0)
        if first and inside < self.LOGIN_QUIET:
            return False                              # just in (a hang-up, a relog): not straight away
        why = self._quiet_for_abil(now, npcs_ok=step)
        if why:
            if first and inside > self.LOGIN_LATE and not getattr(self, "_abil_late_said", 0):
                self._abil_late_said = now
                self.log(f"Quest flags: waiting for a quiet moment to read them ({why})")
            return False
        if not self.ready("abil_all", 30):
            return False
        self._abil_read = ("sent", now)
        self.send("abil")
        return True

    MYSTIC_MELEE = "pu {target}"

    def mystic_melee_hint(self):
        """Said once a session: a Mystic still on the default melee command.

        'pu' costs no kai and hits far harder than the realm's own swing, and with a plain attack
        set, the command that should go out when a backstab lands is skipped as pointless (see
        _opening_attack). Mystic only — the other classes' best commands are not guessed at here.

        This only says so. Changing the setting is the owner's to do."""
        if getattr(self, "_myst_hint_said", False):
            return
        cfg, st = self.cfg, self.st
        cls = str(getattr(st, "char_class", "") or getattr(cfg, "char_class", "") or "").lower()
        if cls != "mystic":
            return
        cur = (getattr(cfg, "attack_cmd", "") or "").strip()
        if not cur or not self.PLAIN_ATTACK_RE.match(cur + " "):
            return                        # already set to something of their own choosing
        self._myst_hint_said = True
        self.log(f"This character is a Mystic and the melee attack command is still '{cur}'. "
                 f"A Mystic's punch ('{self.MYSTIC_MELEE}') costs no kai and hits far harder — and "
                 "while a plain attack is set, the command that should go out when a backstab lands "
                 "is skipped. Settings \u2192 Combat \u2192 Melee attack command.")

    def spell_list_cmd(self) -> str:
        """'spells', or 'pow' for a Kai class (Dan, 12-13: "mystics have to list spells by typing pow") — known from
        KAI= in the prompt, the class, or the game refusing 'spells'."""
        from .gamestate import KAI_CLASSES
        st = self.st
        cls = str(getattr(st, "char_class", "") or getattr(self.cfg, "char_class", "") or "").lower()
        if getattr(st, "must_list_powers", False) or getattr(st, "_ma_kind", None) == "KAI" or cls in KAI_CLASSES:
            return "pow"
        return "spells"

    def maybe_read_spells(self):
        """Ask the game for the spell list once per session (and after a level-up)."""
        st = self.st
        if getattr(st, "must_list_powers", False) and not getattr(self, "_pow_sent", False):
            self._pow_sent = True                    # 'spells' was refused: ask again the Kai way ('pow'), once
            self._spells_asked = False
        if self._spells_asked or not st.last_prompt or st.in_combat or st.pending:
            return False
        if time.time() - st.last_prompt > 3:
            return False
        self._spells_asked = True
        self._spells_asked_at = time.time()
        if not (st.char_class or self.cfg.char_class) or not st.level or getattr(self, "_want_stat", False):
            self._want_stat = False
            self.send("stat")
        self.send(self.spell_list_cmd())
        return True

    def _attack_no_effect(self):
        """Dan, 12-16 (Omni, a dark cavern): 'bash angry dark priest' → "Your command had no effect." again and again,
        every few seconds for minutes. In the dark the room never shows, so the priest that had walked in (or hit
        us) stayed on the list after it had gone. Our own attack answered 'no effect' = it isn't here: off the list.
        One that walks in or attacks again goes straight back on (gamestate._monster_walked_in / _unseen_monster)."""
        ac = getattr(self, "_attack_cmd", None)
        lc = getattr(self, "_last_cmd", None)
        st = self.st
        if not ac or time.time() - float(ac[1] or 0) > 4 or not lc or lc[0] != ac[0]:
            return
        v = st.view
        if v is None or not v.monsters:
            return
        words = str(ac[0]).strip().lower().split()
        if len(words) < 2:
            return                                   # no target named ('a' with the game's own pick): can't tell
        tgt = " ".join(words[1:])
        keep = [(sh, r) for sh, r in v.monsters if self.target_word((sh, r)).lower() != tgt and sh.lower() != tgt]
        if len(keep) == len(v.monsters):
            return
        v.monsters = keep
        st.view_seq += 1
        self._attack_cmd = None
        self.log(f"'{ac[0]}': the game says 'Your command had no effect' — it isn't here; off the room's list")

    @staticmethod
    def target_word(mob) -> str:
        """The whole name as the room shows it: 'smash large stitched zombie', never 'smash zombie' - the last word
        alone hit whichever zombie the game found first (Dan, 2026-11-21: "it should use the entire text ... there's
        a handful of areas that'll bite us"). A counted entry ('2 stitched zombies') goes by the monster's own name."""
        shown, rec = mob
        s = re.sub(r"^(?:a|an|the|some)\s+", "", (shown or "").strip(), flags=re.I)
        if not s or re.match(r"^\d+\s", s):
            s = rec["name"] if rec else re.sub(r"^\d+\s+", "", s)
        return s.strip()

    def flee(self, onward=False, retry=False, count=True, mark=True):
        """Run. Only ever through an exit the room actually shows right now — a wrong guess
        ("There is no exit in that direction!") costs a round while you're being hit. count=False: not a run from
        something too strong (backing off to rest for mana) — not counted by _note_run."""
        st, cfg = self.st, self.cfg
        if not onward and not retry:
            if count:
                # (12-14 report: "it is saying @panic! when mana is below" — the out-of-mana back-off (count=False) is
                #  a walk to the next room to rest, not a run from danger: no @panic, the party just follows)
                self.x.on_flee()
            self._flee_tried = set()
            if count:
                try:
                    self.s.stats.runs += 1               # Session stats → Had to run
                except Exception:
                    pass
        tried = getattr(self, "_flee_tried", set())
        here = st.room
        last = st.history[-2] if len(st.history) >= 2 else None
        room = self.s.world.room(here) if here else None
        shown = set(st.view.exits) if st.view and st.view.exits else None
        # (bug hunt 12-20, danger_flee: a closed door is no way out — running into it costs a round, and every new run
        #  went 'back the way we came' through the same shut door again)
        closed = set(getattr(st.view, "closed", None) or ()) if st.view else set()
        def ok(d):
            return d not in tried and (shown is None or d in shown)
        dirs = []
        # (the room we came from is the one we just ran out of, a minute ago: not straight back into it — m1018 #2, 12
        #  runs between two rooms, then a hang-up at 22/130 HP)
        rf_ = getattr(self, "_run_from", None)
        fled_from = bool(last and rf_ == last and time.time() - getattr(self, "_flee_at", 0) < 60)
        if room and last and cfg.go_back_if_running and not onward and not fled_from:
            dirs = [d for d, ex in room.exits.items() if ex.to == last and ex.visible and ok(d) and d not in closed]
        if not dirs and shown:
            dirs = [d for d in sorted(shown, key=lambda d: DIRS.index(d) if d in DIRS else 99) if ok(d)]
            if (onward or fled_from) and room and last:    # keep going away, not back into the fight
                away = [d for d in dirs if not (d in room.exits and room.exits[d].to == last)]
                dirs = away or dirs
            if room and rf_ and time.time() - getattr(self, "_flee_at", 0) < 60:
                # (nor back into the room the first run left, a few runs on — fight3 #3)
                away = [d for d in dirs if not (d in room.exits and room.exits[d].to == rf_)]
                dirs = away or dirs
            # plain exits first: a closed door or a trap is a bad way out
            if room:
                dirs.sort(key=lambda d: 0 if (d in room.exits and room.exits[d].kind == "normal") else 1)
            dirs.sort(key=lambda d: d in closed)
        if not dirs and shown is None and room:
            dirs = [d for d, ex in room.exits.items() if ex.kind == "normal" and ok(d)]
        if dirs:
            if cfg.break_before_running and st.in_combat and cfg.break_cmd and not onward and not retry:
                self.send(cfg.break_cmd)
            self.status = f"Running {DIR_WORDS.get(dirs[0], dirs[0])} (HP {st.hp}/{st.max_hp})"
            self.log(self.status)
            self._fled = True
            self._flee_dir, self._flee_at = dirs[0], time.time()
            tried.add(dirs[0])
            self._flee_tried = tried
            if not onward and not retry:
                self._run_left = max(int(cfg.run_distance or 1), 1) - 1
                self._run_from = here
                if count and mark:
                    self._note_run(here)
            self.send(dirs[0].lower())                  # n / se / u … like MegaMUD
        else:
            self._run_left = 0
            self.status = "Low HP — no exit to run to"
            self.log("Can't run: no usable exit here")

    FLEE_BLOCKED_RE = re.compile(r"(?:door|gate) is (?:closed|locked)|closed door in that direction|"
                                 r"blocks your (?:way|path)|path is blocked|portal is (?:closed|shut)", re.I)

    def flee_failed(self):
        """'There is no exit in that direction!' (or a shut door / something in the way) right after running: try
        the next exit at once."""
        if getattr(self, "_flee_dir", None) and time.time() - getattr(self, "_flee_at", 0) < 4:
            self._flee_dir = None
            self.log("That way out didn't work — trying another exit")
            self.flee(retry=True)

    RUN_WINDOW = 600            # two runs from the same monster in the same room this close together…
    TOO_STRONG_SECS = 1800      # …and it's too strong for you for this long

    def _note_run(self, room):
        """0.8.223 (Dan, fight3 #2): ran from the same monster in the same room twice in 10 minutes — it's too strong
        for you. For 30 minutes the room is kept out of routes (world.user_avoid) and the monster isn't attacked
        unless it starts it, instead of run, rest, walk straight back in, run (the dockhands, the Chrono Lord)."""
        st, now = self.st, time.time()
        recs = [rec for _s, rec in ((st.view.monsters if st.view else None) or []) if rec]
        if not room or not recs:
            return
        try:
            worst = max(recs, key=self.s.danger.mob_dpr)
        except Exception:
            worst = recs[0]
        name = worst.get("name") or "monster"
        runs = {k: v for k, v in (getattr(self, "_runs", None) or {}).items() if now - v[-1] < self.RUN_WINDOW}
        key = (tuple(room), name.lower())
        runs[key] = [t for t in runs.get(key, []) if now - t < self.RUN_WINDOW] + [now]
        self._runs = runs
        if len(runs[key]) < 2:
            return
        runs.pop(key, None)
        ts = self.__dict__.setdefault("_too_strong", {})
        ts[tuple(room)] = (now + self.TOO_STRONG_SECS, name)
        w = self.s.world
        w.user_avoid = frozenset(getattr(w, "user_avoid", None) or ()) | {tuple(room)}
        r = w.room(room)
        self.log(f"Ran from the {name} at {r.name + ' ' if r else ''}{room[0]}/{room[1]} twice — too strong for you: "
                 f"going round that room and leaving the {name} alone for 30 minutes")

    def too_strong_rooms(self) -> frozenset:
        """Rooms you ran from the same monster twice in (see _note_run), for the next 30 minutes."""
        d = getattr(self, "_too_strong", None)
        if not d:
            return frozenset()
        now = time.time()
        for k in [k for k, v in d.items() if v[0] <= now]:
            del d[k]
        return frozenset(d)

    def too_strong_note(self, rooms=None) -> str:
        """'the dockhand at 14/3799 (too strong for you for 25 more minutes)' for the rooms given (all of them by
        default), or ''."""
        d = getattr(self, "_too_strong", None) or {}
        ks = [k for k in (rooms if rooms is not None else self.too_strong_rooms()) if k in d]
        if not ks:
            return ""
        now = time.time()
        return ", ".join(f"the {d[k][1]} at {k[0]}/{k[1]}" for k in ks[:3]) + \
            f" (ran from it twice — too strong for you for {max(1, round((max(d[k][0] for k in ks) - now) / 60))} " \
            f"more minutes)"

    def _stale_combat(self, now):
        """0.8.223 (m1018 #2b): our move landed in another room with monsters in it and 'in combat' is still on from
        the room we left: if none of them has hit us in 6 s and we haven't started a fight here, it's over."""
        st = self.st
        mv = getattr(st, "moved_at", None)
        if not st.in_combat or not mv or mv[0] != st.room or now - mv[1] < 6:
            return
        if getattr(st, "combat_on_at", 0) >= mv[1] or getattr(self, "_attacked_at", 0) >= mv[1]:
            return
        if any(t >= mv[1] for t in (getattr(self, "_aggro", None) or {}).values()):
            return                                   # (one swung at us here, even if it missed)
        st.in_combat = False
        self.log("Moved away from the fight and nothing here has hit us — not in combat any more")

    def _too_strong_mob(self, rec) -> bool:
        nm = ((rec or {}).get("name") or "").lower()
        d = getattr(self, "_too_strong", None)
        if not nm or not d:
            return False
        now = time.time()
        return any(v[0] > now and v[1].lower() == nm for v in d.values())

    # ---------------------------------------------------------- bless / buffs
    # Buff rule (settings.buffs entries):
    #   name      label shown in the UI                     e.g. "Nightmare tap"
    #   cast      command to send                           e.g. "ntap"
    #   ability   ability name as your board prints it      e.g. "Spellcasting" (blank = timer only)
    #   op, value keep ability  >= value  (or <=)           e.g. ">=", 100
    #   every     recast every N seconds (timer rules)      e.g. 300
    #   off_msg   text that means it wore off (optional)    e.g. "nightmare fades"
    #   in_combat allow casting during combat
    #   enabled
    def _check_key(self, b):
        cmd = (b.get("check_cmd") or "").strip()
        return ("probe:" + cmd.lower()) if cmd else "general"

    def _checked_at(self, b):
        k = self._check_key(b)
        return self._abil_checked_at if k == "general" else self._rule_checked.get(k, 0)

    def buff_status(self, b) -> tuple:
        """(needs_cast, description)"""
        st = self.st
        now = time.time()
        key = b.get("cast", "")
        op, want = b.get("op", ">="), int(b.get("value", 0) or 0)

        def judge(val, note=""):
            ok = val >= want if op == ">=" else val <= want
            return (not ok), f"{val:+d}{note} (want {op} {want:+d})"

        if self._buff_off.get(key):
            return True, "wore off"
        ab = str(b.get("ability") or "").strip()
        if ab and (b.get("source") or "spells") == "spells" and self.fluxroll.applies(b):
            return self.fluxroll.status(b, want, op, now)   # stock: no Spell effects row — read the mana tick
        if ab:
            src = b.get("source") or "spells"
            checked = self._checked_at(b)
            if st.abil_id(ab) is not None or ab.isdigit():
                v = st.abil_value(ab, src, since=checked)
                if v is not None:
                    return judge(v[0])
                if not checked:
                    return False, "waiting for first check"
                if getattr(st, "abil_seen_at", 0) < checked:
                    # the board hasn't answered this check yet (lag, or the reply got lost in spam):
                    # that's "don't know", not "not active" — never recast flux on a missing reply
                    return False, "checking…" if now - checked < 8 else "waiting for an abil reply"
                if now - checked < 1.5:
                    return False, "checking…"
                return judge(0, f" — no {src} line")      # the table came back without it = not active
            v = st.ability(ab)                              # generic "Name: +100" style boards
            if v is not None and v[1] >= checked:
                return judge(v[0])
            return (False, "checking…") if now - checked < 3 else (bool(checked), "not showing")
        if (b.get("check_cmd") or "").strip():           # number-only probe (other boards)
            pk = self._check_key(b)
            v = st.abilities.get(pk)
            checked = self._rule_checked.get(pk, 0)
            if v is None or v[1] < checked:
                return False, "checking…" if now - checked < 4 else "no reading yet"
            return judge(v[0])
        every = int(b.get("every") or 0)
        if not every and self.learned_duration(b):
            every = max(10, self.learned_duration(b) - self.bless_margin(b))   # from 'st'
        if not every and not ab and not (b.get("check_cmd") or "").strip():
            every = self.auto_recast(b) or 0
        if every:
            last = self._buff_cast.get(key, 0)
            left = int(every - (now - last))
            if 0 < left <= self.prep_margin() and now - last > every * 0.5:
                return True, "topping up before the boss"
            return left <= 0, ("due" if left <= 0 else f"recast in {left}s")
        # MME doesn't know this one's duration: cast it, then recast when the wear-off message shows
        # (learned the first time) — and every 5 minutes as a fallback
        last = self._buff_cast.get(key, 0)
        if not last or now - last > 300:
            return True, "not cast yet" if not last else "5 min since last cast"
        return False, "until it wears off"

    def spell_for_cast(self, cast: str):
        """The MME spell a cast command uses: 'bles', 'cast bles', 'c prot {name}' → that spell."""
        words = [w for w in (cast or "").replace("{name}", "").split() if w.lower() not in ("cast", "c")]
        if words and words[0].lower() == "use" and len(words) > 1:
            # an item's spell ("use crozier" → emerald-tipped crozier → divine intervention, 8 min)
            q = " ".join(words[1:]).lower()
            # the item you carry wins, then an exact name: 'use warhammer' matched the jewel-encrusted warhammer
            # (random dmg, no duration) before Grimor's black warhammer, so its weapon bless never learned its
            # 3-minute length and went by the 5-minute fallback (report 12-13)
            from . import itemspells
            have = {n.lower() for n in itemspells._carried(getattr(self.st, "carrying", "") or "")}
            hits = []
            for g in (getattr(self.s.world, "gear", {}) or {}).values():
                nm = (g.get("name") or "").lower()
                if q in nm and 43 in (g.get("abils") or {}):
                    sp = self.s.world.spells.get(int(g["abils"][43]))
                    if sp:
                        hits.append((nm not in have, nm != q, len(hits), sp))
            return min(hits, key=lambda h: h[:3])[3] if hits else None
        for w in words[:2]:
            sp = self.s.spellbook.find(w)
            if sp:
                return sp
        return None

    ST_TIMER_RE = re.compile(r"^(.+?[!.])\s+\((\d+)s\)$")

    def learned_duration(self, b) -> int | None:
        """How long this bless really lasts at your level, as 'st' showed right after a cast (None until seen;
        a level-up makes it relearn, since some blesses get longer)."""
        lvl = self.bless_level()
        return int(b["secs"]) if b.get("secs") and b.get("secs_level") == lvl else None

    def bless_level(self) -> int:
        """The level bless lengths go by: the game's own over the Settings one, which goes stale (bug hunt
        2026-11-30: party Miserable's setting said 46 at level 55 — bladed sphere went by its level-46 length and
        was recast with ~44 s of 180 left, PVE's manashield with ~40 s of 204)."""
        return self.st.level or self.cfg.char_level or 0

    def _st_stale(self, key) -> bool:
        """live_1201 (Miserable PVE, 2026-11-30 15:10:41): 'st' went out, then 'mans' was cast before the answer came
        back. The answer's '(12s)' was the OLD manashield's time left, taken as the new one's: "Learned mans lasts 12s",
        the recast lined up to it and a second mans went 9 s later (~50 a day across the blesses). A bless cast after
        the 'st' we sent isn't in that answer."""
        tx = getattr(self, "_st_tx_at", 0)
        if tx and time.time() - tx < 10 and self._buff_cast.get(key, 0) > tx:
            return True
        # (Grimor, 2026-12-04: "prev double casting after success") a cast that failed ("You attempt to cast
        # protection from evil, but fail.") left the OLD prev's '(6s)' in the next 'st' — read as a fresh cast:
        # "Learned prev lasts 6s", so the real recast was followed by another one 6 s later.
        return getattr(self, "_buff_failed", {}).get(key, 0) >= self._buff_cast.get(key, 0) > 0

    def _st_line(self, text):
        """'st' output (time-left lines like 'You feel protected! (216s)'): learn each bless's full duration at
        this level from a reading taken just after casting it. (extras._sync_bless lines up the recast.)"""
        now = time.time()
        t = text.strip()
        if re.match(r"^Name:\s+\S.*Lives/CP", t):
            self._st_judge()
            self._st_read, self._st_timer_lines = now, 0
            # the latest bless cast before this reading — a recast after it mustn't hide that this reading
            # came after a cast (0.8.201, bug hunt: stock bless recast loop)
            self._st_cast_before = max(self._buff_cast.values(), default=0)
            return
        m = self.ST_TIMER_RE.match(t)
        if not m or now - getattr(self, "_st_read", 0) > 3:
            return
        self._st_timer_lines = getattr(self, "_st_timer_lines", 0) + 1
        self._st_no_timers = 0                       # this board shows bless time-left (Paradigm)
        msg, secs = m.group(1).strip().lower(), int(m.group(2))
        lvl = self.bless_level()
        if not any((b.get("on_msg") or "").strip().lower() == msg for b in self.cfg.buffs or []):
            self._st_learn_on(m.group(1).strip(), secs, now, lvl)
        for b in self.cfg.buffs or []:
            if (b.get("on_msg") or "").strip().lower() != msg:
                continue
            cast_at = self._buff_cast.get(b.get("cast", ""), 0)
            if cast_at and now - cast_at < 30 and not self._st_stale(b.get("cast", "")):
                # fresh cast: this is (nearly) its full length
                full = secs + int(now - cast_at)
                if b.get("secs_level") != lvl or abs(int(b.get("secs") or 0) - full) > 5:
                    self.log(f"Learned {b.get('name') or b.get('cast')} lasts {full}s at level {lvl} (st)")
                b["secs"], b["secs_level"] = full, lvl

    def _st_learn_on(self, line, secs, now, lvl):
        """A time-left line no bless owns yet, read just after casting one that has no start line: Paradigm prints no
        'You cast…' before some (bladed sphere, manashield), so the start line was never learned and 'st' never lined
        their recast up. Taken when exactly one such bless was cast in the last 30 s and the line's full length is that
        spell's (bug hunt 2026-11-30)."""
        from .spells import spell_duration
        if not re.search(r"\byour?\b", line, re.I):      # 'Your weapon is blessed!' too (report 12-13)
            return
        cands = []
        for b in self.cfg.buffs or []:
            if (b.get("on_msg") or "").strip() or str(b.get("ability") or "").strip() or \
                    (b.get("check_cmd") or "").strip():
                continue
            cast_at = self._buff_cast.get(b.get("cast", ""), 0)
            if not cast_at or not 0 <= now - cast_at < 30 or self._st_stale(b.get("cast", "")):
                continue
            dur = spell_duration(self.spell_for_cast(b.get("cast") or ""), lvl)
            if dur and abs(secs + (now - cast_at) - dur) <= max(10, dur * 0.1):
                cands.append(b)
        if len(cands) == 1:
            b = cands[0]
            b["on_msg"], b["on_msg_learned"] = line, True
            b.pop("_on_candidate", None)
            self.log(f"Learned how '{b.get('name') or b.get('cast')}' starts: \"{line}\" (st)")

    def _st_judge(self):
        """A finished 'st' reading with no time-left lines although a bless was cast shortly before: most boards'
        'st' doesn't show bless timers (stock MajorMUD). Twice in a row and we stop asking for them."""
        read = getattr(self, "_st_read", 0)
        if not read or getattr(self, "_st_judged", 0) == read or time.time() - read < 3:
            return
        self._st_judged = read
        if getattr(self, "_st_timer_lines", 0):
            return
        recent = any(0 < read - t < 120 for t in self._buff_cast.values()) or \
            0 < read - getattr(self, "_st_cast_before", 0) < 120
        if recent:
            self._st_no_timers = getattr(self, "_st_no_timers", 0) + 1
            if self._st_no_timers == 2:
                self.log("This board's 'st' doesn't show bless time left — going by spell durations instead")

    def _st_due(self, buffs) -> bool:
        """Time to read 'st' for bless timers: a few seconds after casting one, else every 3 minutes — only on a
        board whose 'st' shows them (Paradigm); elsewhere blesses go by MME durations and wear-off messages."""
        if not any((b.get("on_msg") or "").strip() for b in buffs):
            return False
        self._st_judge()
        if getattr(self, "_st_no_timers", 0) >= 2:
            return False
        now = time.time()
        read = getattr(self, "_st_read", 0)
        last_cast = max((self._buff_cast.get(b.get("cast", ""), 0) for b in buffs), default=0)
        fresh_cast = last_cast > read and now - last_cast > 2.5
        if now - getattr(self, "_dig_at", 0) < 15 and now - read < 900:
            return False      # (HUNT_exp 6: digging — an 'st' between digs held the room look when the pit monsters came)
        return (fresh_cast or now - read > 180) and self.ready("st_timers", 15)

    def _item_bless_waiting(self, b) -> bool:
        """'use crozier' and the pack isn't read yet (just logged in): wait for it rather than guess — straight after
        PVEREV's 0.8.187 restart it cast blind, 'eq emerald-tipped crozier' with the golden chalice still on."""
        if (self.st.carrying or "").strip():
            return False
        m = re.match(r"^\s*use\s+(.+?)\s*$", b.get("cast") or "", re.I)
        if not m:
            return False
        from . import itemspells
        word = m.group(1).lower()
        return any(word in (g.get("name") or "").lower()
                   for items in itemspells.table(self.s.world).values() for g in items)

    def _item_bless_cmds(self, b):
        """'use crozier' on a bless whose item casts a spell (an unlimited-use item MME knows): ['#etc'], which goes
        out as itemspells.expand's swap — remove the off-hand item for a two-hander, equip, use, put things back.
        None when it isn't such an item or it isn't in your pack (the plain equip/cast path then)."""
        m = re.match(r"^\s*use\s+(.+?)\s*$", b.get("cast") or "", re.I)
        if not m:
            return None
        from . import itemspells
        word = m.group(1).lower()
        carrying = self.st.carrying or ""
        have = {n.lower() for n in itemspells._carried(carrying)}
        for al, items in itemspells.table(self.s.world).items():
            for g in items:
                name = (g.get("name") or "").lower()
                if word in name and name in have:
                    # one '#etc': Session.send expands it into the swap (sending the expanded commands here as well
                    # would do the swap twice — its 'use …' gets expanded again while the crozier isn't on yet)
                    return [al] if itemspells.expand(self.s.world, al, carrying) else None
        return None

    def _not_my_spell(self, b) -> bool:
        """The bless rule casts a spell the game's 'spells' list (read this session) doesn't have — a mage's 'flux' on
        a druid (2026-11-29 spam hunt). Items ('use …', '#…', an equip command) and plain commands that aren't a
        spell's short name are never caught; nothing is caught until the list has been read."""
        known = {str(x).lower() for x in (getattr(self.st, "known_spells", None) or [])}
        known.discard("")
        if not known or (b.get("equip_cmd") or "").strip():
            return False
        w = [x for x in (b.get("cast") or "").replace("{name}", "").split()]
        if not w or w[0].startswith(("#", "@", ".", "/")) or w[0].lower() == "use":
            return False
        cast = w[0].lower() in ("cast", "c")
        if cast and len(w) < 2:
            return False
        word = w[1].lower() if cast else w[0].lower()
        sp = self.s.spellbook.find(word)
        short = ((sp or {}).get("Short") or "").lower()
        if not short or (not cast and short != word):
            return False                           # not a spell we can name: some other command — let the game say
        return word not in known and short not in known

    def bless_msgs_tick(self):
        """Now and then: bless start / end lines from the Messages file (extras.fix_bless_messages)."""
        if self.ready("bless_msgs", 600):
            try:
                self.x.fix_bless_messages()
            except Exception as ex:
                self.log(f"Bless messages: couldn't check them ({ex})")

    def auto_recast(self, b) -> int | None:
        """Default recast time for a timer bless: the spell's duration (MME) minus the margin."""
        from .spells import default_recast
        sp = self.spell_for_cast(b.get("cast") or "")
        return default_recast(sp, self.bless_level(), self.bless_margin(b))

    def bless_margin(self, b) -> int:
        """How long before a bless runs out to recast it: the margin setting — and for one that gives AC or DR,
        at least 5% of its duration (Dan: an AC bless lapsing is a big difference in the damage you take)."""
        base = int(self.cfg.bless_margin_secs or 15)
        sp = self.spell_for_cast(b.get("cast") or "")
        ids = {int(a[0]) for a in ((sp or {}).get("abils") or []) if len(a) >= 2 and a[0] is not None}
        if not ids & {2, 7}:                       # MME ability 2 = AC, 7 = DR
            return base
        from .spells import spell_duration
        dur = self.learned_duration(b) or spell_duration(sp, self.bless_level()) or 0
        return max(base, int(dur * 0.05))

    PRELUDE_RE = re.compile(r"makes a quick grasping gesture|speaks a vile word|begins to chant|raises (?:its|his|her) "
                            r"(?:arms|hands)|eyes begin to glow|gathers? (?:its|dark) power", re.I)

    def _step_in_flight(self) -> bool:
        """A step has gone out and its room isn't in yet: what's there is unknown, so no bless now (12-13 report: 'nw'
        then 'grze' before the room showed — a dark cultist was there, and the sneak was gone)."""
        st, cfg = self.st, self.cfg
        if not (cfg.auto_sneak or cfg.sneak_by or cfg.bs_attacks):
            return False                # (not a sneaker: a bless between steps costs nothing — 12-08 test)
        ms = getattr(st, "move_sent_at", 0)
        return bool(ms and time.time() - ms < 4 and (not st.view or ms > (st.view.t or 0)) and
                    any(e[0] == "move" for e in (st.pending or [])))

    def _bless_keeps_sneak(self) -> bool:
        """Dan, 12-08: casting a bless breaks a sneak, and the game won't let you sneak again with a monster in the
        room — so while sneaking, no blesses in a room with monsters (sneaking past them). They go up in the next
        clear room, and the walker sneaks again before the step after."""
        st = self.st
        if not st.sneaking or st.in_combat:
            return False
        if st.view and st.view.monsters:
            return True
        if st.max_hp and st.hp_pct() >= 50:
            # (Dan, 12-12: "blessing does break sneak, as does swapping gear… only do that when a monster dies, before
            #  trying to sneak and exit the room" — while sneaking, none at all: after a kill the fight has ended the
            #  sneak anyway, the room's clear, and blesses go before the walker's next 'sn')
            return True
        # a step's gone out and its room isn't in yet: what's there is unknown (12-08 report: 'nw', "Sneaking...",
        # then 'dfav' before the room came in — a hill giant shaman and a war dog, and the sneak was gone)
        ms = getattr(st, "move_sent_at", 0)
        return bool(ms and time.time() - ms < 5 and (not st.view or ms > (st.view.t or 0)) and
                    any(e[0] == "move" for e in st.pending))

    def buffs_tick(self, mobs, in_range) -> bool:
        st, cfg = self.st, self.cfg
        if self.hurrying() and not getattr(self.x, "_following", None):
            return False                 # timed pyramid, leading: no bless, abil or st upkeep — every second counts
            #                              (followers keep blessing: they don't set the pace — Dan, 2026-11-04)
        if time.time() - getattr(self, "_prelude_at", 0) < 2.5:
            return False                 # a monster is winding up a spell (hold/stun?): keep the round free
        buffs = [b for b in (cfg.buffs or []) if b.get("enabled", True) and b.get("cast")]
        if not buffs:
            return False
        now = time.time()
        # per-rule checks like "abil 145" (one at a time, never mid-fight)
        no_abil = self.abil_off()                   # (a board with no 'abil': every 60 s for nothing - stock_sim 12-06)
        if not st.in_combat and not st.abil_probe:
            for b in buffs:
                cmd = (b.get("check_cmd") or "").strip()
                if not cmd or (no_abil and re.match(r"^abil\b", cmd, re.I)):
                    continue
                pk = self._check_key(b)
                every = max(8, int(b.get("check_secs") or cfg.abil_check_secs))
                if now - self._rule_checked.get(pk, 0) >= every:
                    self._rule_checked[pk] = now
                    if not str(b.get("ability") or "").strip():
                        nums = {int(n) for n in re.findall(r"\d+", cmd)}
                        st.abil_probe = (pk, now + 3, nums, cmd)
                    self.send(cmd)
                    return True
        # bless timers from 'st' (Paradigm): costs no round, so fine mid-fight too
        if cfg.bless_st_timers and not st.resting and self._st_due(buffs):
            self.send("st")
            return True
        # periodic ability check (never interrupts a fight)
        if cfg.abil_check_cmd and not (no_abil and re.match(r"^\s*abil\b", cfg.abil_check_cmd, re.I)) and \
                any(b.get("ability") and not (b.get("check_cmd") or "").strip()
                                      for b in buffs) and not st.in_combat and not st.abil_probe:
            if now - self._abil_checked_at >= max(10, cfg.abil_check_secs):
                self._abil_checked_at = now
                st.abil_capture_until = now + 3
                self.send(cfg.abil_check_cmd)
                return True
        # mid-fight: only just after a round has gone off, so the attack is armed again before the next one
        # and no round is lost (casting a bless takes you out of combat)
        window_ok = not st.in_combat or self.just_after_round()
        if self._bless_keeps_sneak() or self._step_in_flight():
            return False
        if self._bs_pending() and not (st.max_hp and st.hp_pct() < 50):
            return False        # (send() would hold it — and a held bless noted as cast taught "dfav lasts 11s": 12-13)
        for b in buffs:
            if st.in_combat and not (cfg.bless_in_combat or b.get("in_combat")):
                continue
            if st.resting and not st.in_combat and not (cfg.bless_while_resting or b.get("while_resting")):
                continue
            prio = bool(b.get("priority") or b.get("in_combat"))
            if mobs and in_range and cfg.auto_combat and not prio and not (st.in_combat and cfg.bless_in_combat):
                continue          # fight first; Priority blesses go up even with monsters here (MegaMUD)
            if st.in_combat and not window_ok:
                continue          # wait for the start of the next round
            need, why = self.buff_status(b)
            key = b["cast"]
            if not need:
                if not why.startswith(("checking", "waiting")):
                    self._rerolls.pop(key, None)       # target met — reset the reroll counter
                continue
            if now - self._buff_cast.get(key, 0) < 4:
                continue  # just cast it; give the re-check time to come back
            nx = getattr(self, "_buff_noeffect", {}).get(key)
            if nx and nx[0] >= 3 and now - nx[1] < (nx[2] if len(nx) > 2 else 600):
                self.buff_note[key] = "skipped — the game says 'Your command had no effect' (not a spell you have?)"
                continue
            if self._not_my_spell(b):
                # 2026-11-29 spam hunt: Revolution (druid) still sent 'flux' (a mage spell) ~6 times an hour — the
                # game's spell list says he hasn't got it, so don't send it at all
                self.buff_note[key] = "not a spell this character has"
                said = self.__dict__.setdefault("_not_mine_said", set())
                if key not in said:
                    said.add(key)
                    self.log(f"'{key}' isn't in this character's spell list — skipping it (Settings → Bless / "
                             "abilities)")
                continue
            if self._item_bless_waiting(b):
                continue  # an item's spell: wait until the pack has been read, so the swap is known
            if not self.slot_free():
                return False      # a spell already went out this round (or the game just said so)
            # guardrails so chasing a good roll can't drain you dry
            # (a rule's own floor wins; else Settings → Bless 'Don't bless below MA %' — report 12-13 asked for one)
            floor = b.get("min_mana_pct")
            floor = int((floor if floor is not None else getattr(self.cfg, "bless_min_mana_pct", 25)) or 0)
            if st.max_ma and floor and st.ma_pct() < floor:
                self.buff_note[key] = f"holding — mana below {floor}%"
                continue
            sp_ = self.spell_for_cast(key) if st.max_ma and not re.match(r"\s*use\s", key, re.I) else None
            if sp_ and int(sp_.get("ManaCost") or 0) > st.ma:
                # it would only get "You do not have enough mana" (0.8.201, bug hunt)
                self.buff_note[key] = f"holding — not enough mana ({sp_.get('ManaCost')} needed)"
                continue
            tries = self._rerolls.get(key, 0)
            cap = int(b.get("max_rerolls", 8) or 0)
            if cap and tries >= cap:
                if not (why.startswith("wore off") or " — no " in why):
                    # out of casts with a low roll up: keep it until it wears off (a fresh set of casts every
                    # minute burned 8 flux casts in 95 s — ~160 mana — chasing +110)
                    self.buff_note[key] = f"keeping {why.split(' (')[0]} until it wears off ({tries} casts)"
                    continue
                tries = 0
            self._rerolls[key] = tries + 1
            self._buff_cast[key] = now
            self._buff_off.pop(key, None)
            self.buff_note.pop(key, None)
            label = b.get("name") or key
            self.status = f"Casting {label} ({why})" + (f" — reroll {tries}" if tries else "")
            self.log(self.status)
            eq = (b.get("equip_cmd") or "").strip()
            back = (b.get("unequip_cmd") or "").strip()
            fighting = st.in_combat
            seq = None if back else self._item_bless_cmds(b)
            if seq:
                # an item's spell: the same swaps as '#etc' — a two-hander needs the off-hand item off first, then
                # weapon and off-hand go back (Dan, 2026-11-12: PVEREV's crozier never went on — "You may not
                # ready a 2-handed weapon with your golden chalice worn!" — so divine intervention never went up)
                for c in seq:
                    self.send(c)
            else:
                if eq and not back:
                    from .gamestate import wielded
                    was = wielded(st.carrying or "")
                    back = f"eq {was}" if was else ""
                if eq:
                    self.send_macro(eq)               # e.g. wield emerald-tipped crozier
                self.send(b["cast"])
                if eq and back:
                    self.send_macro(back)             # …and your weapon goes straight back in hand
            self.x.note_cast_buff(key)
            if fighting:
                self._cool["cast"] = 0            # re-arm the attack straight after (fight() sees *Combat Off*)
                ac = getattr(self, "_attack_cmd", None)
                if ac and now - ac[1] < 60 and not self._broke_off(now):
                    # the bless stopped the attack the game was repeating: put it straight back (Evolution,
                    # 2026-11-01: "no attack of ours for 8–15 s while being hit" 188 times a day, after skin / star)
                    self.send(ac[0])
                    self._cast_sent_at = now
                    self._attack_cmd = (ac[0], now)   # (its *Combat Off* is this re-send, not the fight ending)
            # re-check ~2s after casting so a bad roll is rerolled quickly
            if (b.get("check_cmd") or "").strip():
                pk = "probe:" + b["check_cmd"].strip().lower()
                self._rule_checked[pk] = now - max(8, int(b.get("check_secs") or cfg.abil_check_secs)) + 2
            elif b.get("ability") and cfg.abil_check_cmd:
                self._abil_checked_at = now - max(10, cfg.abil_check_secs) + 2
            return True
        return False

    PORTAL_CMD_RE = re.compile(r"^(?:go|enter|step|jump|climb|dive|walk|crawl|swim|touch|pull|push|say)\b", re.I)

    def portal_cmd_just_sent(self, secs=5.0):
        """The portal / room command you (or the path) sent in the last few seconds, if any."""
        now_ = time.time()
        b = getattr(self, "_bring", None)
        if b and b.get("cmd") and now_ - b["t"] < secs:
            return b["cmd"]
        return next((c for t_, c in reversed(getattr(self.s, "_recent_sent", []))
                     if now_ - t_ < secs and c and c.upper() not in DIR_WORDS and c.lower() not in DIR_WORDS.values()
                     and not c.startswith(("@", ".", "/")) and self.PORTAL_CMD_RE.match(c)), None)

    SOLO_RE = re.compile(r"^you are not in a party", re.I)
    PARTY_NEWS_RE = re.compile(r"\b(?:joined|joins) your (?:travel )?party|^you (?:have invited|are now following|have "
                               r"joined|join)\b|is now following you|invites you to (?:join|follow)|"
                               r"^the following people are in your travel party", re.I)

    PICKS_UP_RE = re.compile(r"^(\w+) picks up (?:an? |the |some )?(.+?)\.?$")

    def _melee_immune_map(self) -> dict:
        m = getattr(self, "_melee_immune", None)
        if isinstance(m, set):                       # (older shape: no weapon recorded)
            m = self._melee_immune = {k: "" for k in m}
        return m or {}

    def _melee_immune_now(self) -> set:
        """Monsters the weapon in hand can't hurt ("Your weapon has no effect…" seen with this weapon)."""
        wpn = self._wielded_now().lower()
        return {k for k, w in self._melee_immune_map().items() if not w or not wpn or w == wpn}

    # ── weapon swap for monsters that need a more magical weapon (Dan, 2026-11-16: Buddy's holy avenger, magic 3,
    #    can't hurt the copsewights in Hidden Copse, magic 4; his ice crystal falchion can — "have it equip an item
    #    that would allow it to attack rather than not attack") ──
    def _knocked_down_now(self) -> bool:
        """Knocked off our feet / held just now: the game says 'Your command had no effect.' to the path's step
        because we can't move, not because we're in another room (Dan, 2026-11-16: the Stonecaps knockdowns had
        Miserable asking 'pro' every few minutes, and every answer was the room it already thought)."""
        now = time.time()
        try:
            mr = self.s.msgrules
            if "held" in mr.conditions or now - (getattr(mr, "cleared_at", {}) or {}).get("held", 0) < 5:
                return True     # (or just got up: the step's 'no effect' can come a moment after 'held gone', 15:50:34)
        except Exception:
            pass
        return any(now - float(self.x.ailments.get(k) or 0) < 10 for k in ("knocked", "held", "stunned"))

    def _wielded_now(self) -> str:
        """The weapon in hand: the game's "You are now holding X" until the pack is read again."""
        h = getattr(self, "_held", None)
        if h and getattr(self, "_inv_stale", False):
            return h
        return wielded_(self.st.carrying or "")

    def _gear_named(self, name):
        nm = re.sub(r"\s*\([^)]*\)\s*$", "", (name or "")).strip().lower()
        if not nm:
            return None
        idx = getattr(self, "_gear_idx", None)
        if idx is None:
            idx = self._gear_idx = {(g.get("name") or "").lower(): g
                                    for g in (getattr(self.s.world, "gear", {}) or {}).values()}
        return idx.get(nm)

    def _wpn_magic(self, name) -> int | None:
        g = self._gear_named(name)
        return int((g.get("abils") or {}).get(28, 0) or 0) if g else None

    def _needs_better_weapon(self, rec) -> bool:
        """MME says the monster needs a weapon more magical than the one in hand (hit-magic, abil 28)."""
        if not getattr(self.cfg, "auto_weapon_swap", True) or not rec:
            return False
        need = int(((rec.get("abils") or {}).get(28, 0)) or 0)
        if not need:
            return False
        cur = self._wpn_magic(self._wielded_now())
        return cur is not None and cur < need

    def _swap_weapon_for(self, rec, nm, label="") -> bool:
        """Wield a carried weapon that can hurt this monster: magical enough for it (MME), not already seen
        failing on it, the least magical that does it and then the hardest-hitting. Your own weapon goes back on
        once the fight's over (_weapon_swap_back)."""
        if not getattr(self.cfg, "auto_weapon_swap", True) or not self.ready("weapon_swap", 6):
            return False
        from .itemspells import _carried
        st = self.st
        cur = self._wielded_now()
        if not cur:
            return False                                # bare hands / martial arts: nothing to swap
        cur_m = self._wpn_magic(cur) or 0
        need = int((((rec or {}).get("abils") or {}).get(28, 0)) or 0)
        failed = getattr(self, "_wpn_failed", set())
        best = None
        for n in _carried(st.carrying):
            g = self._gear_named(n)
            if not g or int(g.get("ItemType") or -1) != 1 or n.lower() == cur.lower() or (nm, n.lower()) in failed:
                continue
            m = int((g.get("abils") or {}).get(28, 0) or 0)
            if m <= cur_m or (need and m < need):
                continue
            k = (m, -(int(g.get("Min") or 0) + int(g.get("Max") or 0)))
            if best is None or k < best[0]:
                best = (k, n)
        if not best:
            return False
        n = best[1]
        if not getattr(self, "_wpn_swap_back", None):
            self._wpn_swap_back = self.cfg.main_weapon or cur
        self._wpn_try = (nm, n.lower(), time.time())
        self.log(f"{cur} can't hurt {label or nm} — switching to {n} (magic {best[0][0]}) and attacking again")
        self.status = f"Switching to {n} for {label or nm}"
        self.send(f"eq {n}")
        self.send("i")                                  # (re-read: what's in hand now)
        self._melee_on = False
        self._attack_sent_at = 0
        return True

    # ── the game took the weapon off (12-19, Dan: Miserable on omni went Good and the neutral-only blades of balance
    #    came off on re-entry — "Your blades of balance has been removed." The loop carried on bare-handed through the
    #    dragon nest, fists can't hurt baby red dragons, and the party went down) ──
    TAKEN_OFF_RE = re.compile(r"^your (.+?) (?:has|have) been removed[.!]?$", re.I)

    def _taken_off_line(self, text):
        m = self.TAKEN_OFF_RE.match(text.strip())
        if not m:
            return
        item = re.sub(r"^(?:an?|the) ", "", m.group(1).strip(), flags=re.I)
        g = self._gear_named(item)
        if not g or int(g.get("ItemType") or -1) != 1:
            return                                   # (a weapon only: armour off is the gear modes' business)
        t = getattr(self, "_taken_off", None) or {"tried": set()}
        t.update(item=item, t=time.time(), asked=time.time())
        t["tried"] = set(t["tried"]) | {item.lower()}
        self._taken_off = t
        self._inv_stale = True
        self.log(f"The game took your {item} off (it can't be used by you now — alignment, level or stats?) — "
                 "checking what's in hand")
        self.send("i")

    def _rearm_after_taken_off(self, now):
        """After 'Your <weapon> has been removed.': once the pack is read again, a weapon in hand = done; else wield
        the best other weapon carried (one at a time, each checked); none left = stop and say so."""
        t = self._taken_off
        if getattr(self, "_inv_stale", False):
            if now - t["asked"] > 8:
                t["asked"] = now
                self.send("i")                       # (the listing never came: ask again)
            return
        if now - t["asked"] < 1.0 or self.st.in_combat and not self.ready("rearm_combat", 3):
            return
        if self._wielded_now():
            if t.get("trying"):
                self.log(f"Now fighting with {self._wielded_now()}")
            self._taken_off = None
            return
        from .itemspells import _carried
        from .scrolls import class_num
        st = self.st
        mine = class_num(self.s.world, st.char_class or self.cfg.char_class)
        # the magic the monsters around need (MME abil 28: baby red dragons 1 — fists are 0)
        need = max([int((((r or {}).get("abils") or {}).get(28, 0)) or 0)
                    for _sh, r in ((st.view.monsters if st.view else None) or [])] or [0])
        best = None
        for n in _carried(st.carrying):
            g = self._gear_named(n)
            if not g or int(g.get("ItemType") or -1) != 1 or n.lower() in t["tried"]:
                continue
            if g.get("classes") and mine and mine not in g["classes"]:
                continue                             # (not for this class: the game won't let it be wielded)
            ab = g.get("abils") or {}
            magic = int(ab.get(28, 0) or 0)
            # (12-19, Dan: "the right call would have been the emerald-hilted rapier" — quick swings count: damage
            #  per second of swinging, not the biggest number on one hit; magic enough for what's here comes first)
            avg = (int(g.get("Min") or 0) + int(g.get("Max") or 0)) / 2.0
            rate = avg * (1 + int(g.get("Accy") or 0) / 100.0) / max(500.0, float(g.get("Speed") or 1500))
            k = (magic >= need, rate, magic)
            if best is None or k > best[0]:
                best = (k, n)
        if best and len(t["tried"]) < 5:
            n = best[1]
            t["tried"].add(n.lower())
            t["trying"], t["asked"] = n, now
            self.log(f"Nothing in your weapon hand — wielding {n}")
            self.send(f"eq {n}")
            self._inv_stale = True
            self.send("i")
            self._melee_immune = {}                  # (what the fists couldn't hurt, this may)
            return
        self._taken_off = None
        why = (f"No weapon in hand since the game took your {t['item']} off, and nothing else in the pack to wield — "
               "stopped (fists can't hurt everything; wield one and press Rego)")
        self.log(why)
        if self.walking or self.path:
            self.stop(why)
        self.s.on_alert(why)
        try:
            self.s.notify.send("stop", why)
        except Exception:
            pass

    def _weapon_swap_back(self):
        """After a swap: your own weapon again once nothing here needs the other one and the fight's over."""
        back = getattr(self, "_wpn_swap_back", None)
        st = self.st
        if not back or st.in_combat or not self.ready("weapon_back", 4):
            return
        cur = self._wielded_now()
        if cur.lower() == back.lower():
            self._wpn_swap_back = None
            return
        bm = self._wpn_magic(back) or 0
        failed = getattr(self, "_wpn_failed", set())
        for sh, rec in ((st.view.monsters if st.view else None) or []):
            nm = ((rec or {}).get("name") or sh).lower()
            if (nm, back.lower()) in failed or int((((rec or {}).get("abils") or {}).get(28, 0)) or 0) > bm:
                return                                  # still one here only the swapped weapon can hurt
        self._wpn_swap_back = None
        self.log(f"Fight over — back to {back}")
        self.send(f"eq {back}")
        self.send("i")

    ROOM_HURT_RE = re.compile(r"^you are [a-z]+ by (?:the )?[a-z ]+ for \d+ damage!", re.I)
    # 0.8.227.10 (Dan, the Temple of Fire: "A blast of flame jets out and burns you!" — the room's fire, with no number)
    ROOM_BURN_RE = re.compile(r"^(?:a|an|the) [a-z ]+ (?:jets|shoots|bursts|erupts|blasts|sprays) (?:out|up|forth)"
                              r"[a-z ]* and (?:burns|sears|scorches|freezes|shocks|scalds) you!", re.I)

    def ward_items_here(self) -> set:
        """Lower-case names of the items that stop this room's spell (MME: Items → NegateSpell) — the phoenix feather
        or magma amulet in the Temple of Fire and the Volcanic Chamber. Gear swaps leave these on. Not the ones you
        drink (a waterskin isn't worn)."""
        st, w = self.st, self.s.world
        try:
            sp = (getattr(w, "room_spells", None) or {}).get(tuple(st.room)) if st.room else None
            if not sp:
                return set()
            spr = w.spells.get(int(sp)) or {}
            from .spells import is_attack_spell
            if not (is_attack_spell(spr) or re.search(r"poison|drain|curse|blind|web|hold|paraly|fire|heat|burn|cold|"
                                                      r"frost|acid", spr.get("Name") or "", re.I)):
                return set()                         # a room spell that doesn't hurt: nothing to keep on for it
            drinks = set(w.spell_drinks(int(sp)) or ()) if hasattr(w, "spell_drinks") else set()
            return {(w.item_name(i) or "").lower() for i in (getattr(w, "negates", {}) or {}).get(int(sp), [])
                    if i not in drinks and w.item_name(i)}
        except Exception:
            return set()

    MANUAL_KEEP_SECS = 600
    WEAR_TYPED_RE = re.compile(r"^\s*(?:wear|eq|equip|wield|hold)\s+(.+?)\s*$", re.I)
    REMOVE_TYPED_RE = re.compile(r"^\s*(?:remove|rem|unequip)\s+(.+?)\s*$", re.I)

    def note_typed_gear(self, cmd):
        """0.8.227.10 (Dan: "for the spots that have this room damage that I'm missing... If I manually put something
        back on and re-rest, MudPilot shouldn't fight me for at least 10 minutes on it"). Something you put on yourself
        stays on for 10 minutes: rest gear, Gear modes and the fighting set coming back all leave its slot alone.
        Taking it off yourself ends that."""
        m = self.WEAR_TYPED_RE.match(cmd or "")
        rm = None if m else self.REMOVE_TYPED_RE.match(cmd or "")
        if not (m or rm):
            return
        frag = (m or rm).group(1).lower()
        mg = self.__dict__.setdefault("_manual_gear", {})
        if rm:
            for n in [n for n in mg if frag in n]:
                mg.pop(n, None)
            return
        from . import gearswap
        worn, pack = gearswap.parse_carrying(self.st.carrying or "")
        names = [n for ns in worn.values() for n in ns] + list(pack)
        full = next((n for n in names if n.lower() == frag), None) or \
            next((n for n in names if n.lower().startswith(frag)), None) or \
            next((n for n in names if frag in n.lower()), None)
        name = (full or frag).lower()
        now, prev = time.time(), mg.get(name)
        mg[name] = now
        # (minors hunt 12-20: 'eq p' logged "You put on the platinum pieces"; a refused item was logged as on too.)
        # Held at once under the best guess (a swap sent straight after leaves it alone); the game's "You are now
        # wearing X" line puts the real name in its place and logs it, a refusal drops it (_typed_wear_line)
        self._typed_wear = (name, frag, now, prev)

    TYPED_WEAR_SECS = 8
    TYPED_WEAR_ON_RE = re.compile(r"^you are now (?:wearing|holding|wielding) (?:an? |the )?(.+?)[.!]?$", re.I)
    TYPED_WEAR_NO_RE = re.compile(r"^(?:you may not |you do not have |you don't have |you can(?:not|'t) |you must |"
                                  r"your command had no effect|you aren't able|you are unable|syntax:)", re.I)

    def _typed_wear_line(self, text):
        """The game's answer to a hand-typed 'eq': the item it really put on goes in the 10-minute keep list."""
        tw = self.__dict__.get("_typed_wear")
        if not tw:
            return
        guess, frag, t, prev = tw
        mg = self.__dict__.setdefault("_manual_gear", {})
        if time.time() - t > self.TYPED_WEAR_SECS:
            self._typed_wear = None
            return
        s_ = (text or "").strip()
        m = self.TYPED_WEAR_ON_RE.match(s_)
        if m:
            real = m.group(1).strip().lower()
            words = real.split()
            if not all(any(w.startswith(f) for w in words) for f in frag.split()) and frag not in real:
                return                                   # (one of MudPilot's own swaps answering in between)
            self._typed_wear = None
            if real != guess and mg.get(guess) == t:
                self._typed_wear_undo(guess, prev)
            mg[real] = time.time()
            self.log(f"You put on the {real} — gear swaps leave it on for {self.MANUAL_KEEP_SECS // 60} minutes")
        elif self.TYPED_WEAR_NO_RE.match(s_):
            # (review_d 12-20: the watch stays open till TYPED_WEAR_SECS — a line like this can answer a command sent
            #  just before the 'eq' ('You do not have enough mana…'); ending it here ignored the real 'You are now
            #  wearing X' a moment later and the item you put on wasn't left alone)
            if mg.get(guess) == t:
                self._typed_wear_undo(guess, prev)       # refused: nothing (new) of yours to leave on

    def _typed_wear_undo(self, guess, prev):
        mg = self.__dict__.setdefault("_manual_gear", {})
        if prev:
            mg[guess] = prev                             # (it was yours from an earlier 'eq': that hold stands)
        else:
            mg.pop(guess, None)

    def manual_kept(self) -> set:
        now = time.time()
        return {n for n, t in (self.__dict__.get("_manual_gear") or {}).items() if now - t < self.MANUAL_KEEP_SECS}

    def kept_worn(self) -> set:
        """Items gear swaps leave on: what stops this room's spell, and what you put on yourself lately."""
        return self.ward_items_here() | self.manual_kept()

    def _ward_here(self, hurt=False):
        """In a room whose spell an item you carry stops, and it isn't on: put it on — followers too (they don't walk
        the leader's steps, where _ward_gear does it), and again the moment the room hurts you (a gear swap took it
        off). 0.8.227.10 (Dan: the Temple of Fire "needs phoenix feather eq'd automatically and not swapped out")."""
        names = self.ward_items_here()
        if not names or not self.st.carrying:
            return
        from .gamestate import worn_list
        worn = {n.lower() for n, _slot in worn_list(self.st.carrying)}
        if names & worn:
            return
        carried = self.st.carrying.lower()
        nm = next((n for n in sorted(names) if n in carried), None)
        if nm and self.ready(f"ward_here_{nm}", 8 if hurt else 30):
            r = self.s.world.room(self.st.room)
            self.log(f"{r.name if r else 'This room'} hurts without it — wearing the {nm}"
                     + (" (it just burned you)" if hurt else ""))
            self.send(f"wear {nm}")
            self.send("i")

    def _spell_reserve(self) -> int:
        """Mana kept back from attack spells: the points box, or the % box (Dan, 2026-12-09: "only cast if above 80%
        mana" — a healer saving mana for heals), whichever keeps more."""
        cfg, st = self.cfg, self.st
        pts = int(getattr(cfg, "spell_mana_reserve", 0) or 0)
        pct = int(getattr(cfg, "spell_mana_reserve_pct", 0) or 0)
        if pct and st.max_ma:
            pts = max(pts, (int(st.max_ma) * pct + 99) // 100)
        return pts

    COIN_DROP_RE = re.compile(r"(?:^|\]:\s*)(\d+) (runic|platinum|gold|silver|copper)\b[\w ]* drops? to the ground\.",
                              re.I)
    FAST_COIN_CMD = {"gold": "g gold crown"}    # (Dan: "if mudpilot sees gold hit the ground g g will grab it all")
    # (12-12, Dan: 'g g' picks up trash when another player got the gold first — it takes whatever starts with g.
    #  "g gold crown" only ever takes the coins — plain "gold" could still match a golden lion key)

    def _fast_coin(self, text):
        """Grimor, 2026-12-09 (vs a MegaMUD partner): "pick up gold after combat is too slow… eliminate enter/return
        sent in between mob death and get". The drop line itself says coins are there — grab them at once, before
        the look; the look-and-get afterwards finds nothing left (or what the "g gold crown" didn't take)."""
        m = self.COIN_DROP_RE.search(text)
        if not m:
            return
        cfg, st = self.cfg, self.st
        ck = m.group(2).lower()
        if not cfg.loot_cash or getattr(cfg, "hands_off", False) or not st.room:
            return
        # (Grimor, 12-10: "looting silver and dropping it again when set not to loot silver coins" — the coin rules
        #  are keyed by the full name, 'silver noble'; the drop line's 'silver' found no rule and counted as wanted)
        full = next((c for c in COINS if c.startswith(ck)), ck)
        try:
            if not self.x.want_coin(full, st.level or cfg.char_level or 0) or self.x.in_any_stash(st.room):
                return
        except Exception:
            return
        if st.enc and st.enc[0] >= st.enc[1]:
            return                              # (full: the look decides what to drop for it)
        if time.time() - getattr(self, "_no_coin", {}).get((st.room, full), 0) < 300:
            return                              # (dropped here to make room / it gave us 0 a moment ago — hunt 12-20)
        if cfg.coins_not_heavy and st.enc and (st.enc[3] >= int(cfg.coins_heavy_pct or 66)
                                               or str(st.enc[2]).lower() == "heavy"):
            return
        if not self.ready(f"fast_coin_{ck}", 1.0):
            return
        cmd = self.FAST_COIN_CMD.get(ck) or f"get {ck}"
        if getattr(self, "_coin_amount_syntax", False) and cmd != f"get {ck}":
            cmd = f"get {m.group(1)} {ck}"      # this board wants the amount: 'get 1 gold' (see _coin_syntax_line)
        self._fast_coin_sent = (cmd, m.group(1), ck, time.time())
        self.send(cmd)

    def _coin_syntax_line(self):
        """(0.8.256, player report, stock board) "g gold crown" → "Syntax: GET {Amount} {Currency}". Paradigm takes it;
        this board wants the amount. From now on (this session) it's 'get <amount> gold', and this one goes again."""
        fs = getattr(self, "_fast_coin_sent", None)
        if not fs or time.time() - fs[3] > 4 or getattr(self, "_coin_amount_syntax", False):
            return
        self._coin_amount_syntax = True
        self._fast_coin_sent = None
        self.log(f"'{fs[0]}' isn't taken on this board — picking up coins as 'get <amount> {fs[2]}' instead")
        self.send(f"get {fs[1]} {fs[2]}")

    def note_line(self, text: str):
        low = text.lower()
        st = self.st
        if "syntax: get {amount} {currency}" in low:
            self._coin_syntax_line()
        self._st_line(text)
        if "{can't sneak:" in low:
            self._no_sneak_heard(text)
        if " split" in low or "apart into" in low or " out of the " in low:
            # a monster that splits into more when killed: fought after the others from now on (splitters.py)
            from . import splitters
            v = st.view
            fam = splitters.note(self.cfg, text, [n for n, _r in (v.monsters if v else [])])
            if fam:
                self.log(f"{fam} splits into more monsters when killed — attacking it after the others from now on")
        if "to the ground" in low:
            self._fast_coin(text)               # ("1 silver drops…", "3 gold drop to the ground." — both)
        if getattr(self, "_dopen", None):
            self._danger_resist_line(text)
        burned = bool(self.ROOM_HURT_RE.match(text.strip()) or self.ROOM_BURN_RE.match(text.strip()))
        if burned or st.room != getattr(self, "_ward_room", None):
            self._ward_room = st.room
            self._ward_here(hurt=burned)
        if self._swap and not st.in_combat and burned:
            # 0.8.227.8 (Dan: "as long as it puts it back on immediately upon seeing 'You are seared by the flames'"):
            # the room hurts us in the rest set — the fighting set (the feather) back on now, no swap here again
            self.__dict__.setdefault("_hurt_rest_rooms", {})[st.room] = time.time()
            self.end_swap("the room is hurting you")
        self.manual.note_line(text)
        try:
            self.doorhelp.note_line(text)
        except Exception:
            pass
        try:
            self.s.trips.note_bal_line(text)
        except Exception:
            pass
        self.redress.note_line(text)
        self.errands.note_line(text)
        self.lights.note_line(text)
        if self.__dict__.get("_token_router") is None and (getattr(self.cfg, "sys_gotos", False) or
                                                          (text or "").lower().lstrip().startswith("sys goto")):
            from .tokens import router as _tok_router
            _tok_router(self)                     # (sys goto's: learn where each lands from the first use)
        if self.__dict__.get("_token_router") is not None:
            self._token_router.note_line(text)    # a teleport token that didn't go: walk instead (tokens.py)
        if hasattr(self.s, "scrolls"):
            self.s.scrolls.note_line(text)
        if getattr(self.s, "trips", None) is not None and self.s.trips.trip:
            self.s.trips.note_line(text)
        if hasattr(self.s, "training"):
            self.s.training.note_line(text)
        self.peruse.note_line(text)
        self.s.remote.note_invite(text)
        if "doors on this level creak and thump" in low:
            self._creak_at = time.time()          # this level's doors open and shut by themselves
        mpu = self.PICKS_UP_RE.match(text.strip())
        if mpu and mpu.group(1) in (st.party or {}) and mpu.group(1).lower() != (self.cfg.my_name or "").lower():
            task = (getattr(self.s.world, "room_tasks", None) or {}).get(st.room)
            if task and task["item_name"] in mpu.group(2).lower():
                self._task_holder = (mpu.group(1), time.time())
            er_ = getattr(self, "errands", None)
            if er_ is not None:
                try:
                    er_.member_picked_up(mpu.group(1), mpu.group(2))
                except Exception:
                    pass
        if self.OWN_ATTACK_RE.match(text.strip()):
            self._own_attack_at = time.time()
        if self.SOLO_RE.match(text.strip()):
            self._solo = True                    # solo: party checks stop until there's party news
        elif self.PARTY_NEWS_RE.search(text.strip()):
            self._solo = False
        ml = re.match(r"^(\w+) is no longer following you\.?$", text.strip())
        if ml and not getattr(self, "_bring", None) and not self.s.comeback.is_dismissed(ml.group(1)):
            # you typed (or walked) a portal command and the party broke on it (a vortex does that): same as
            # a path step — get them through after you
            now_ = time.time()
            cmd = self.portal_cmd_just_sent()
            if cmd and self.cfg.party_teleport_bring:
                self._bring = {"dest": None, "names": [ml.group(1)], "t": now_, "from": None, "cmd": cmd,
                               "broke": True, "typed": True}
        self._deadly_line(text)
        self._desert_drink(text)
        mp_ = re.match(r"^you (?:picked up|took|get|pick up)\s+(?:an?\s+|the\s+|\d+\s+)?(.+?)[.!]?$", text.strip(), re.I)
        if mp_:
            nm_ = mp_.group(1).strip().lower()
            num_ = next((n for n, it in self.s.world.items.items() if (it.get("name") or "").lower() == nm_), None)
            if num_ is not None:
                self._picked_items = self.picked_items() | {num_}
                self._picked_seq = st.inv_seq
        if self.HURRY_RE.search(text):
            v_ = st.view
            if not getattr(self, "_hurry", None):     # (levels 1 and 2 are timed: until you reach level 3)
                self._hurry = {"until": time.time() + 1200, "area": "great pyramid", "up_from": None, "ups": 0}
            self._no_rest_until = self._hurry["until"]
            self.log("Pyramid timer — until level 3: no resting, no @wait, no stopping to fight (unless HP is "
                     "low); only a held / knocked-down party member is waited for")
        h_ = getattr(self, "_hurry", None)
        mfu = FOLLOW_RE.search(text) if h_ and h_.get("seen") else None
        if mfu and (mfu.group(1) or "").lower() in ("up", "u"):
            # a follower never sends the 'u' itself (walk() counts the levels from that): the leader's move up counts
            # the same — the follower's timer stayed on all of levels 3-5 (no rest, no @wait for up to 20 min;
            # pyramid hunt 2026-12-06)
            h_.update(up_from=st.room, up_at=time.time(), up_seq=st.view_seq)
        ma = re.match(r"^([A-Z][a-z'-]+) (?:appears in a flash of light|steps out of|walks into the room|"
                      r"arrives|appears|emerges|climbs|crawls|drops|falls)\b", text.strip())
        bb = getattr(self, "_bring", None)
        if ma and bb and any(n.lower() == ma.group(1).lower() for n in bb.get("names", [])):
            # one we're waiting on just came through: look now (don't wait for the 4 s re-look) so the
            # invite goes straight out
            if self.ready("bring_arrive", 1):
                self.send("")
        mh = re.match(r"^You cast (.+?) on (\w+), healing (\d+) damage", text.strip())
        me_ = ((self.cfg.my_name or "").split() or [""])[0].lower()
        if mh and me_ and mh.group(2).lower() == me_:
            hs = self.smart._spell(self.cfg.heal_cmd)
            if hs and (hs.get("Name") or "").lower() == mh.group(1).lower():
                self.smart.learn_heal(int(mh.group(3)))      # smart resting: how much the heal really gives
        self._pre_attack_line(low.strip())
        self._light_line(text)
        if re.search(r"^you attempt to cast .*(?:but|and) fail|^you fail to cast|^your spell fails", low):
            self.smart.rgen_fizzled()
            self._light_failed(low)
            bc = getattr(self, "_buff_cast", {})
            if bc:
                k, t = max(bc.items(), key=lambda kv: kv[1])
                mf = re.match(r"^you attempt to cast (.+?),? (?:but|and) fail", low)
                said = mf.group(1).strip().lower() if mf else ""
                try:
                    sp_ = self.spell_for_cast(k) or {}
                except Exception:
                    sp_ = {}
                mine = (sp_.get("Name") or "").strip().lower()
                if time.time() - t < 4 and not (said and mine and said != mine):
                    # a fizzle isn't a roll: don't count it toward 'max casts in a row', and try again next round
                    if self._rerolls.get(k):
                        self._rerolls[k] -= 1
                    self._buff_cast[k] = time.time() - 3
                    self.__dict__.setdefault("_buff_failed", {})[k] = time.time()
                    # (Grimor, 2026-12-03: "showing bless active after failed cast") — it never went up: with a
                    # learned length the panel said "recast in 223s". Not up, like a cast with too little mana.
                    self._buff_off[k] = True
        if low.strip() == "your command had no effect.":
            # Dan, 2026-11-18: Revolution (druid) had a 'flux' rule — a mage spell — and sent it 8 times in a row,
            # each 'Your command had no effect.'. Three in a row: leave that rule alone for 10 minutes and say why
            # (one could be a knockdown or a hold)
            bc = getattr(self, "_buff_cast", {})
            recent = [kv for kv in bc.items() if time.time() - kv[1] < 4]
            if len(recent) > 1:
                # (0.8.224, real logs: flux — a mage spell — and ntap went out together; ntap, the druid's real one,
                #  got the blame and was switched off for 10 min. Blame the one that isn't a spell we have, or none)
                odd = [kv for kv in recent if self._cmd_spell(kv[0], kv[0].split()) is None]
                bc = dict(odd) if len(odd) == 1 else {}
            if bc:
                k, t = max(bc.items(), key=lambda kv: kv[1])
                if time.time() - t < 4:
                    nx = self.__dict__.setdefault("_buff_noeffect", {})
                    now_ = time.time()
                    pv = nx.get(k) or (0, 0, 600)
                    pn, pt, skip = pv[0], pv[1], (pv[2] if len(pv) > 2 else 600)
                    if pn >= 3 and now_ - pt < skip + 300:
                        # 2026-11-29 spam hunt: failing again straight after its skip ran out — the counter used to
                        # start over (3 more wasted sends every ~10 min, forever): skip it again at once, twice as long
                        n_, skip = pn + 1, min(skip * 2, 7200)
                        self.log(f"'{k}': still 'Your command had no effect' — skipping it for {skip // 60} min")
                    else:
                        n_ = (pn if now_ - pt < 120 else 0) + 1
                        skip = 600
                    nx[k] = (n_, now_, skip)
                    if self._rerolls.get(k):
                        self._rerolls[k] -= 1
                    if n_ == 3:
                        self.log(f"'{k}': 'Your command had no effect' 3 times — skipping it for 10 min. Is it a "
                                 f"spell this character has? (Settings → Bless / abilities)")
        if re.match(r"^you do not have enough mana", low):
            # a bless that never went off: it isn't up (a timer bless counted as up for its whole length), and it
            # isn't a reroll (0.8.201, bug hunt: "not enough mana" for blesses)
            bc = getattr(self, "_buff_cast", {})
            if bc:
                k, t = max(bc.items(), key=lambda kv: kv[1])
                if time.time() - t < 4:
                    if self._rerolls.get(k):
                        self._rerolls[k] -= 1
                    self._buff_cast[k] = time.time() - 3
                    self.__dict__.setdefault("_buff_failed", {})[k] = time.time()
                    self._buff_off[k] = True
        if self.PRELUDE_RE.search(text) and not low.startswith("you"):
            self._prelude_at = time.time()
            self.why("prelude", line=text.strip()[:80])
        mp_ = re.match(r"^(?:the |an? )?(.+?) moves to protect (?:the |an? )?(.+?)[.!]", text.strip(), re.I)
        if mp_:
            self._protector = (mp_.group(1).lower(), mp_.group(2).lower(), time.time())
        mne = re.match(r"^your spell has no effect on (?:the |an? )?(.+?)[.!]?$", low)
        if mne and getattr(self, "_drain_track", None) and time.time() - getattr(self, "_cast_sent_at", 0) < 8:
            nm_ = mne.group(1).strip()
            if nm_ not in getattr(self, "_drain_immune", set()):
                self._drain_immune = getattr(self, "_drain_immune", set()) | {nm_}
                self.log(f"Can't drain {nm_} (no effect) — won't try again")
        # 0.8.200 (MudPlay's notes): the game's own "too fast" lines. Stock drops a telepath past 4 per 3 s per
        # receiver — an @command that never arrived; send it again once, a moment later
        rt_ = getattr(self, "_ready_try", None)
        if rt_ and low.startswith("you may not use that") and time.time() - rt_[4] < 8:
            # (12-14, Tommy the Mystic on the way to the necromancer: 'eq titanium fork' → "You may not use that
            #  weapon." — his class can't hold it, so 'aim fork east' did nothing and the 'no exit' after it walled the
            #  only way in: "MME's map has no way into that area at all" for every Go to after. Not a wall: this
            #  character can't do that exit. Stop and say so)
            self._ready_try = None
            self._unready_at = time.time()
            item, cmd, rm, d = rt_[:4]
            self._cant_use = dict(getattr(self, "_cant_use", None) or {}, **{item.lower(): time.time()})
            fe = getattr(self.s.world, "failed_edges", None) or {}
            if rm and d:
                fe.pop((rm, d), None)
                (getattr(self.s.world, "walls", None) or {}).pop((rm, d), None)
            if self.walking:
                where = f" at {rm[0]}/{rm[1]}" if rm else ""
                party = len(self.st.party or {}) > 1
                self.stop(f"Stopped: you can't use the {item} (\"You may not use that weapon.\"), and "
                          f"'{cmd}'{where} needs it in hand — " +
                          ("let the leader go first and do it for the party (or someone who can use it)" if party
                           else "someone who can use it has to open that way"))
            return
        if low.startswith("you must have that item readied"):
            self._unready_at = time.time()           # (the 'no exit' after this isn't a wall — 12-13)
            self.send("i")                           # (re-read the pack: the next try equips it first)
        if "telepath not sent" in low or "telepath sent" in low:
            op = getattr(self.s, "_tp_open", None) or []
            ms_ = re.search(r"telepath sent to (\w+)", low)
            if ms_:
                # 'Sent to Dimebag': the oldest open one to Dimebag; anything older can't still be waiting
                k_ = next((i for i, x in enumerate(op) if x[0][1:].lower().startswith(ms_.group(1) + " ")), 0)
                del op[:k_]
            lt = op.pop(0) if op else getattr(self.s, "_last_tp", None)
            if "telepath not sent" in low and lt and time.time() - lt[1] < 10:
                done_ = getattr(self, "_tp_resent_set", set())
                if lt not in done_:
                    # each refused one is sent again once, spaced out (the game drops past 4 per 3 s per receiver)
                    self._tp_resent_set = {x for x in done_ if time.time() - x[1] < 60} | {lt}
                    q = getattr(self, "_tp_resend_q", [])
                    cur_ = getattr(self, "_tp_resend", None)
                    at = max([time.time() + 2.0] + [x[1] + 1.0 for x in q + ([cur_] if cur_ else [])])
                    if cur_:
                        self._tp_resend_q = q + [(lt[0], at)]
                    else:
                        self._tp_resend = (lt[0], at)
        elif re.search(r"typing too quickly|command ignored|too many messages sent|why don'?t you slow down", low):
            self._too_fast_at = time.time()           # (auto Search holds a few seconds: it's the one that can wait)
            if self.ready("too_fast_note", 60):
                self.log(f"The game says we're sending too fast: '{text.strip()}'")
        # 0.8.200 (MudPlay's notes): the game refuses the rest — don't resend it every 4 s
        if re.match(r"^you are too sick to rest", low):
            self._sick_rest_until = time.time() + 30
        elif re.match(r"^you are too sick to meditate", low):
            self._sick_med_until = time.time() + 30
        elif low.startswith("meditation will not help at this time"):
            if st.ma:
                st.max_ma = st.ma                    # mana's full: our max was stale (gear changed it)
            self._sick_med_until = time.time() + 10
        if "too heavy to move" in low:
            self._heavy_move_at = time.time()
            if not getattr(self, "_heavy_since", 0) or time.time() - self._heavy_move_at_prev > 30:
                self._heavy_since = time.time()
            self._heavy_move_at_prev = time.time()
        mt = re.match(r"^you do not have enough to cover the toll of (\d+) (copper|silver|gold|platinum|runic)", low)
        if mt:
            # 0.8.227.6 (Dan: PVE Evolution had no money — the leader walked back and forth through the Silvermere
            # gate for him): following, ask the leader's MudPilot for gold
            mult = {"copper": 1, "silver": 10, "gold": 100, "platinum": 10000, "runic": 1000000}[mt.group(2)]
            st.wealth = min(st.wealth or 0, int(mt.group(1)) * mult - 1)
            self.s.partysync.tell_toll(int(mt.group(1)) * mult)
        if not mt and "learn to count and don't waste my time" in low:
            # (12-20, burn hunt: the Blackwater wharf's fare master — 'secure passage to terra fuego' with too little
            #  money gets 'Jorgan growls angrily, "Learn to count…"', no amount. A follower never asked for gold and
            #  was left on the wharf.) The fare is the paid exit we just asked for (else the dearest one here)
            fare, sent_ = 0, [c.lower() for t_, c in getattr(self.s, "_recent_sent", []) if time.time() - t_ < 15]
            for k_ in ([st.room] if st.room else list(st.candidates or [])[:3]):
                r_ = self.s.world.rooms.get(k_) if k_ else None
                for ex_ in ((r_.exits.values() if isinstance(r_.exits, dict) else r_.exits) if r_ else []):
                    p_ = int((getattr(ex_, "req", None) or {}).get("price") or 0)
                    tc_ = (getattr(ex_, "text_command", None) or "").lower()
                    if p_ and tc_ and any(c == tc_ or c.endswith(" " + tc_) for c in sent_):
                        fare = p_
                        break
                    fare = max(fare, p_) if not any(c.startswith("secure passage") for c in sent_) else fare
                if fare:
                    break
            if fare:
                st.wealth = min(st.wealth or 0, fare - 1)
            self.s.partysync.tell_toll(fare)
        if not mt and getattr(self.x, "_following", None) and not self.walking:
            from .gamestate import GATE_REFUSE_RE, CHAT_LINE_RE
            gr_ = getattr(st, "gate_refused", None)
            # (review 12-20: not someone talking — "Bob gossips: you may not go through this exit" walled the leader's
            #  exit for an hour and stopped its loop there)
            if GATE_REFUSE_RE.search(low) and not (gr_ and time.time() - gr_[3] < 2) and \
                    not CHAT_LINE_RE.match(text.strip()):   # (not a move we typed, not chat)
                # following: a gate the leader walked through turned us back (level, class, alignment, quest, item —
                # the game says nothing to the leader): tell its MudPilot where, as for a toll (cohesion_gates 12-20)
                self.s.partysync.tell_gate(text.strip())
        if "too heavy to move" in low and self.ready("heavy_move_i", 20):
            self.log("Too heavy to move — reading the pack")
            self.send("i")                           # (makeroom / drop rules work from a fresh pack)
        gr = getattr(st, "gate_refused", None)
        if gr and time.time() - gr[3] < 2 and getattr(self, "_gate_seen", None) != gr[3]:
            self._gate_seen = gr[3]
            key = (gr[0], str(gr[1]).lower())
            hits = [t for t in getattr(self, "_gate_hits", {}).get(key, []) if time.time() - t < 120] + [time.time()]
            self._gate_hits = {**getattr(self, "_gate_hits", {}), key: hits}
            if len(hits) >= 2 and (self.walking or self.path):
                where = f" at {gr[0][0]}/{gr[0][1]}" if gr[0] else ""
                why = f"Stopped: '{gr[2]}' going {gr[1]}{where} — that gate won't let this character through"
                self.stop(why)
                self.s.on_alert(why)
                self.s.notify.send("stop", why)
        if re.match(r"^your (?:weapon|fists|feet) (?:has|have) no effect against", low):   # (fists/feet: martial arts, 0.8.200)
            tgt = ""
            if st.view and st.view.monsters:
                tgt = ((st.view.monsters[0][1] or {}).get("name") or st.view.monsters[0][0])
            tgt = getattr(self, "_melee_target", None) or tgt
            if self.manual.active:
                # (0.8.201, bug hunt: you're fighting it by hand — it's your target, not the one MudPilot last
                # swung at; the orc it killed earlier got marked immune and froze the next orc fight)
                tgt = next(((r or {}).get("name") or sh for sh, r in ((st.view.monsters if st.view else None) or [])
                            if sh == self.manual.mob), self.manual.mob)
            if tgt:
                # remembered for the weapon in hand only (0.8.200, Dan: Buddy's holy avenger couldn't hurt the
                # copsewights; he switched to the ice crystal falchion, which can, and still never swung at them)
                wpn = self._wielded_now().lower()
                self._melee_immune = {**self._melee_immune_map(), tgt.lower(): wpn}
                if wpn:
                    self._wpn_failed = getattr(self, "_wpn_failed", set()) | {(tgt.lower(), wpn)}   # (survives swaps)
                self.log(f"Your weapon{f' ({wpn})' if wpn else ''} has no effect on {tgt} — won't melee it with that "
                         "one (spells still fine)")
        if re.match(r"^you (?:are now (?:holding|wielding)|wield) ", low):
            # ("You have removed holy avenger." / "You are now holding ice crystal falchion." — Buddy's swap)
            # a different weapon in hand: what the old one couldn't hurt, this one may (the pack's re-read shows it)
            if self._melee_immune_map():
                self._melee_immune = {}
                self.log("Weapon changed — trying melee again on monsters the old weapon couldn't hurt")
        mk = re.match(r"^([A-Z][a-z]+) (?:is knocked (?:down|flat|to the ground|off (?:his|her|their) feet)|is stunned|"
                      r"is held|falls to the ground|"
                      r"is paralyzed|is webbed)", text.strip())
        if mk and any(n.lower() == mk.group(1).lower() for n in st.party) and \
                mk.group(1).lower() != (self.cfg.my_name or "").lower():
            # pMUD: a party member can't move — the leader waits for them (12 s), then checks the party
            self.hold("member down", f"{mk.group(1)} can't move")
            self._member_down_until = time.time() + 12
            self._cool["par"] = time.time() - float(self.cfg.party_check_secs or 5) + 1; self._par_soon_until = time.time() + 20
        md = re.search(r"\b(?:you|hits?|bites?|claws?|slashes|smashes|stabs|crushes|burns|shocks?|strikes?)\b.*?\b"
                       r"([A-Z][a-z]+) for (\d+) damage", text)
        if md and md.group(1) in st.party and md.group(1).lower() != (self.cfg.my_name or "").lower() \
                and int(md.group(2)) >= 30 and not text.lower().startswith("your "):
            self._cool["par"] = min(self._cool.get("par", 0), time.time() - float(self.cfg.party_check_secs or 5) + 1); self._par_soon_until = time.time() + 20
        mh = re.match(r"^(\w+) casts (.+?) on (\w+)", text.strip())
        if mh and mh.group(1).lower() != (self.cfg.my_name or "").lower() and \
                re.search(r"heal|cure|mend|restor|regenerat|vigor|life", mh.group(2), re.I):
            tgt = mh.group(3)
            if tgt.lower() == "you":
                tgt = self.cfg.my_name or tgt
            if any(n.lower() == tgt.lower() for n in self.st.party):
                # someone else just healed them: that 'par' is out of date — wait for a fresh one
                self._pheal_at[tgt.lower()] = time.time()
                self._cool["par"] = time.time() - float(self.cfg.party_check_secs or 5) + 1; self._par_soon_until = time.time() + 20
        if "already cast a spell this round" in low:
            left = self.s.clock.left()
            self._cast_block_until = time.time() + ((left[0] if left else 2.5) + 0.2)
            rc_ = getattr(self, "_remote_cast", None)
            if rc_ and (getattr(self, "_last_spell_cmd", None) or "") == rc_["cmd"] and time.time() - rc_["t"] < 4:
                # a spell the leader asked for ('@do grhe miser') didn't go out: again next round, twice at most
                rc_["tries"] += 1
                rc_["retry_at"] = self._cast_block_until if rc_["tries"] <= 2 else None
            if (getattr(self, "_last_spell_cmd", None) or "").strip().lower() == (self.cfg.light_cmd or "").strip().lower() \
                    and time.time() - (getattr(self, "_lit_at", 0) or 0) < 4:
                self._light_next, self._lit_at = 0, 0    # the light never went up: next round, not 20 s on
            # (pve_live hunt, 2026-12-06: Miserable PVE ~5 a day) the bless was the spell refused: it never went up.
            # It counted as cast, so the 'st' just after showed the OLD one's few seconds left — "Learned armr lasts
            # 17s" — and it was cast twice more in the next 20 s. Same as a fizzle: not up, retry next round.
            k = getattr(self, "_last_spell_cmd", None)
            t = getattr(self, "_buff_cast", {}).get(k or "", 0)
            if t and time.time() - t < 8:
                if self._rerolls.get(k):
                    self._rerolls[k] -= 1
                self._buff_cast[k] = time.time() - 3
                self.__dict__.setdefault("_buff_failed", {})[k] = time.time()
                self._buff_off[k] = True
        if low.startswith("you may not sneak right now"):
            if (st.view and st.view.monsters) or (getattr(self, "_sneak_retry_room", None) == st.room and
                                                   time.time() - getattr(self, "_no_sneak_at", 0) < self.SNEAK_ROUND_MAX):
                self._no_sneak_room = st.room         # move on without sneaking here, don't spam 'sn'
                self._no_sneak_seq = st.view_seq      # (this visit: the next lap through it sneaks again)
            else:
                # nothing here: it's the round we were swung in (12-14: swung at running past an umber hulk, 'sn' in
                # the next room before the round fired, "You may not sneak right now!", and on unsneaked — regen rooms
                # two apart went by without sneaking). Wait for a round with no swings, then sneak once more
                self._no_sneak_at = time.time()
                self._sneak_retry_room = st.room
                self._sn_ask = None                   # (after the round: ask again, and wait for that answer too)
        self.x.note_line(text)
        if self.HURT_HINT_RE.search(low) and not low.startswith("you cast ") and "healing" not in low:
            # (Dan, 2026-12-09: Revolution's own "You cast greater mend on Revolution, healing 44 damage!" read as
            #  something hurting it; its disease took 2 HP a moment later beside two stitched zombies, so it was
            #  'being attacked', cast infe at one and broke the party's Sneak by)
            self._hurt_line_at = time.time()       # an HP drop with no such line near it is a regen tick, not a hit
        self._note_provoke(text)
        self._note_aggro(text)
        self._search_line(text)
        self._disarm_line(text)
        if self.cfg.eco_travel:
            self.eco_note_hit(text)
        if (low.startswith("your ") and re.search(r"\bfor \d+ damage", low)) or \
                re.match(r"^you cast .+? (?:at|on) .+? for \d+ damage", low):
            # (Grimor, 2026-12-03: Paradigm's "You cast turn undead ON fierce zombie for 19 damage!" never counted as
            #  landing, so ~10 s after the cast _cast_pick re-sent it — *Combat Off* / *Engaged*, a lost round — and
            #  every re-send counted against Max casts: 'turn', 'turn', then melee after one more round)
            self._last_hit_at = time.time()           # our spell/attack is landing
        mh_ = self.HEALED_RE.match(low) if low.startswith("you cast ") else None
        if mh_ and mh_.group(2) == (self.cfg.my_name or "").lower():
            hs = self.__dict__.setdefault("_heal_seen", {})
            hs[mh_.group(1)] = (hs.get(mh_.group(1)) or [])[-5:] + [int(mh_.group(3))]
        if re.match(r"^you gain [\d,]+ experience", low):
            self._kill_at = time.time()               # the room list is stale until it's shown again (fight())
        elif not low.startswith(("you ", "your ")) and re.search(
                r"turns to dust|dies in a heap|breathes its last|falls to the ground dead|collapses (?:in a heap|dead)",
                low):
            # the death line comes before 'You gain … experience' — Evolution's 'fist nightshade' went out in between:
            # "You don't see nightshade here!" (2026-11-11). Same wait for the room to show again
            self._kill_at = time.time()
        if low.startswith("to do this action, you must turn off your evil warnings"):
            self._evil_refused_line()
        elif low.startswith("you are overcome with a feeling of guilt and break off your attack"):
            # (Dan, 12-17: a priest with 'Also attack good monsters' ticked swung at the boatman every 3 s — the game
            #  won't let a good character attack him. Same as the evil-warnings refusal: leave it alone this session)
            self._evil_refused_line(why="the game won't let you — guilt")
        if "combat off" in low:
            mine =time.time() - max(getattr(self, "_last_spell_at", 0), getattr(self, "_al_sent_at", 0)) < 0.8
            if not mine:
                self._cast_target = None
                self._area_armed = 0                  # the area spell stopped: send it again if still crowded
            # (a *Combat Off* right after our own attack went out is that re-send toggling combat, not the fight
            # ending — treating it as the end sent the spell again, which toggled it again: Evolution, 2026-11-01,
            # 5 'swar's for one bat)
        wt = getattr(self, "_wpn_try", None)
        if wt and time.time() - wt[2] < 5 and re.search(r"^you (?:do not|don't) have .+ left unequipped", low):
            # "You do not have wit left unequipped." = it's in hand already (a second 'eq' after the first worked:
            # omni party 12-12, a false "Couldn't wield witchwood spear"), not a weapon we can't use
            self._wpn_try = None
        elif wt and time.time() - wt[2] < 5 and re.match(r"^you (?:may not|can ?not|can't|are not (?:strong|able)|"
                                                          r"don't have|do not have)\b", low):
            # the game wouldn't let us wield it (two-hander with a shield on, too weak, class…): not for this one
            self._wpn_failed = getattr(self, "_wpn_failed", set()) | {(wt[0], wt[1])}
            self._wpn_try = None
            self.log(f"Couldn't wield {wt[1]} — not trying it on {wt[0]} again")
        m2h = re.match(r"^you may not ready a 2-handed weapon with your (.+?) worn", low)
        if m2h:
            # whatever the game says is in the way is worn right now, and is an off-hand item (_bs_swap)
            blk = m2h.group(1).strip()
            self._off_items = getattr(self, "_off_items", set()) | {blk}
            self._wear_seen = {**(getattr(self, "_wear_seen", None) or {}), blk.lower(): True}
        if m2h and time.time() - getattr(self, "_bs_unswap_at", 0) < 5 and not getattr(self, "_bs_back", None) \
                and (self.cfg.main_weapon or getattr(self, "_bs_main", "")):
            # (review_d 12-20: not when the blade went back on since — the rearm a second after a quick kill: that
            #  refusal is the blade's, below; it marked a one-handed usual weapon two-handed for good)
            # the usual weapon going back after the blade was refused: it's a two-hander MME didn't say was
            self._bs_two = getattr(self, "_bs_two", set()) | {(self.cfg.main_weapon or self._bs_main).lower()}
        if m2h and getattr(self, "_bs_back", None) and self.cfg.backstab_weapon:
            # the blade is a two-hander MME didn't say was: next backstab takes the off-hand item off first
            self._bs_two = getattr(self, "_bs_two", set()) | {self.cfg.backstab_weapon.lower()}
            self._bs_back = None                          # nothing changed hands: nothing to put back
        if low.startswith("you surprise"):
            if getattr(self, "_bs_wait", None) or time.time() - getattr(self, "_bs_counted_at", 0) < 15:
                self._bs_count(None, landed=True)
            self._bs_wait = None                          # the backstab landed
            self._bs_landed_at = time.time()
        elif "*combat off*" in low:
            self._bs_wait = None                          # (a fight that's over: nothing left to land)
            self._bs_rearm = time.time()                  # (tick: blade back on once the room's clear)
        # (12-12, Dan: "it should keep the bs weapon equipped after a fight ends (room cleared), assuming that it will
        #  probably bs next" — the blade no longer comes off on *Combat Off*. fight() puts the usual weapon back when
        #  the fight goes on after the backstab, or when the next attack isn't a backstab: _bs_unswap)
        lw = getattr(self, "_loot_wait", None)
        if lw and lw[1] > 0 and re.match(r"^(you picked up|you took|you get|you don't see|you can't carry|"
                                        r"you are carrying too much|that is too heavy|you cannot)", low):
            lw[1] -= 1
        if re.match(r"^you are surrounded by .*\band vanish|^with a sickening lurch, you fall|^you re-appear\b|"
                    r"^you fall (?:down|through)|^the floor (?:gives way|opens)", low):
            self._flung_at = time.time()             # a trap moved us: whoever isn't here got left, not 'behind a door'
        if low.startswith("your ") and "been removed" in low:
            self._taken_off_line(text)
        if self.__dict__.get("_typed_wear"):
            self._typed_wear_line(text)
        if re.match(r"^you (?:are now wearing|are now holding|have removed|remove) ", low):
            mh = re.match(r"^you are now holding (?:an? |the )?(.+?)\.?$", text.strip(), re.I)
            if mh:
                self._held = mh.group(1)
            mw = re.match(r"^you (are now wearing|have removed|remove) (?:an? |the )?(.+?)[.!]?$", text.strip(), re.I)
            if mw:
                # gear changed since the last 'i': remember what's on / off until the next listing (_bs_swap)
                self._wear_seen = {**(getattr(self, "_wear_seen", None) or {}),
                                   mw.group(2).lower(): mw.group(1).lower() == "are now wearing"}
            self._inv_stale = True                    # the gear changed: re-read 'i' before auto regen gear plans
        elif low.startswith("you are carrying ") and not low.startswith("you are carrying too"):
            self._inv_stale = False                   # the post-rest 'i' (sent after the swap back) is in
            self._wear_seen = {}                      # (the listing says what's worn now)
        mz = re.match(r"^you picked up 0 (.+?)[.!]?$", low)
        if mz:
            # 'You picked up 0 gold crown': too heavy to carry another coin (hauling). Read the inventory again and
            # leave that pile alone here for a while, instead of asking for it every look
            self._no_coin = {k: t for k, t in getattr(self, "_no_coin", {}).items() if time.time() - t < 300}
            self._no_coin[(st.room, coin_kind(mz.group(1).strip()) or mz.group(1).strip())] = time.time()   # "gold crown" vs the room's "40 gold crowns"
            if self.ready("zero_coin_inv", 30):
                self.log(f"Picked up 0 {mz.group(1)} — too heavy? Re-reading the inventory and leaving it here")
                self.send("i")
        _DIRS = {"n": "n", "north": "n", "s": "s", "south": "s", "e": "e", "east": "e", "w": "w", "west": "w",
                 "ne": "ne", "northeast": "ne", "nw": "nw", "northwest": "nw", "se": "se", "southeast": "se",
                 "sw": "sw", "southwest": "sw", "u": "u", "up": "u", "d": "d", "down": "d"}
        if low.strip() in _DIRS:
            # the game echoes each move before its answer: remember which one the next 'no exit' belongs to
            self._move_echo = (_DIRS[low.strip()], time.time())
        if getattr(self, "_flee_dir", None) and self.FLEE_BLOCKED_RE.search(low):
            self.flee_failed()                       # (ran into a shut door: another way out, now — bug hunt 12-20)
        if "no exit in that direction" in low or "can't go that way" in low or "cannot go that way" in low:
            echo = getattr(self, "_move_echo", None)
            key_ = (getattr(self, "_resends", None) or (None, 0))[0]
            mv_ = _DIRS.get(str(key_[1]).lower()) if key_ else None
            if echo and mv_ and time.time() - echo[1] < 10 and echo[0] != mv_:
                # (12-11, a party leader on a loop: in the lag before the nightly shutdown four 'n's queued up; their
                #  'no exit' answers came after the next step's 'w' and were taken as 'no exit w' — a real exit walled
                #  and the loop stopped for good. The echo says which move the answer is for: an old one, not ours)
                self._move_echo = None
                return
        if ("no exit in that direction" in low or "can't go that way" in low or "cannot go that way" in low)                 and self._rush_retry():
            return
        if ("no exit in that direction" in low or "can't go that way" in low or "cannot go that way" in low) and \
                self._act_retry():
            return
        if "no exit in that direction" in low or "can't go that way" in low or "cannot go that way" in low:
            self.flee_failed()
            key = (getattr(self, "_resends", None) or (None, 0))[0]
            ne = getattr(self, "_no_exit", None)
            dark_ = st.view is not None and st.view.name == "(dark)"
            lc_ = getattr(st, "located", None)
            if dark_ and self.walking and self.path and key and ne and ne[0] == key and time.time() - ne[1] < 90 and \
                    not (lc_ and tuple(lc_[0]) == tuple(st.room or ()) and lc_[1] >= ne[1] - 1):
                # (in the dark nothing shows we're where we think: ask 'pro' again — its answer was in already, so
                #  the 6 s limit doesn't hold it back — before calling it a wall. A real exit was walled for 2 hours,
                #  then the way round from the wrong room walled more and it stopped: dark3 D1)
                if not getattr(st, "locate_until", 0) or st.locate_until < time.time():
                    self._locate_at = 0
                if self.locate_now("no exit, in the dark"):
                    self._no_exit = (key, time.time())
                    return                           # (no 'pro' to be had: as before, below)
            if not dark_ and self.walking and self.path and key and ne and ne[0] == key and st.room and \
                    key[0] == st.room and time.time() - ne[1] < 90 and self.s.world.look_alike(st.room) and \
                    getattr(self, "_wall_pro", None) != (key, ne[1]) and \
                    not (lc_ and tuple(lc_[0]) == tuple(st.room) and lc_[1] >= ne[1] - 1):
                # (2026-11-30 sim walk, Hill Trolls loop: in a look-alike room the 1st 'no exit' asked no 'pro' — one
                #  had gone out <6 s before — and the 2nd walled two real exits of the room it only thought it was in,
                #  then stopped. As in the dark: the board says which room first, once, then it's a wall)
                self._wall_pro = (key, ne[1])
                if not getattr(st, "locate_until", 0) or st.locate_until < time.time():
                    self._locate_at = 0
                if self.locate_now("no exit, in a look-alike room"):
                    return
            v_ = st.view
            r_here = self.s.world.room(st.room) if st.room else None
            if self.walking and self.path and key and r_here and key[0] == st.room and not dark_ and \
                    v_ is not None and v_.exits and time.time() - (v_.t or 0) < 30 and \
                    not set(v_.exits) <= set(r_here.exits) and getattr(self, "_wall_look", None) != key:
                # (12-11, Dark Cavern on a stock board: a late move put the party one room on, the screen showed
                #  'south, northeast' — not 1/1479's exits — and 'no exit sw' walled 1/1479 sw; the way round went
                #  through the baby green dragons. The room on screen isn't the one we think: look again, re-place)
                self._wall_look = key
                self._no_exit, self._resends = None, (None, 0)
                self.log(f"'No exit {key[1]}' — but the room on screen ({'/'.join(sorted(v_.exits))}) isn't "
                         f"{st.room[0]}/{st.room[1]}: looking again before calling it a wall")
                self.send("")
                return
            if self.walking and self.path and key and st.room and key[0] == st.room and not st.in_combat \
                    and ne and ne[0] == key and time.time() - ne[1] < 90 and \
                    time.time() - getattr(self, "_unready_at", 0) > 10 and \
                    (getattr(self, "_resends", None) or (None, 0))[1] >= 1:
                # (stock_loops 12-20: the SAME move sent again from this room — not a 'no exit' for it 20 s ago from an
                #  earlier visit that a look sorted out (we walked on since). That old one walled 1/2307's only exit on
                #  the 1st 'no exit' of a new visit, and the Slums loop stopped "no other way on MME's map")
                # (not a wall when the room action that opens it just failed for want of the item in hand — 12-13)
                # the second time from a room we're sure of: a wall, not a miss — go round it now, and a Go to
                # doesn't come back to try it again (Dan: try once, never run into the wall over and over)
                self._no_exit, self._resends = None, (None, 0)
                rm = self.s.world.room(st.room)
                mv = key[1]
                d = next((ex.dir for ex in (rm.exits.values() if rm else [])
                          if ex.dir.lower() == mv or ex.accepts(mv)), mv.upper())
                ex_w = rm.exits.get(d) if rm else None
                # (pathing_stock 12-20: an errand leg to the raft shop went down Sandbar 16/287's 'dig sand' exit before
                #  the king crab claw it needs was in hand — walled for good, so with the claw fetched the Go to on
                #  said "No walkable route". An exit whose opening needs an item we don't hold isn't a wall)
                lacks = set(ex_w.action_items()) - set(self.held_items() or ()) \
                    if ex_w is not None and ex_w.kind in ("hidden", "door") else set()
                if lacks:
                    self.__dict__.setdefault("_lacking_edges", {})[(st.room, d)] = lacks   # (_unfail_lacking)
                if not lacks and not (ex_w is not None and ex_w.kind in ("hidden", "door") and ex_w.action_cmds()
                        and getattr(self, "_action_room", None) == st.room
                        and time.time() - getattr(self, "_action_sent_at", 0) < 15):
                    # (an exit MME says a room command opens — 'clear rubble' — isn't a wall: it can fail and work the
                    #  next time. route_around only goes round it for a while; 12-14 necromancer walk)
                    self.s.world.wall(st.room, d)
                if not self.route_around(st.room, d, f"there's no exit {mv} from {st.room[0]}/{st.room[1]} "
                                                     "(the game says so)"):
                    self.stop(f"Stopped: no exit {mv} from {st.room[0]}/{st.room[1]} and no other way on MME's map")
                return
            if key:
                self._no_exit = (key, time.time())
            if self.walking and st.view is not None and st.view.name == "(dark)":
                # pMUD: 'no exit' in a dark room — we can't see where we are: drop the guess and ask the board
                st.pending.clear()
                self._expect_seq = None
                if not self.locate_now("no exit in the dark"):
                    self.send("")
            elif self.walking and self.path and not st.in_combat:
                # the step the path says is here isn't: we're not where we think (a look-alike room in the
                # pyramid). Ask the board where we are rather than typing the same move again
                st.pending.clear()
                self._expect_seq = None
                if self.locate_now("no exit where the path expects one"):
                    self.log("'No exit in that direction' — checking where we really are")
                elif self.locate_off() and self.ready("no_exit_look", 5):
                    # (stock_loops 12-20: no 'pro' on a stock board — the step went out again from the room the
                    #  tracker only thought it was in, the 2nd 'no exit' walled a real exit of THAT room and the loop
                    #  stopped "no other way on MME's map". Look first: the room on screen re-places the tracker)
                    self.send("")
                self._drop_bad_learned()
        if low.strip() == "your command had no effect.":
            self._attack_no_effect()
        kt_ = getattr(self, "_key_try", None)
        if kt_ and low.strip() == "you must be wearing that item to use it!" and time.time() - kt_[3] < 4:
            # (hunt 12-20 pathing_sim, omniv1 12-19 12:04: the Black Fortress vault door 7/1257 E takes the glowing red
            #  amulet — 'use glowing red amulet east' got this, the next 'open east' "The door is locked." and the Go to
            #  stopped there. Dan put it on by hand ('eq amulet') and the use opened it.) Put it on and try the key
            #  again — once per door
            self._key_try = None
            kw_ = self.__dict__.setdefault("_key_worn", {})
            name_ = self._door_key(kt_[0], kt_[1])
            if name_ and (tuple(kt_[0]), kt_[1]) not in kw_:
                kw_[(tuple(kt_[0]), kt_[1])] = time.time()
                self.log(f"The {name_} has to be worn to use it — putting it on")
                self.send(f"eq {name_}")
                # (hunt 12-20 errands: and what it replaced goes back on once the door's unlocked — the amulet crumbled
                #  in the lock and omniv1's phoenix feather sat in the pack, neck empty, 40+ minutes)
                try:
                    from .itemspells import ready_around
                    g_ = (getattr(self.s.world, "gear", None) or {}).get(kt_[2])
                    rd_ = ready_around(self.s.world, g_, "\0", st.carrying or "") if g_ else []
                    back_ = rd_[rd_.index("\0") + 1:] if "\0" in rd_ else []
                    self._key_wear_back = (back_, tuple(kt_[0]), kt_[1], time.time()) if back_ else None
                except Exception:
                    self._key_wear_back = None
                self._lock_tries.pop(kt_[1], None)
                if st.room and tuple(st.room) == tuple(kt_[0]):
                    self._locked_dir = kt_[1]
                    self._door_wait_until = time.time() + 1.5
            return
        if kt_ and low.strip() == "your command had no effect." and time.time() - kt_[3] < 4:
            # our 'use <key> <dir>' at a locked door did nothing: the wrong side for that key (12-12 report) —
            # remember it, and the next try at this door is a bash / pick
            self._key_try = None
            kb_ = getattr(self, "_key_wear_back", None)
            if kb_ and (kb_[1], kb_[2]) == (tuple(kt_[0]), kt_[1]):
                self._key_wear_back = None           # (review 12-20: the worn key is a dud here — put back what it
                for c_ in kb_[0]:                    #  replaced now; the door's bashed / picked)
                    self.send(c_)
            self._note_key_dud(kt_[0], kt_[1], kt_[2])
            self._lock_tries.pop(kt_[1], None)
            (self.__dict__.setdefault("_lock_keys", {})).pop((kt_[0], kt_[1]), None)
            if st.room and tuple(st.room) == tuple(kt_[0]) and not self._locked_dir:
                self._locked_dir = kt_[1]
                self._door_wait_until = 0
            return
        lc_ = getattr(self, "_last_cmd", None) or ("", False)
        said_ = re.match(r'^you say "(.+)"$', low.strip())
        loc_ = (self.cfg.locate_cmd or "").strip().lower()
        if loc_ and str(lc_[0]).strip().lower() == loc_ and (low.strip() in ("your command had no effect.", "huh?") or
                                                             (said_ and said_.group(1).strip() == loc_)):
            # (bug hunt 2026-11-29, stock boards: no 'pro' there — its 'no effect' came back within 5 s of a step
            #  and was read as the step failing: move queue cleared, a good learned exit forgotten.) Twice, and the
            #  board never gave a room number: it has no 'pro' — off for the session, a Rego too
            self._locate_noeffect = getattr(self, "_locate_noeffect", 0) + 1
            if self._locate_noeffect >= 2 and not st.locate_ok and not getattr(self, "_no_locate", False):
                self._no_locate, self._locate_failed = True, 3
                self.log(f"This board has no '{loc_}' (room number) — going by the room tracker")
            self._last_cmd = ("", False)
            return
        if re.match(r"^abil\b", str(lc_[0]).strip().lower()) and low.strip() in ("your command had no effect.", "huh?"):
            # (hunt 12-06 stock_sim: a board with no 'abil' - its 'no effect' came within 5 s of a path step and read
            #  as the step failing: 'the path thinks this is another room', a 'pro' that can't answer, and once
            #  'Stopped: lost and no route back to the path' on a stock party loop)
            self._abil_noeffect = getattr(self, "_abil_noeffect", 0) + 1
            self._last_cmd = ("", False)
            return
        # (0.8.202, Wayfarer: with fast talk on, a room command that isn't one here comes back as speech —
        #  'You say "go hole"' — the same as talk-slow's 'Your command had no effect.')
        if self.walking and self.path and (low.strip() == "your command had no effect." or
                                           (said_ and said_.group(1).strip() == str(lc_[0]).strip().lower())) \
                and not lc_[1] and not self._knocked_down_now() \
                and time.time() - getattr(self, "_step_sent_at", 0) < 5 \
                and time.time() - getattr(self, "_macro_at", 0) >= 4 \
                and time.time() - max((getattr(self, "_buff_cast", None) or {}).values(), default=0) >= 4:
            # (0.8.224, real logs — 40 false 'pro' checks: a bless sent with the step said it, not the step)
            # (0.8.200: and only when the last thing we sent wasn't an attack or a spell. Paradigm says it, too, for
            # an attack on a monster a party member has just killed, a spell that can't go, a 'break' or a 'bash'
            # at a wall — MudPlay's notes. Arriving and swinging at the party's kill read as "wrong room".)
            # (not right after a swap line: Miserable PVE's post-meditate 'eq pho' with the feather already on said
            # it, and every rest counted as knocked off the path — 7 in 5 min stopped the loop, Dan, 2026-11-05)
            # a room's own command ('go hole') that does nothing: we're not in the room the path thinks — a text
            # exit doesn't fail at random (Dan, 2026-10-30: 'go hole' over and over in 2/193, a look-alike of 2/487)
            st.pending.clear()
            self._expect_seq = None
            if self.pilot.on():
                self.pilot.trusted = None
            if self.locate_now("the path's command had no effect"):
                self.log("'Your command had no effect.' — the path thinks this is another room; checking where we are")
            self._drop_bad_learned()
        if self.walking and self.path and low.strip() == "your command had no effect." \
                and time.time() - getattr(self, "_step_sent_at", 0) < 5 and not getattr(self, "_chance_need", None):
            # a '(Chance)' step that needs an item ('dig grave' needs a shovel): "no effect" = the item's gone (the dig
            # takes the shovel now and then) — read the pack; _resend_guard decides (m12 #4: dug on, grave to grave)
            k_ = self._resends[0] if self._resends else None
            cx_ = self._chance_exit(k_[0], k_[1]) if (k_ and k_[0]) else None
            nd_ = self.s.world.exit_need(cx_) if cx_ is not None else None
            need_ = ([nd_[0]] if nd_ else []) + (self._opener_items(cx_) if cx_ is not None else [])
            if need_:                                # (MME: 'dig grave' is a text exit whose req items has the shovel)
                self._chance_need = {"seq": st.inv_seq, "t": time.time(), "num": need_[0], "move": k_[1]}
                self.send("i")
        ac_ = getattr(self, "_attack_cmd", None)
        if said_ and ac_ and said_.group(1).strip() == str(ac_[0]).strip().lower() and time.time() - ac_[1] < 5:
            # (0.8.202, Wayfarer: 'You say "bash wizard"' — the game took the attack as speech: blind, or no such
            #  target here. Don't swing again blind every few seconds — back off (longer each time) and look again)
            self._melee_on = False
            self._atk_refused = getattr(self, "_atk_refused", 0) + 1
            self._attack_backoff_until = time.time() + min(30, 5 * self._atk_refused)
            st.need_refresh = True
            if self.ready("atk_said_note", 20):
                self.log(f"'{ac_[0]}' came out as speech — the game didn't take the attack; looking again first")
        if "*combat engaged*" in low:
            self._atk_refused = 0
        if self.walking and self.path and st.room and time.time() - getattr(self, "_action_sent_at", 0) < 6 and \
                self.ACT_FAIL_RE.search(low):
            # (Dan, 12-14, the necromancer walk: 'clear rubble' at 9/1012 → "After much sweat and trouble, you fail to
            #  unblock the entrance." — it works now and then. The 'no exit' after it isn't a wall: try again)
            self._act_failed = (st.room, time.time(), text.strip()[:80])
        if self.walking and self.path and not st.in_combat and re.match(r"^you don'?t see .+ here", low) \
                and time.time() - getattr(self, "_action_sent_at", 0) < 4:
            # 'ask sphinx fire' → "You don't see sphinx fire here": the path's room action is for a room
            # we're not in. Find out where we are instead of asking again and again
            if self.locate_now("path action target missing"):
                self.log(f"'{text.strip()}' — the path thinks this is another room; checking where we are")
            self._drop_bad_learned()
        if "dimly lit" in low:
            self._dim_at = time.time()
        if re.match(r"^nothing happens\.?$", low.strip()) and time.time() - getattr(self, "_dig_at", 0) < 5:
            # after 'dig': no spade to dig with (Dan) — read the inventory; _dig_out_of_spades decides
            self._dig_nothing = getattr(self, "_dig_nothing", 0) + 1
            if not getattr(self, "_dig_check", None):
                self._dig_check = {"seq": self.st.inv_seq, "t": time.time()}
                self.send("i")
        elif re.match(r"^you (?:dig|found|find|unearth|uncover)\b", low.strip()):
            self._dig_nothing = 0
        if "dig up the ground" in low:
            self._dig_result_at = time.time()        # this dig went off (one a round): the next can go now
        if time.time() - getattr(self, "_dig_at", 0) < 12:
            self._dig_monster_line(text)
        if self._opening_dir and re.search(r"\b(?:is|are|was|were)\s+not\s+locked|wasn'?t locked|isn'?t locked", low):
            # "The gate was not locked." — it's shut, not locked: open it and go, don't keep picking/bashing
            # (Dan: three 'pick west' on an unlocked gate, then a bash that cost HP)
            d_ = self._opening_dir
            self._locked_dir = None
            self._lock_tries.pop(d_, None) if hasattr(self, "_lock_tries") else None
            self._opening_dir = d_
            self.send(f"open {DIR_WORDS.get(d_, d_).lower()}")
            self._door_wait_until = time.time() + 2.5
        elif self._opening_dir and re.search(r"\b(is|are) locked\b|\blocked\.", low):   # (not "blocked." — loopsD D1)
            self._locked_dir = self._opening_dir
            self._door_wait_until = 0
        kb_ = getattr(self, "_key_wear_back", None)
        if kb_ and (time.time() - kb_[3] > 60 or re.search(r"^you (?:successfully )?unlock(?:ed)? (?:the )?(?:door|lock)",
                                                           low)):
            self._key_wear_back = None
            # the worn key did its job: what it replaced goes back on — and also when it never did (review 12-20: the
            # door didn't unlock in the minute, the amulet stayed on and the feather stayed in the pack for good)
            for c_ in kb_[0]:
                self.send(c_)
        if re.search(r"^you (?:successfully )?(?:unlock(?:ed)?|pick(?:ed)?) (?:the )?(?:door|lock)", low):
            # unlocked is not open — after a key OR a pick the door still has to be opened (Dan); the pyramid key
            # door said "You successfully unlocked the door.", then 'w' got "The door is closed!" and the key was
            # gone. The next try at this door is 'open'. (A bashed door is open.)
            uc = getattr(self, "_unlock_cmd", None)
            # the door the last key/pick command named wins (a player's 'use white key s' after the bot's own
            # 'pick north' a while back got 'open north' — 12-08 report)
            d_ = (uc[0] if uc and time.time() - uc[1] < 15 else None) or self._opening_dir or                 getattr(self, "_pre_door_dir", None)
            if d_ and st.room:
                self._key_done = (st.room, d_, time.time(), True)      # the path's 'use … key' is done, open sent
                # open it now, before the step (Dan: 'pick east', 'e' → "The door is closed!", then 'open east')
                self._unlocked = None
                self._locked_dir = None
                self._opening_dir = d_
                self.send(f"open {DIR_WORDS.get(d_, d_).lower()}")
                self._door_wait_until = time.time() + 2.5
        if self._opening_dir and re.search(r"^you (?:open|bashed|bash .* open)|"
                                           r"(?<!attempt to )bash(?:ed|es)? the door (?:open|to the)|"
                                           r"the door (?:is|swings|bursts) open|"
                                           r"the door is now open|(?:is|was) already open|that is not a door|isn't closed",
                                           low):
            # the door's open (you, or a partner bashing it): walk through — no 'open' again first. (Live 12-20, stock
            # board: "You see X attempt to bash the door to the south." — a failed bash — counted as open, and the
            # real "You see X bash the door…" then changed nothing; the answer to 'open' there is "The door was
            # already open." — the leader sent 'open south' every 3 s for 45 s with the door open until Dan walked)
            self._door_wait_until = 0
            self._opened = (self.st.view_seq, self._opening_dir)
            self._opened_at = time.time()
            self._door_open_dir = self._opening_dir
        elif self._opening_dir and re.search(r"attempts? to (?:bash|pick).* fail|you fail(?:ed)? to (?:pick|bash)|"
                                             r"your (?:attempts?|efforts?) .*fail", low):
            self._door_wait_until = 0
            self._locked_dir = self._opening_dir          # still shut: next try (pick / bash)
        if low.strip() == "*combat off*":
            # a fight's over: the next one waits for the party again (Revolution, 2026-10-30: the party opened
            # on the first monster, then he opened every next one in the room himself)
            ac = getattr(self, "_attack_cmd", None)
            if not (ac and time.time() - ac[1] < 2):
                # (a re-attack shows *Combat Off* / *Combat Engaged* at once — Dan: that's not the fight ending, so
                #  who we've answered stays answered; otherwise two attack-last MudPilots answer each other forever)
                self._fight_over_at = self._mobs_since = time.time()
                self._al_answered = {}
                # (0.8.201, bug hunt: the swing's over too — nothing else cleared these, so fight() went on thinking
                # it was meleeing, and a later "no effect" got blamed on the monster we'd killed earlier)
                self._melee_on = False
                self._melee_target = None
                # the fight's over: nothing's swinging at us now (one that still is gets noted at its next swing)
                getattr(self, "_aggro", {}).clear()
        # attack last: a party member has started the fight — melee, a targeted spell, or an area
        # spell with no target ("Revolution makes a sweeping gesture!") all count
        if st.party and text[:1].isupper():
            nm = re.sub(r"'s$", "", text.split()[0].rstrip(",.!"))   # (rstrip("'s") made Skittles 'Skittle')
            if nm in st.party and nm.lower() != (self.cfg.my_name or "").lower() and not re.search(r"\byou\b", low):
                started = re.match(r"^\w+\s+(?:moves to attack|moves to cast|swings|attacks|hits|slashes|smashes|stabs|bashes|punches|kicks|strikes|"
                                   r"lunges|casts|fires|shoots|backstabs|crushes|cuts|pierces|whips|clubs|jumpkicks|"
                                   r"sneaks up|makes a sweeping gesture|gestures|invokes|chants|summons|calls down)", text)
                if started and re.match(r"^\w+\s+casts\b", text):
                    # (0.8.201, bug hunt: "Evolution casts cure poison on Buddy!" made Buddy re-attack, and a re-send
                    # toggles combat and costs a round — only a cast at a monster here starts a fight)
                    mc = re.search(r"\bcasts .+? (?:at|on) (?:the |an? )?(.+?)[.!]*$", text.strip())
                    on = mc.group(1).strip().lower() if mc else ""
                    if not (on and st.view and not any(on == p.lower() for p in st.party) and
                            any(sh.lower() == on or on.endswith(sh.lower()) or sh.lower().endswith(on)
                                for sh, _r in st.view.monsters)):
                        started = None
                mobs_here = st.view and any(sh.lower() in low for sh, _r in st.view.monsters)
                if started or mobs_here:
                    self._party_engaged_at = time.time()
                if started:
                    mt = re.match(r"^\w+\s+moves to attack (?:the |an? )?(.+?)[.!]*$", text.strip())
                    tgt = (mt.group(1).strip().lower() if mt else "")
                    self._member_fight = (nm, "" if tgt.startswith("everyone") else tgt, st.room, time.time())
                    if re.match(r"^\w+\s+moves to (?:attack|cast\b.*\bupon)\b", text.strip()):
                        self._member_engage_at = time.time()
                        # only an engage puts them after us: 'moves to attack' / 'moves to cast … upon' (a heal that
                        # re-arms their attack, a turn undead). A swing or a cast landing is the round going off - answering
                        # those re-sent ours every round for nothing, and 'moves to cast' went unanswered (Dan, 12-09)
                        self._attack_after_party(nm)
        for b in self.cfg.buffs or []:
            msg = (b.get("off_msg") or "").strip().lower()
            if msg and msg in low:
                self._buff_off[b.get("cast", "")] = True
                sc = getattr(self.s, "spellclock", None)
                if sc is not None:
                    sc.note()                       # a bless wore off: a spell round went off

    # ---------------------------------------------------------- loot
    LOOT_GETS_MAX = 5           # 'get's of one item per look (one 'get' takes one of a pile; few, so no burst
                                # trips a board's "Why don't you slow down")

    def loot(self) -> bool:
        st, cfg = self.st, self.cfg
        v = st.view
        # what a 'search' just turned up here: the look after it doesn't list it (still hidden), so take it from the
        # search answer (Grimor, 2026-12-02: 'You notice 356 silver nobles here.' and nothing picked it up)
        sf = getattr(st, "search_found", None)
        found = []
        if sf and v and sf["room"] == st.room and sf["t"] > getattr(self, "_search_taken", 0) \
                and time.time() - sf["t"] < 60:
            have = {n.lower() for _q, n in (v.items or [])}
            found = [(q, n) for q, n in sf["items"] if n.lower() not in have]
        if not v or not (v.items or found):
            return False
        if self._looted_seq == st.view_seq and not found:
            return False
        lw = getattr(self, "_loot_wait", None)
        if lw and lw[1] > 0 and time.time() < lw[0]:
            return False                 # earlier 'get's haven't answered yet — don't grab the same pile twice
        now = time.time()
        la = getattr(self, "_loot_asked", None)
        if la and la["room"] == st.room and now - la["t"] < 15:
            # Dan, 2026-11-07: an item 'get' that didn't take (too heavy, the weight unknown or the encumbrance
            # stale) — leave it here for a while instead of asking for it every look; the party picks it up
            for qty, name in v.items:
                if name.lower() in la["names"]:
                    self._no_item[(st.room, name.lower())] = now
                    self.log(f"Couldn't pick up the {name} — leaving it here (the party can take it)")
        self._loot_asked = None
        self._no_item = {k: t for k, t in self._no_item.items() if now - t < 300}
        wants, asked = [], {}
        lvl = st.level or cfg.char_level or 0
        never = [w.lower() for w in (cfg.loot_never or []) if w.strip()]
        in_stash = self.x.in_any_stash(st.room)
        errand_items = self.errands.wanted()
        dropped_coins, queued_w = False, 0      # queued_w: weight of the 'get's already asked for this look
        # (hunt 12-20 loot: Tank 12-20 15:49, at 57%: 'drop 2 copper farthings' for 14 silver, 'get 9 copper farthings'
        #  in the same breath, then the next look picked the 2 dropped ones straight back up. A coin this look picks up
        #  isn't dropped to make room; what is dropped is counted once (a 2nd better pile dropped the same 2 coppers
        #  again) and isn't looted back up here)
        gone = {}
        floor_coins = {coin_kind(n) for _q, n in list(v.items or []) + found} - {None}
        heavy_ = bool(st.enc and (st.enc[0] >= st.enc[1] or (cfg.coins_not_heavy and (
            st.enc[3] >= int(cfg.coins_heavy_pct or 66) or str(st.enc[2]).lower() == "heavy"))))
        floor_coins = set() if heavy_ or not cfg.loot_cash else {
            k for k in floor_coins if self.x.want_coin(k, lvl)
            and time.time() - getattr(self, "_no_coin", {}).get((st.room, k), 0) >= 300}
        if found:
            self._search_taken = sf["t"]        # asked for once; a refused 'get' isn't asked again every tick
        for qty, name in list(v.items or []) + found:
            mc = re.match(r"^corpse of (.+?)[.!]?$", name.strip(), re.I)
            if mc and cfg.recover_corpse and (cfg.my_name or "").lower() in mc.group(1).lower() \
                    and self.ready("corpse", 30):
                self.log("Your corpse is here — recovering your things")
                wants.append(f"recover corpse {mc.group(1)}")
                self._after_corpse = time.time()
                continue
            ck = coin_kind(name)
            if in_stash and ck in (cfg.stash_coins or []) and cfg.loot_cash and cfg.stash_hide \
                    and (cfg.stash_hide_cmd or "").strip() and not self.x.party_stash_here(st.room) \
                    and self.ready(f"restash_{st.room}_{ck}", 60):
                # (Grimor, 12-08: 27-30 gold crowns lay in plain sight in the stash room, lap after lap.) Hidden
                # stash doesn't show — coins you can see here are a monster's drop or a stash someone's search
                # turned up: pick them up and hide them with the rest (Dan: "pickup cash on the floor in the stash
                # room and stash that also")
                # (Grimor, 12-23: 12076 silver nobles — "You picked up 7266", then 'hide 12076' → "You don't have
                #  12076 silver nobles to hide!" and he walked off carrying 7266.) Hide what the game says we picked up
                #  (extras: PICKUP_RE → _restash); what didn't fit is picked up after, a pile at a time
                wants.append(cfg.get_cash_cmd.format(qty=qty, item=name))
                self._restash = {"room": st.room, "name": name.lower(), "t": time.time(), "qty": int(qty or 0)}
                self.log(f"Stash room: {qty} {name} lying in plain sight — picking up and hiding with the stash")
                continue
            if in_stash and (ck in (cfg.stash_coins or []) or (not ck and self.x.is_stash_item(name))):
                continue                        # never pick your own stash back up (dropped, not hidden: it IS the stash)
            if ck and cfg.loot_cash:
                if time.time() - getattr(self, "_no_coin", {}).get((st.room, ck), 0) < 300:
                    continue                    # it gave us 0 of these a moment ago (too heavy)
                if ck in gone:
                    continue                    # dropping these to make room for a better coin: not picking them up
                if st.enc and st.enc[0] >= st.enc[1] and not self.x.make_room_for(ck, qty, dict(gone), floor_coins):
                    # Evolution, 2026-11-01: 3024/3024 and still trying every pile — nothing more fits
                    if self.ready("coins_full", 300):
                        self.log(f"Not picking up coins — you're at {st.enc[0]}/{st.enc[1]} encumbrance (full)")
                    # no '@do get … gold' to the party: each MudPilot decides for itself whether it wants coins —
                    # two full followers telepathed the leader every room (Dan, 12-18: "i need this to stop")
                    continue
                if not self.x.want_coin(ck, lvl):
                    continue                    # e.g. copper after level 5, silver after 10
                if cfg.coins_not_heavy and st.enc and (st.enc[3] >= int(cfg.coins_heavy_pct or 66) or
                                                       str(st.enc[2]).lower() == "heavy")                         and not self.x.make_room_for(ck, qty, dict(gone), floor_coins):
                    # Dan, 2026-11-07: an option — coins aren't worth walking Heavy for (dropping cheaper ones for
                    # this better coin still goes ahead: that doesn't add weight)
                    if self.ready("coins_heavy", 300):
                        self.log(f"Not picking up coins — {st.enc[3]}% encumbrance, Heavy (Loot: don't pick up coins "
                                 "once I'm Heavy)")
                    continue
                drops = self.x.make_room_for(ck, qty, gone, floor_coins)
                if drops:
                    dropped_coins = True        # the encumbrance changed: read it again (0.8.201, bug hunt)
                wants += drops
                wants.append(cfg.get_cash_cmd.format(qty=qty, item=name))
                # (copper looted is counted from "You picked up N …" in gamestate — not what was asked for)
            elif not ck:
                rule = self.item_rule(name)
                if rule.get("never") or (rule.get("drop") and not rule.get("get")
                                         and name.lower() not in errand_items):
                    continue                    # ('drop' = we'd only drop it again)
                listed = cfg.auto_loot and not any(n in name.lower() for n in never) and \
                    any(w and (w.strip() == "*" or w.lower() in name.lower()) for w in cfg.loot_items)
                if not (listed or rule.get("get") or name.lower() in errand_items):
                    continue
                if listed and not rule.get("get") and name.lower() not in errand_items \
                        and self.s.chestloot.cheap(name):
                    # 0.8.201 (Dan): a shop pays next to nothing for it — not worth carrying to one (Loot: Drop
                    # cheap loot); anything with an item rule, a quest item or one MME has no price for still comes
                    if self.ready(f"cheap_{name.lower()}", 300):
                        v = self.s.chestloot.value(name) or 0
                        self.log(f"Leaving the {name} — a shop pays only {v // 100}g {v % 100}c for it")
                    continue
                n = qty
                if not (listed or rule.get("get")):
                    n = 0 if self.carried_count(name) else 1   # an errand wants one ('get' took all 10 green keys)
                    if n <= 0:
                        continue
                if rule.get("max") is not None:
                    n = min(n, max(0, rule["max"] - self.carried_count(name)))
                    if n <= 0:
                        continue                    # you have as many as you want
                if (st.room, name.lower()) in self._no_item:
                    self._party_grab(name, f"get {name}")
                    continue                    # refused a moment ago: not again every look
                fit = self.how_many_fit(name, n, queued_w)
                if fit < n:
                    if not fit:
                        self.why("too_heavy", item=name)
                        if self.ready(f"heavy_{name}", 60):
                            self.log(f"Leaving the {name} — it'd be over your encumbrance")
                        self._party_grab(name, f"get {name}")
                        continue
                    n = fit
                if "{qty}" in (cfg.get_item_cmd or ""):
                    wants.append(cfg.get_item_cmd.format(item=name, qty=n))
                else:
                    # (hunt 12-20 loot: 'get black diamond' takes ONE of "4 black diamond" — omniv2 12-19 17:14: the 3
                    #  left were read as a refused get, "Couldn't pick up the black diamond — leaving it here", then
                    #  "Too heavy for me — asked Miserable / Tommy to pick up the black diamond" with 4,000 free.
                    #  One 'get' per item, as the corpse floor grab does; a big pile: the rest on the next look)
                    n = min(n, self.LOOT_GETS_MAX)
                    wants += [cfg.get_item_cmd.format(item=name, qty=1)] * max(n, 1)
                queued_w += n * self.item_weight(name)
                if n >= qty:
                    asked[name.lower()] = name      # (took part of a pile on purpose: what's left isn't a refusal)
        self._looted_seq = st.view_seq
        if gone:
            if st.room:
                self._no_coin = {k: t for k, t in getattr(self, "_no_coin", {}).items() if now - t < 300}
                for k in gone:
                    self._no_coin[(st.room, k)] = now   # (the dropped ones aren't looted straight back up)
        if not wants:
            return False
        if dropped_coins:
            wants.append("i")                   # coins dropped: the encumbrance the next look checks is stale
        if asked:
            self._loot_asked = {"room": st.room, "t": now, "names": asked}
        self.status = "Looting"
        self._loot_wait = [time.time() + 3.0, sum(1 for w in wants if w.lower().startswith("get"))]
        for w in wants:
            self.send(w)
        self.send("")  # re-look so we see what's left
        return True

    def _party_grab(self, name, cmd) -> bool:
        """You can't carry it: a party member's MudPilot standing here picks it up ('/Buddy @do get platinum
        bracers' — Dan, 2026-11-07). The strongest first; one at a time, 20 s apart, each asked once per pile."""
        st, cfg = self.st, self.cfg
        if not st.party or not st.room:
            return False
        now = time.time()
        ga = self._grab_asked = {k: g for k, g in getattr(self, "_grab_asked", {}).items() if now - g["t0"] < 300}
        g = ga.setdefault((st.room, name.lower()), {"t0": now, "t": 0, "who": set()})
        if now - g["t"] < 20:
            return False
        try:
            peers = {p.lower() for p in self.s.partysync.peers}
            info = {n.lower(): d for n, d in self.s.partysync.info().items()}
        except Exception:
            peers, info = set(), {}
        me = (cfg.my_name or "").lower()
        here_ = {p.split()[0].strip(".,").lower() for p in ((st.view.players if st.view else []) or []) if p.split()}
        helpers = [n for n in (st.party or {}) if n.lower() != me and n.lower() in peers and n.lower() in here_
                   and n.lower() not in g["who"]]
        if not helpers:
            return False
        n = max(helpers, key=lambda h: int((info.get(h.lower()) or {}).get("str") or 0))
        g["t"] = now
        g["who"].add(n.lower())
        self.send(f"/{n} @do {cmd}")
        self.log(f"Too heavy for me — asked {n} to pick up the {name}")
        return True

    # ---------------------------------------------------------- per-item rules, weight
    def item_rule(self, name) -> dict:
        """Loot tab → Item rules, one per line, pMUD-style:
            rope and grapple: max 1        — pick up till you have one
            broadsword: drop                — never keep it (drops it if it's in your pack)
            silver dagger: get, max 3       — always pick up, up to 3
            iron key: keep 1                — never drop or sell the last one
            rusty dagger: never             — never pick it up"""
        rules = getattr(self, "_rules_cache", None)
        from .gamerules import eff
        src = tuple(eff(self.cfg, "item_rules"))
        if not rules or rules[0] != src:
            parsed = {}
            for ln in src:
                if ":" not in ln:
                    continue
                item, spec = ln.split(":", 1)
                d = {}
                for part in re.split(r"[,;]", spec):
                    p = part.strip().lower()
                    m = re.match(r"^(max|keep)\s+(\d+)$", p)
                    if m:
                        d[m.group(1)] = int(m.group(2))
                    elif p in ("get", "drop", "never", "stash"):
                        d[p] = True
                if item.strip():
                    parsed[item.strip().lower()] = d
            rules = self._rules_cache = (src, parsed)
            self._rule_memo = {}
        # (perf, 2026-11-29: drop_unwanted asks for every pack item on every tick — the rule lookup and the junk-list
        #  check are kept per name until the rules change; _junk_kept is still asked every time)
        memo = getattr(self, "_rule_memo", None)
        if memo is None:
            memo = self._rule_memo = {}
        hit = memo.get(name)
        if hit is None:
            low = (name or "").lower()
            base = re.sub(r"^(?:\d+\s+|an?\s+|the\s+|some\s+)", "", low)
            rule = next((rules[1][k] for k in (low, base, base.rstrip("s")) if k in rules[1]), None)
            from .junk import is_junk
            nm_ = re.sub(r"\s*\([^)]*\)\s*$", "", base)
            hit = memo[name] = (rule, nm_, is_junk(nm_))
            if len(memo) > 5000:
                memo.clear()
        if hit[0] is not None:
            return hit[0]
        if getattr(self.cfg, "drop_default_junk", False):
            nm_ = hit[1]
            if hit[2] and not self._junk_kept(nm_):
                return {"drop": True}            # the usual junk (Loot: Drop the usual junk) — your own rule wins
        return {}

    def _junk_kept(self, name) -> bool:
        """0.8.227.19 (economy bug hunt): the usual junk is only a default — never something this character uses or
        asks for by name: worn (this session, or the saved last_worn), a gear mode's item, a rest/meditate swap line,
        the backstab/main weapon, the Loot list (by name, not '*'), Stash these, the sell or restock list, or an
        errand's item. (MiserablePVE's Meditate gear mode wears a silver bracelet: the junk list would drop it from the
        pack after every meditate; a Loot-list 'diamond' was never picked up.)"""
        cfg = self.cfg
        n = (name or "").strip().lower()
        names = set(getattr(self, "_seen_worn", None) or ()) | {x.lower() for x in (cfg.last_worn or []) if x}
        for slots in (cfg.gear_modes or {}).values():
            for v in (slots or {}).values():
                names |= {x.lower() for x in ([v] if isinstance(v, str) else (v or [])) if x}
        names |= {(getattr(cfg, k, "") or "").lower() for k in ("backstab_weapon", "main_weapon")}
        for lst in (cfg.loot_items, cfg.stash_items, cfg.auto_sell_items):
            names |= {w.strip().lower() for w in (lst or []) if w.strip() and w.strip() != "*"}
        try:
            from .shoptrips import buy_rules
            names |= {i.lower() for i, _k, _u in buy_rules(cfg.auto_buy or "")}
            names |= set(self.errands.wanted())
        except Exception:
            pass
        if n.rstrip("s") in {x.strip().rstrip("s") for x in names if x}:
            return True
        swaps = " ".join(getattr(cfg, k, "") or "" for k in ("pre_rest_cmd", "post_rest_cmd", "pre_med_cmd",
                                                              "post_med_cmd")).lower()
        return bool(swaps) and bool(re.search(r"(?<![\w-])" + re.escape(n) + r"(?![\w-])", swaps))

    def carried_count(self, name) -> int:
        from .gamestate import parse_item_list
        low = (name or "").lower().rstrip("s")
        # (12-11 report: 'black star key: get, max 1' went to 5 — keys are listed on their own line, "You have the
        #  following keys: orange key, 3 black star key", not in st.carrying, so a key always counted 0)
        return sum(q for txt in (self.st.carrying, getattr(self.st, "keys", "")) for q, n in parse_item_list(txt or "")
                   if re.sub(r"\s*\([^)]*\)\s*$", "", n).lower().rstrip("s") == low)

    def item_weight(self, name) -> int:
        """MME Encum of one `name` (0 = unknown)."""
        w = self.s.world
        it = w.item_names.get((name or "").lower()) or w.item_names.get((name or "").lower().rstrip("s"))
        return int((it or {}).get("encum") or 0)

    def how_many_fit(self, name, n, queued=0) -> int:
        """pMUD: check the weight before picking up (MME Encum vs your encumbrance from 'i'). Unknown → n.
        queued: weight of the 'get's already asked for in this look (0.8.201, bug hunt: two 50-weight items with 60
        free were both asked for against the same encumbrance — the second was refused and never handed on)."""
        enc = self.st.enc
        per = self.item_weight(name)
        if not enc or not per:
            return n
        room = enc[1] - enc[0] - sum(getattr(self, "_reserved_weight", {}).values()) - int(queued or 0)
        return max(0, min(n, room // per))

    # ---------------------------------------------------------- rest
    def _rest_broken_here(self) -> bool:
        """0.8.224 (Dan, logEVO): 3 rests a fight broke up in this room in the last 2 minutes — something keeps
        spawning on us (the Abandoned Temple hallway: "a fight broke it up" 6 times in 3 minutes, then a hang-up)."""
        room = tuple(self.st.room) if self.st.room else None
        now = time.time()
        rb = [(t, r) for t, r in (getattr(self, "_rest_broken", None) or []) if now - t < 120]
        self._rest_broken = rb
        return bool(room) and sum(1 for _t, r in rb if r == room) >= 3

    def _rest_elsewhere(self, mobs) -> bool:
        """Walking a loop and this is a lair (monsters spawn here)? Keep going to the next room
        without one — at most cfg.safe_rest_steps ahead — unless HP is getting low."""
        cfg, st, w = self.cfg, self.st, self.s.world
        n = int(cfg.safe_rest_steps or 0)
        if not n and self._rest_broken_here():
            n = 3                             # (0.8.224: a room that keeps breaking rests up — see _rest_broken_here)
        if getattr(self, "_danger_hp", 0):
            return False                      # resting up for a dangerous lair next: rest right here
        if not n or not self.walking or not self.path or not st.room or self._fled or st.in_combat:
            return False
        if st.max_hp and st.hp_pct() < max(30, int(cfg.rest_below_hp or 0) - 25):
            return False                      # too hurt to go looking — rest right here
        if cfg.rest_below_ma and st.max_ma and st.ma_pct() < cfg.rest_below_ma:
            return False                      # not the mana for the next room's fight: rest at your rest % (Dan,
            # 2026-11-03: PVE walked on at 37% into three crabs and was down to 129 mana)
        here = w.room(st.room)
        if not here or not (here.lair or self._rest_broken_here()):
            return False
        steps = self.path.steps
        for k in range(n):
            j = (self.idx + k) % len(steps) if steps else 0
            dest = steps[j].dest if steps else None
            r = w.room(dest) if dest else None
            nxt = steps[(j + 1) % len(steps)] if (steps and (j + 1 < len(steps) or self.loop)) else None
            if nxt is not None and nxt.flag("DONTREST"):
                continue                          # (0.8.227.57: a don't-rest room is no place to go and rest)
            if r and not r.lair:
                self.status = f"Resting in a quieter room {k + 1} step{'s' if k else ''} on"
                return True
        return False

    # rooms whose room spell hurts you every tick (12-12 report: the Black Moat / Rancid Underwater Passage, MME room
    # spell 453, ~10-15 a tick): rest and @wait holds step to a neighbour that doesn't hurt first
    HURT_MOVE_CAP = 3            # moves out of a hurting room to rest / wait, per HURT_MOVE_SECS
    HURT_MOVE_SECS = 300

    def _room_hurts(self, room=None) -> int:
        """What this room's room spell does to you each tick (0 = nothing; drowning rooms are in_deadly())."""
        room = room or self.st.room
        w = self.s.world
        if not room or not (getattr(w, "room_spells", None) or {}).get(tuple(room)):
            return 0
        try:
            return int(w.room_damage(tuple(room), self.held_items() or set()) or 0)
        except Exception:
            return 0

    def _hurt_exit(self):
        """Walking (leading, or solo) and standing in a room that hurts: (command, dest, 'on'/'back'/'') for the
        nearest neighbour that doesn't — the next room on the path first, then the one we came from, then any other
        plain exit. None = stay (followers follow; nothing near is safe; moved out HURT_MOVE_CAP times lately)."""
        st, w = self.st, self.s.world
        here = tuple(st.room) if st.room else None
        if not here or not self.walking or st.in_combat or st.pending:
            return None
        if self.x.leader() or (st.party and not self.x.leading()):
            return None                       # following someone: the leader picks where the party stands
        if not self._room_hurts(here):
            return None
        rr = w.room(here)
        if not rr:
            return None
        now = time.time()
        self._hurt_moves = [t for t in (getattr(self, "_hurt_moves", None) or []) if now - t < self.HURT_MOVE_SECS]
        if len(self._hurt_moves) >= self.HURT_MOVE_CAP:
            return None
        order = []
        steps = self.path.steps if self.path else []
        if steps:
            k = self.idx if 0 <= (self.idx or 0) < len(steps) else 0
            nxt = next((steps[(k + i) % len(steps)] for i in range(len(steps))
                        if getattr(steps[(k + i) % len(steps)], "room", None) == here), None)
            if nxt is not None and getattr(nxt, "dest", None):
                order.append((tuple(nxt.dest), "on"))
        prev = next((r for r in reversed(list(st.history)[:-1]) if r != here), None) if st.history else None
        if prev:
            order.append((tuple(prev), "back"))
        deadly = {n.lower() for n in (getattr(self.cfg, "deadly_rooms", None) or [])}
        exits = list(rr.exits.values())
        for ex in exits:
            order.append((tuple(ex.to) if ex.to else None, ""))
        seen = set()
        for dest, how in order:
            if not dest or dest in seen or dest == here:
                continue
            seen.add(dest)
            ex = next((e for e in exits if e.to and tuple(e.to) == dest and e.kind == "normal"), None)
            if ex is None or self._room_hurts(dest):
                continue
            dr = w.room(dest)
            if dr is not None and (getattr(dr, "name", "") or "").lower() in deadly:
                continue
            return ex.dir.lower(), dest, how
        return None

    def _step_out_of_hurt(self, why) -> bool:
        """Step out of a hurting room before resting / waiting there (see _hurt_exit). True = the move went out."""
        out = self._hurt_exit()
        if out is None or not self.ready("hurt_move", 3):
            return False
        cmd, dest, how = out
        dr = self.s.world.room(dest)
        name = getattr(dr, "name", "") or f"{dest[0]}/{dest[1]}"
        self._hurt_move_at = time.time()
        self._hurt_moves.append(self._hurt_move_at)
        self.log(f"This room hurts (~{self._room_hurts()} a tick) — stepping "
                 + ({"on": "on ", "back": "back "}.get(how, "")) + f"{DIR_WORDS.get(cmd.upper(), cmd)} to {name} to {why}")
        self.status = f"Stepping out of a room that hurts to {why}"
        self.send(cmd)
        return True

    def idle_regen(self, mobs, why=None):
        """Standing around waiting on the party anyway? Then rest or meditate — whichever is lower,
        HP or mana — unless both are full. Getting up again is automatic when we walk on."""
        st, cfg = self.st, self.cfg
        if not st.in_combat and not mobs and self._step_out_of_hurt("wait"):
            return                  # held in a room whose spell hurts every tick: wait next door (12-12)
        if not cfg.auto_rest:
            return                  # Rest is off: no resting at all — not while waiting, not with the party
        if st.resting or st.in_combat or (mobs and cfg.auto_combat) or not st.max_hp or self._sneak_passing_here():
            return
        if time.time() < getattr(self, "_no_rest_until", 0):
            return                  # you pressed Stop: not sitting back down for a bit
        hp = st.hp_pct()
        ma = st.ma_pct() if st.max_ma else 100
        if hp >= 100 and ma >= 100:
            return
        if "route warning" in (getattr(self, "holds", None) or {}):
            return                  # (12-22: sat down at HP 100% / mana 97% for the 10 s dangerous-route prompt, logged
                                    #  as 'waiting on the party', and was still sitting when the walk went on)
        if not self.ready("idle_regen", 6):
            return
        medi = cfg.use_meditate and ma < hp and (cfg.meditate_cmd or "").strip()
        self._idle_rest, self._idle_rest_over = True, False
        hold = self.s.remote.holding()
        self._rest_reason = why or (f"waiting on {self.s.remote.hold_text(hold)}" if hold else "waiting on the party")
        self.status = ("Meditating" if medi else "Resting") + " while we wait"
        # the rest/meditate gear goes on for these too — unless we're already over 'rest until': then the next tick
        # calls it rested, swaps the gear straight back and stands us up, and 6 s later it all starts again
        # (0.8.208: Miserable PVE swapped 4 rings/capes on and off every 6 s while waiting on Buddy — Dan, 2026-11-19)
        # 0.8.224 (Dan): no gear swap at all for these — they're short and the party walks on any second (Miserable
        # PVE's regen set on and off for every wait; once the game said "slow down"). A real rest swaps as usual
        self.send(cfg.meditate_cmd if medi else cfg.rest_cmd)

    def _shortfall(self):
        """How far below 'rest until' HP and mana still are (in %, 0 = there)."""
        st, cfg = self.st, self.cfg
        hp = max(0.0, cfg.rest_until_hp - st.hp_pct()) if st.max_hp else 0.0
        ma = max(0.0, cfg.rest_until_ma - st.ma_pct()) if (st.max_ma and cfg.rest_below_ma) else 0.0
        return hp, ma

    # ---------------------------------------------------------- smart resting
    def _medi_first(self) -> bool:
        """Dan, 12-16: "for healers it doesn't make sense to rest, it's more efficient to meditate and heal" — Heal &
        rest → 'Meditate first': while mana isn't full, sit down to meditate even when it's HP that's low; the usual
        out-of-fight heals (Heal & rest, 'resting / walking, MA %') turn the mana into HP. Mana full and still short
        of 'Rest until HP' → rest."""
        cfg = self.cfg
        return bool(getattr(cfg, "meditate_first", False) and (cfg.meditate_cmd or "").strip() and self.st.max_ma)

    def _smart_act(self, dh, full, mobs):
        """Smart resting's next step ('heal' / 'rgen' / 'meditate' / 'rest'), or None for the usual rules."""
        st, cfg = self.st, self.cfg
        if not cfg.smart_rest or st.in_combat or mobs or not st.max_hp or not st.max_ma or self._fled                 or st.hp is None or st.ma is None:
            return None
        tgt_hp = 100 if full else max(cfg.rest_until_hp, dh)
        tgt_ma = 100 if full else (cfg.rest_until_ma if cfg.rest_below_ma else 0)
        act = self.smart.next_action(st.hp, st.max_hp, st.ma, st.max_ma, tgt_hp, tgt_ma)
        line = int(cfg.heal_min_ma_rest or 0)
        if act == "heal" and line and 100 * st.ma < line * st.max_ma and st.hp_pct() >= 30:
            # (12-11, Dan: "heal while resting above 70% or 60% and save the rest to heal during combat") — smart
            # resting's heal keeps to Heal & rest → "resting / walking, MA %" like every other heal: the usual resting
            return None
        return act

    def _smart_cast(self, act) -> bool:
        """Cast the heal / regeneration smart resting picked (one a round). True = this tick is used."""
        cfg = self.cfg
        cmd = cfg.heal_cmd if act == "heal" else cfg.hp_regen_cmd
        if not cmd or not self.slot_free() or not self.ready("smart_cast", 3):
            return True
        p = self.smart.last_plan or {}
        self.status = (f"Smart rest: {'healing' if act == 'heal' else 'regeneration'} — {p.get('name', '')}, "
                       f"~{p.get('secs', 0):.0f} s (resting ~{p.get('rest_secs', 0):.0f} s)")
        sig = (p.get("name"), act)
        if getattr(self, "_smart_said", None) != sig:
            self._smart_said = sig
            self.log(self.status)
        if act == "rgen":
            self.smart.cast_rgen()
        self.send(cmd)
        return True

    def _up_on_tick(self) -> bool:
        """A regen tick just landed and left us a sliver short of 'rest until' — less than half
        of what a tick gives. Get up now rather than sit through a whole extra tick for 1-2%."""
        cfg, rc = self.cfg, self.regen
        if not cfg.rest_up_on_tick or not rc.learned or not rc.just_ticked() or getattr(self, "_rest_full", False):
            return False
        if self.st.hp_pct() < cfg.rest_below_hp:
            return False                       # never get up still in the danger zone
        if cfg.rest_below_ma and self.st.max_ma and self.st.ma_pct() < cfg.rest_below_ma:
            return False                       # (0.8.225, logs: nor under the mana line — we'd sit straight back down,
                                               #  with a full gear swap each way: 186 times on PVE in a day)
        need_hp, need_ma = self._shortfall()
        dh = getattr(self, "_danger_hp", 0) if self.walking else 0
        if dh and self.st.max_hp:
            # (hunt 12-06 evening_logs: 'Danger ahead — resting to 100% HP' got up at 93% on the tick, gear back on,
            #  then sat straight back down for the same lair — 3 full regen-gear swaps in 20 s, PVE 14:19)
            need_hp = max(need_hp, dh - self.st.hp_pct())
        g_hp, g_ma = rc.gain("hp"), rc.gain("ma")
        if (need_hp and (not g_hp or need_hp > g_hp / 2)) or (need_ma and (not g_ma or need_ma > g_ma / 2)):
            return False
        self._rest_end = (f"up on the tick ({need_hp:.0f}% HP / {need_ma:.0f}% mana short; "
                          f"saved ~{rc.period:.0f} s)")
        self._uptick_said = rc.last_tick              # (0.8.225, #29: the rest's own summary line says it — 1,466 a day)
        return True

    def _topoff_one_more(self) -> bool:
        """'Rest until' reached on a tick, and one more tick would fill us right up: take it — it
        saves a whole separate rest (sitting down, waiting for the first tick) later. Solo only:
        a party shouldn't wait on our top-off."""
        cfg, st, rc = self.cfg, self.st, self.regen
        if not cfg.rest_smart_full or not rc.learned:
            return False
        tp = getattr(self, "_topoff", None)
        if tp:
            if time.time() < tp:
                self.status = "Resting — one more tick tops us off"
                return True
            self._topoff = None
            return False
        if getattr(self, "_topoff_used", False):
            return False
        if not rc.just_ticked() or [n for n in st.party if n.lower() != (cfg.my_name or "").lower()]:
            return False
        if st.view and st.view.monsters or self.s.remote.holding():
            return False
        g_hp, g_ma = rc.gain("hp"), rc.gain("ma")
        miss_hp = 100 - st.hp_pct() if st.max_hp else 0
        miss_ma = (100 - st.ma_pct()) if st.max_ma else 0
        if (miss_hp <= 0 or miss_hp > g_hp) and (miss_ma <= 0 or miss_ma > g_ma):
            return False                       # already full, or one tick won't get there
        if (miss_hp > g_hp * 1.05 and miss_hp > 0) or (miss_ma > g_ma * 1.05 and miss_ma > 0):
            return False
        # wait for the tick of the stat that's short, not the fastest one (0.8.227, Dan: PVE sat at 100% HP / 86%
        # mana — HP ticks every ~5 s meditating, mana every ~15-30 s, so it waited 7 s and got nothing). A tick
        # that far off isn't worth standing around for: up and walking.
        wait = max([p for k, miss in (("hp", miss_hp), ("ma", miss_ma)) if miss > 0
                    for p in [rc.stat_period(k) or rc.period]] or [rc.period])
        if wait > self.TOPOFF_MAX_WAIT:
            return False
        self._topoff = time.time() + wait + 2
        self._topoff_used = True
        self._rest_end = "topped off on one more tick"
        return True

    TOPOFF_MAX_WAIT = 10      # seconds: a top-off tick due later than this isn't waited for
    DONTREST_MARGIN = 12      # seconds: up and gone this long before the room's monsters are due back

    def _dontrest_window(self, mobs) -> bool:
        """A don't-rest room we can still rest in for a while: how long depends on how fast the room fills back up
        (Dan, 2026-11-20: "sometimes they need to leave immediately, sometimes it's a 90 second regen and he can
        safely rest for 80 seconds before moving 1 room"). From the lair clock's refill time — the earliest it's
        been seen stocked again, if that's sooner — counted from when it was cleared this visit, less
        DONTREST_MARGIN. A room with no refill time learned yet: no resting, as before."""
        st, now = self.st, time.time()
        room = st.room
        if not room or mobs or st.in_combat:
            self._dr_clear = None
            return False
        clr = getattr(self, "_dr_clear", None)
        if not clr or clr[0] != room:
            clr = self._dr_clear = (room, now)
        lc = self.s.lairclock
        est = lc.estimate(room)
        if est is None:
            return False
        try:
            soonest = min((x[0] for x in lc.data.get(lc.key(room), {}).get("s", []) if x[1]), default=est)
        except Exception:
            soonest = est
        left = min(est, soonest) - self.DONTREST_MARGIN - (now - clr[1])
        if left <= 0:
            if st.resting and self.ready("dr_window_said", 20):
                self.log(f"Don't-rest room: monsters due back in {self.DONTREST_MARGIN} s — moving on")
            return False
        if not st.resting and self.ready("dr_window_said", 20):
            self.log(f"Don't-rest room, but it takes ~{min(est, soonest):.0f} s to fill — resting up to {left:.0f} s")
        return True

    # sitting down on the server's mana tick (0.8.228, PVE traces 2026-11-28/29: the tick is server-wide every 30 s;
    # a mana rest sat down ~10 s before it for nothing, and ~35 ticks an hour landed walking: +160 instead of +235)
    TICK_LEAD = 2.0         # seconds: sit down this long before the tick (gear swap ~0.4 s; ≥1 s down = the full tick)
    TICK_LATE = 0.8         # closer than this it's too late to sit for it: let it land walking, sit for the next one
    TICK_MEDI_BAND = 10     # one-tick meditate up to this many % over 'rest below' mana

    def _tick_ok(self, mobs):
        """Seconds to the server's mana tick when the walker may time a sit-down to it, else None."""
        cfg, st = self.cfg, self.st
        if not getattr(cfg, "rest_on_tick", True) or not self.walking or mobs or st.in_combat or not st.max_ma                 or not cfg.rest_below_ma or self._swap or getattr(self, "_rest_begun", False):
            return None
        if self.in_deadly() or self.hurrying() or self._rushing() or time.time() < getattr(self, "_no_rest_until", 0):
            return None
        return self.regen.srv_next_in()

    def _tick_wait(self, mobs):
        """Mana's under the rest line but HP is fine and nothing's here: seconds to keep walking before sitting down
        just ahead of the tick — None = sit down now (no beat known, too little mana to meet a fight, tick's close)."""
        st, cfg = self.st, self.cfg
        if not getattr(cfg, "rest_on_tick_walk", False):
            return None
        n = self._tick_ok(mobs)
        if n is None or self.TICK_LATE <= n <= self.TICK_LEAD:
            return None
        sp = self.s.spellbook.find((cfg.multi_spell or "").strip()) if (cfg.multi_spell or "").strip() else None
        cost = int((sp or {}).get("ManaCost", 0) or 0) or 3 * self.cheapest_attack_cost()
        floor = max(cfg.rest_below_ma / 2, 100.0 * (2 * cost + int(self.cfg.spell_mana_reserve or 0)) / st.max_ma)
        if st.ma_pct() < floor:
            return None                        # too low to meet a room of monsters on the way: sit now
        return (n if n > self.TICK_LEAD else n + self.regen.srv_period) - self.TICK_LEAD

    def _tick_medi(self, mobs) -> bool:
        """Over the rest line but not by much, nothing here, the tick's ~2 s off: meditate for that one tick (a
        meditated tick in the regen gear gives ~+235, walking ~+160) and get up on it. Solo only — a party would be
        told @wait for every one. True = sitting down."""
        cfg, st = self.cfg, self.st
        if not cfg.use_meditate or not (cfg.meditate_cmd or "").strip():
            return False
        if [n for n in st.party if n.lower() != (cfg.my_name or "").lower()]:
            return False
        ma = st.ma_pct()
        if ma > cfg.rest_below_ma + self.TICK_MEDI_BAND or st.hp_pct() < cfg.rest_below_hp:
            return False
        g = self.regen.srv_tick_gain("rest")
        if not g or 100.0 * (st.max_ma - st.ma) < 50.0 * g:
            return False                       # most of a meditated tick wouldn't fit under max mana
        if self._step_flag("DONTREST"):
            return False
        n = self._tick_ok(mobs)
        if n is None or not (self.TICK_LATE <= n <= self.TICK_LEAD) or not self.ready("tick_medi", 15):
            return False
        now = time.time()
        self._tick_rest = (now, now + n + 4)
        self._topoff_used, self._topoff, self._rest_end, self._idle_rest = False, None, None, False
        self._idle_rest_over = False
        self._rest_reason = f"one regen tick ({ma:.0f}% mana)"
        self.status = "Meditating for the regen tick"
        self._begin_swap("med")
        self.send(cfg.meditate_cmd)
        return True

    def _under_rest_line(self) -> str:
        """'HP 41%' / 'mana 22%' when we're under a rest trigger (Rest below HP / MA %), else ''."""
        st, cfg = self.st, self.cfg
        if st.max_hp and st.hp_pct() < cfg.rest_below_hp:
            return f"HP {st.hp_pct():.0f}% is under 'Rest below HP' ({cfg.rest_below_hp}%)"
        if cfg.rest_below_ma and st.max_ma and st.ma_pct() < cfg.rest_below_ma:
            return f"mana {st.ma_pct():.0f}% is under 'Rest below MA' ({cfg.rest_below_ma}%)"
        return ""

    HEAL_LAND_SECS = 2.0    # our own heal this recent and HP not moved since: its result is still on the way

    def _heal_landing(self) -> bool:
        """Our own heal (or an area heal) went out a moment ago and HP hasn't moved since: its result is still on the way.
        (hunt 12-20 rest: stock Dimebag sent 'grhe', then '@wait (resting)' + 'rest' 60 ms later on the HP from before
        the heal; it landed (69% → 88%) and '@ok' went out in the same second — the leader stopped for nothing, 36
        times on 12-19/20.)"""
        h = getattr(self, "_self_heal_sent", None)
        if not h:
            return False
        if time.time() - h[0] > self.HEAL_LAND_SECS or self.st.hp != h[1]:
            self._self_heal_sent = None
            return False
        return True

    def _rest_why(self, low_hp, dh, full) -> str:
        """Why a rest is starting, as the rest log shows it. (hunt 12-20 rest: a rest our own spell stood us up from
        sits back down short of 'Rest until' — the log said "HP below 70% (90%)" / "mana below 60% (62%)": a reason the
        numbers next to it contradicted. The % is rounded down, so 59.6% isn't shown as "below 60% (60%)".)"""
        st, cfg = self.st, self.cfg
        hp = st.hp_pct() if st.max_hp else 100.0
        ma = st.ma_pct() if st.max_ma else 100.0
        if full:
            return "auto-tune: topping up before a trial"
        if self._fled:
            return "ran from a fight"
        if low_hp and hp < cfg.rest_below_hp:
            return f"HP below {cfg.rest_below_hp}% ({math.floor(hp)}%)"
        if low_hp and dh:
            return f"danger ahead: resting to {dh:.0f}% HP"
        if cfg.rest_below_ma and st.max_ma and ma < cfg.rest_below_ma:
            return f"mana below {cfg.rest_below_ma}% ({math.floor(ma)}%)"
        if low_hp:
            return f"HP short of 'Rest until' {cfg.rest_until_hp}% after our own spell ({math.floor(hp)}%)"
        return f"mana short of 'Rest until' {cfg.rest_until_ma}% after our own spell ({math.floor(ma)}%)"

    def _under_kinds(self) -> frozenset:
        """Which rest lines we're under right now: {'hp', 'ma'} (Rest below HP / MA %)."""
        st, cfg = self.st, self.cfg
        out = set()
        if st.max_hp and st.hp_pct() < cfg.rest_below_hp:
            out.add("hp")
        if cfg.rest_below_ma and st.max_ma and st.ma_pct() < cfg.rest_below_ma:
            out.add("ma")
        return frozenset(out)

    SKIP_HOLD_SECS = 60     # a ⏩ under the rest lines: no new rest for the same reason for this long (or a fight)

    def skip_rest(self, why="you clicked ⏩", quiet=False) -> bool:
        """Get up and carry on now instead of resting up to 'Rest until' (the ⏩ next to Rest, or Rest switched off
        and back on — Dan, 12-08). A click always gets up (12-12, a player: "skip button wouldn't skip resting for
        mana" — players read ⏩ as 'get up now'): under a rest line it says so in the log and doesn't sit back down
        for that same reason until the next fight ends or SKIP_HOLD_SECS pass. Rest switched back on (quiet) still
        only skips over the lines."""
        st = self.st
        if not quiet and getattr(self.cfg, "hands_off", False):
            # (0.8.258, player report "stuck on resting to full at 100%, can't skip": Hands off was on, so nothing
            #  automatic could get up and walk — yet it said 'carrying on')
            self.log("Hands off is on — MudPilot does nothing by itself, so it can't get up and carry on. Switch Hands "
                     "off off (toolbar) to carry on")
            self.s.on_alert("Hands off is on — switch it off to carry on")
            return False
        if not quiet and getattr(self, "_route_warn_until", 0):
            self.log("⏩ at the dangerous-route warning — walking on now")
            self.route_warn_answer(True)     # (12-22: six ⏩ clicks did nothing while the 10 s warning held the walk)
        under = self._under_rest_line()
        resting = st.resting or getattr(self, "_rest_begun", False)
        if under and quiet:
            if resting:
                self.log(f"Not skipping the rest: {under}")
            return False
        if not resting:
            if not quiet:
                self.log("Not resting — nothing to skip")
            return False
        self._rest_skip = time.time()
        self._rest_skip_force = self._under_kinds() if under else None
        self._rest_skip_fight = False
        self.log(f"Rest skipped ({why}) — carrying on at HP {st.hp_pct():.0f}%"
                 + (f", mana {st.ma_pct():.0f}%" if st.max_ma else "")
                 + (f" ({under}: skipping anyway — you clicked ⏩; no new rest for that until the next fight ends "
                    f"or {self.SKIP_HOLD_SECS} s pass)" if under else ""))
        return True

    def should_rest(self, mobs, in_range) -> bool:
        st, cfg = self.st, self.cfg
        if not st.max_hp:
            return False
        if self._rushing() and not st.resting:
            return False                      # the lever gate shuts on a timer: rest on the far side
        if self.in_deadly() and not st.resting:
            return False                      # never sit down where you drown
        if self._sneak_running() and not st.resting:
            return False                      # Sneak by running from a stacked room: rest further on
        if self._sneak_passing_here() and not st.resting:
            return False                      # nor next to monsters it's sneaking past (see _sneak_passing_here)
        dh = getattr(self, "_danger_hp", 0) if self.walking else 0
        full = getattr(self, "_rest_full", False) or \
            time.time() - getattr(self, "_msg_rest_full", 0) < 600     # auto-tune / a message rule: rest to full
        if full:
            dh = 100
        low_hp = st.hp_pct() < max(cfg.rest_below_hp, dh)
        low_hp_kind = low_hp                  # (what picks rest vs meditate — see the mid-rest heal below)
        low_ma = (cfg.rest_below_ma and st.max_ma and st.ma_pct() < cfg.rest_below_ma) or \
            (full and st.max_ma and st.ma < st.max_ma)
        # (0.8.207, Dan: "it clearly says rest below 70% mana" — Revolution walked on at 44%: the mana throttle let
        #  him go down to half the line on cheap spells. 'Rest below MA' is the line now; the throttle only picks
        #  cheaper spells above it. mana_rest_can_wait() is no longer used for this)
        # meditating is for mana: HP over the rest-below line needn't reach rest-until too — waiting on it kept
        # Miserable PVE meditating till the game woke him at full mana (Dan, 2026-11-03)
        hp_ok = st.hp_pct() >= max(cfg.rest_until_hp, dh) or             (st.meditating and not full and not dh and st.hp_pct() >= cfg.rest_below_hp)
        topped = hp_ok and (not st.max_ma or not (cfg.rest_below_ma or full)
                                                                or st.ma_pct() >= (100 if full else cfg.rest_until_ma))
        if not st.resting and getattr(self, "_rest_begun", False) and not topped and not st.in_combat and not mobs \
                and time.time() - (getattr(self, "_last_spell_at", 0) or 0) < 4 \
                and st.room == getattr(self, "_rest_room", st.room):
            # (same room only: a rest something else ended, and the walk went on from, is over — Qzyphus 12-08 sat
            #  back down at 35% mana / 94% HP for a buff cast in the next room)
            # 0.8.225 (logs — Buddy, 178 of 188 rests): our own heal mid-rest stood us up at 81% with rest-below 80,
            # and the walk went on short of 'rest until' (once into three manticores and a hang-up): keep resting
            # (0.8.227.6, Dan: Revolution then sat back down to *rest* at 89% HP / 43% mana — this only keeps us
            #  down; whether it's rest or meditate still goes by the rest-below line, so a meditate stays one)
            low_hp = low_hp or st.hp_pct() < max(cfg.rest_until_hp, dh or 0)
            if not low_hp and cfg.rest_below_ma and st.max_ma and st.ma_pct() < cfg.rest_until_ma:
                # and mana too (2026-11-29 bug hunt, logs: a bless / heal mid-meditate stood party Miserable up at
                # 41-56% mana with rest-until 70 and the walk went on — 22 times in 7 h; Revolution 66 a day, each
                # with an early @ok to the leader). HP short as well: as above, the rest carries on as it was
                low_ma = True
        force = getattr(self, "_rest_skip_force", None)
        if force is not None and getattr(self, "_rest_skip", 0):
            # ⏩ clicked under a rest line (12-12): stay up for that same reason until a fight's over (tick notes the
            # fight) or SKIP_HOLD_SECS pass; under a new line (HP now as well as mana) rests as usual
            if time.time() - self._rest_skip > self.SKIP_HOLD_SECS or \
                    (getattr(self, "_rest_skip_fight", False) and not st.in_combat) or not self._under_kinds() <= force:
                self._rest_skip, self._rest_skip_force = 0, None
        if getattr(self, "_rest_skip", 0):
            if self._under_rest_line() and getattr(self, "_rest_skip_force", None) is None:
                self._rest_skip = 0               # back under the rest line: rests as usual from here
            elif st.resting or time.time() - self._rest_skip < 30 or getattr(self, "_rest_skip_force", None) is not None:
                # ⏩ / Rest off-and-on (Dan, 12-08): don't wait to fill up — get up and carry on. Over the rest
                # lines only (checked when it was pressed, and here); everything that would keep us down
                # (rest-until, a danger top-up, rest to full, the regen tick, one more tick, the own-spell rule)
                # is let go
                low_hp = low_ma = low_hp_kind = False
                topped, full, dh = True, False, 0
                self._fled = False
                self._msg_rest_full = 0
                self._tick_rest = self._topoff = None
                self._idle_rest = False
                if st.resting and not getattr(self, "_rest_end", None):
                    self._rest_end = "skipped by you"
            else:
                self._rest_skip = 0
        if topped and getattr(self, "_msg_rest_full", 0):
            self._msg_rest_full = 0
        if self._step_flag("DONTREST") and not self._fled and not self._dontrest_window(mobs):
            return False
        pz = self.x.ailments.get("poison")
        # (not while there's no resting anyway — the pyramid timer, a message rule: Miserable stood on level 2,
        #  bee-poisoned at 65% HP, 'waiting for it to wear off before resting' with the clock running, Dan 2026-11-10)
        no_rest = (time.time() < getattr(self, "_no_rest_until", 0) and not self._fled) or self.hurrying() \
            or self.in_deadly()
        if pz and (low_hp or low_ma) and not st.in_combat and time.time() - pz < 90 and st.hp_pct() > 25 \
                and not no_rest and not (cfg.cure_poison_cmd and not cfg.ignore_poison):
            # pMUD: the poison stings break the rest anyway — wait it out standing (a cure goes first if set)
            self.status = "Poisoned — waiting for it to wear off before resting"
            return True
        if time.time() < getattr(self, "_no_rest_until", 0) and not self._fled and st.hp_pct() > 30:
            return False                  # a message rule says keep going (desert heat…)
        if st.resting and getattr(self, "_idle_rest", False) and not (low_hp or low_ma or self._fled):
            # only sat down because we were waiting on the party: get up once nobody needs us to wait
            pacing = getattr(self, "_pace_until", 0) > time.time()
            together = (not self.walking) and self.s.partysync.peer_resting()
            if self.walking and self.x.waiting_on:
                # (12-14 report: the leader sat on at 100% with everyone 100% on 'par' until skipped by hand — the
                #  list of who we wait for is only worked out by wait_for_party, which never ran while we sat here.
                #  Work it out again: it also ends the wait after party_wait_mins)
                try:
                    self.x.wait_for_party()
                except Exception:
                    pass
            if not self.s.remote.holding() and not self.x.waiting_on and not pacing and not together:
                self._idle_rest = False
                self._idle_rest_over = True     # still sitting until the walk moves on: not a rest of its own (below)
                self._rest_end = "lair ahead should be ready" if getattr(self, "_pace_until", 0) else "done waiting"
                self._pace_until = 0
                return False
            self.status = "Resting while we wait"
            return True
        if not st.resting:
            self._idle_rest_over = False
        elif getattr(self, "_idle_rest_over", False) and not (low_hp or low_ma or self._fled):
            # the wait is over but we're still sitting (the walk was waiting on a door — Qzyphus 12-11): that's not
            # a rest of our own to swap gear for and finish at 'rest until' — it sat on to 95% from 84% HP with
            # 'Rest below HP' 60. Let the walk stand us up when it moves on
            return False
        tk = getattr(self, "_tick_rest", None)
        if tk and (st.resting or time.time() > tk[1]):
            if self.regen.srv_last > tk[0] or time.time() > tk[1]:
                self._tick_rest = None                 # the tick's in (or it never came): up and on
                if st.resting and not (low_hp or low_ma):
                    topped, self._rest_end = True, "took the regen tick"
            elif st.resting and topped:
                self.status = "Meditating for the regen tick"
                return True
        if st.resting and topped and not getattr(self, "_rest_skip", 0) and self._topoff_one_more():
            return True
        if st.resting and not topped and not self._fled and self._up_on_tick():
            topped = True
        if st.resting and not topped and cfg.smart_rest and self.regen.just_ticked():
            act = self._smart_act(dh, full, mobs)
            if act in ("heal", "rgen"):
                return self._smart_cast(act)       # stands us up just after the tick; we sit straight back down
        if st.resting and not topped and self._medi_first() and getattr(st, "meditating", False) \
                and st.ma_pct() >= 100 and low_hp and cfg.rest_cmd and self.ready("medi_to_rest", 8):
            # Meditate first (Dan, 12-16): mana's full and no heal's going out — rest the HP back
            self.status = "Mana's full — resting the HP back"
            self._begin_swap("rest")
            self.send(cfg.rest_cmd)
            return True
        if st.resting:
            self._rest_broke_at = 0
            if topped:
                self._rest_end = self._rest_end if getattr(self, "_rest_end", None) else "topped up"
                self._topoff = None
                self._fled = False
                if getattr(self, "_rest_begun", False):
                    self._rest_begun = False
                    self.x.after_rest()
                if self.end_swap("rested"):
                    return True       # gear back on first; walk/fight next tick
                return False
            if not self._swap and not st.in_combat and not getattr(self, "_rest_begun", False) \
                    and not getattr(self, "_idle_rest", False) and self.ready("typed_rest_swap", 30):
                # (not a party-wait rest of our own — idle_regen sets _idle_rest; those don't swap, 0.8.224 #11)
                # a rest we didn't start (Dan typed 'rest' walking around by hand): the swap only ever went with our
                # own rest command, so it rested in the fighting set — the faded shawl's −100 HP regen (Dan,
                # 2026-11-22). Swap now, then sit back down (the eq / remove stands you up)
                kind = "med" if getattr(st, "meditating", False) else "rest"
                pre, post = self._swap_cmds(kind)
                if pre.strip() or post.strip() or self.cfg.auto_regen_gear:
                    self._begin_swap(kind)
                    if self._swap:
                        self.log(f"You sat down yourself — {'meditate' if kind == 'med' else 'rest'} gear swap, "
                                 "then back down")
                        self.send(cfg.meditate_cmd if kind == "med" else cfg.rest_cmd)
                        self.status = "Meditating" if kind == "med" else "Resting"
                        return True
            # HP/mana stuck short of the top for a minute: the prompt's max only ever grows, so a max that dropped
            # (regen gear swapped out a +max ring, a +max bless wore off) leaves us resting for good — 'st' gives the
            # real max (0.8.201, bug hunt: stale max HP)
            sig, now_ = (st.hp, st.ma), time.time()
            if sig != getattr(self, "_rest_sig", None):
                self._rest_sig, self._rest_sig_at = sig, now_
            elif now_ - self._rest_sig_at > 60 and self.ready("rest_st", 120):
                self._rest_sig_at = now_
                self.log("Rest: HP/mana haven't moved for a minute — reading 'st' in case the max dropped")
                self.send("st")
            self.status = f"Resting (HP {st.hp}/{st.max_hp}" + (f", MA {st.ma}/{st.max_ma})" if st.max_ma else ")")
            return True
        if (low_hp or low_ma or self._fled) and not topped:
            if cfg.auto_combat and mobs and in_range:
                return False  # fight first
            if not cfg.auto_combat and mobs and getattr(self, "_being_hit", False) and not st.resting:
                # 0.8.224 (Dan, logEVO): Combat off and being hit — sitting down only gets broken up again (5 rests
                # at the Crimson Fortress with demonhunters hitting for 60-150, then a hang-up). Walking: walk on;
                # standing: don't sit down here
                if self.ready("hit_no_rest_said", 20):
                    self.log("Not resting: being hit with Combat off" + (" — walking on" if self.walking else ""))
                if self.walking:
                    return False
                self.status = "Being hit with Combat off — not resting here"
                return True
            if not st.resting and low_hp and not low_ma and not full and not self._fled and self._heal_landing():
                self.status = "Healing — resting after it if HP is still low"
                return True       # our own heal's on the way: sit (and @wait the leader) on the HP it leaves us
            wait = self._tick_wait(mobs) if (low_ma and not low_hp and not full and not self._fled) else None
            if wait is not None:
                # (0.8.228, PVE traces: rests sat down ~10 s before the server's mana tick and got nothing for it)
                self.status = f"Mana {st.ma_pct():.0f}% — walking on, meditating in {wait:.0f} s for the regen tick"
                return False
            if self.walking and not st.resting and any(p[0] == "move" for p in st.pending) and \
                    time.time() - max(self._step_sent_at or 0, getattr(self, "_hurt_move_at", 0)) < 3:
                # (hunt 12-06 gear_items: a cast just after the step dropped mana under the line, and it sat down —
                #  regen set and all — in the room it was leaving: 39 of 2,876 PVE swaps, 13 woke up in a fight in
                #  the next room's crabs. Arrive and look first)
                self.status = "Arriving — then resting"
                return True
            if not mobs and self._step_out_of_hurt("rest"):
                return True   # a room whose spell hurts every tick: rest next door (12-12, the Black Moat)
            if self._rest_elsewhere(mobs):
                return False  # a lair room: rest a step or two on, where nothing spawns on you
            act = self._smart_act(dh, full, mobs)
            if act in ("heal", "rgen"):
                return self._smart_cast(act)
            if cfg.auto_regen_gear and getattr(self, "_inv_stale", False) and not self._swap:
                # 2026-10-28 PVE: resting in the fighting set (faded shawl, −100 HP regen) took ~310 s instead of
                # ~75 s — read 'i' and give it a moment, then the regen set goes on
                asked = getattr(self, "_inv_asked", 0)
                if time.time() - asked > 20:
                    self._inv_asked = time.time()
                    self.send("i")
                    return True
                if time.time() - asked < 3:
                    return True
            if self.ready("rest", 4):
                medi = cfg.use_meditate and low_ma and not low_hp_kind and not self._fled
                if act in ("meditate", "rest"):
                    medi = act == "meditate" and bool(cfg.meditate_cmd)   # smart resting's pick
                if self._medi_first() and st.ma_pct() < 100:
                    medi = True                      # Meditate first: mana back, the heals do the HP
                now_ = time.time()
                no_rest_, no_med_ = now_ < getattr(self, "_sick_rest_until", 0), now_ < getattr(self, "_sick_med_until", 0)
                if not medi and no_rest_ and cfg.use_meditate and not no_med_ and st.ma_pct() < 100:
                    medi = True                      # Paradigm lets a poisoned character meditate
                if (medi and no_med_) or (not medi and no_rest_):
                    self.status = "Too sick to rest — waiting (a cure goes first if set)" if no_rest_ else \
                        "Mana's full — meditating won't help"
                    return not (medi and no_med_ and not low_hp)
                self.status = "Meditating" if medi else "Resting"
                self._topoff_used, self._topoff, self._rest_end = False, None, None
                self._tick_rest = None
                self._rest_reason = self._rest_why(low_hp, dh, full)
                self._begin_swap("med" if medi else "rest")
                # a real rest now: an old "idle rest" flag (a wait broken by a fight or a move) would end it at
                # rest-below instead of rest-until (0.8.201, bug hunt: leftover idle-rest flag)
                self._idle_rest = self._idle_rest_over = False
                self._rest_room = st.room
                if not getattr(self, "_rest_begun", False):
                    self._rest_begun = True
                    self.x.before_rest(low_hp, medi)
                self.send(cfg.meditate_cmd if medi else cfg.rest_cmd)
            return True
        if not (low_hp or low_ma or self._fled) and not getattr(self, "_rest_skip", 0) and self._tick_medi(mobs):
            return True
        self._fled = False
        if getattr(self, "_rest_begun", False) and not topped and not st.in_combat:
            # sat down (and told the leader @wait), a fight broke the rest, and we're over the rest line now: no
            # rest is coming, so say @ok — the leader waited for our next rest to top up (0.8.201, bug hunt:
            # broken rest never sent @ok). A few seconds first, so a flicker of 'not resting' doesn't count.
            now_ = time.time()
            if not getattr(self, "_rest_broke_at", 0):
                self._rest_broke_at = now_
            elif now_ - self._rest_broke_at > 5:
                self._rest_begun, self._rest_broke_at = False, 0
                self.x.after_rest()
        else:
            self._rest_broke_at = 0
        if getattr(self, "_rest_begun", False) and topped:
            self._rest_begun = False
            self.x.after_rest()
        if self._swap and not st.resting and topped:
            self.end_swap("rested")
            return True
        return False

    # ---------------------------------------------------------- healing
    HEALED_RE = re.compile(r"^you cast (.+?) on (\w+), healing (\d+) damage")

    def _heal_too_small(self, cmd) -> bool:
        """0.8.224 (Dan, logMB): a heal far smaller than what's coming in — 'mihe' healed 5-14 HP a round while 3
        nightshades did 100-420, and each cast is a round with no attack. In a heavy fight (the last rounds took 10%+
        of your max HP), skip a self-heal whose last few casts averaged under a quarter of the damage per round."""
        st = self.st
        sp = self._cmd_spell(cmd, (cmd or "").split())
        name = (sp.get("Name") or "").lower() if sp else ""
        seen = (getattr(self, "_heal_seen", None) or {}).get(name) or []
        if len(seen) < 3 or not st.max_hp:
            return False                         # (not enough casts seen yet: heal as set)
        cl = getattr(self.s, "combatlog", None)
        now = time.time()
        rounds = [r for r in list(getattr(cl, "rounds", None) or []) if now - r.get("last", r.get("t", 0)) < 15][-2:]
        if not rounds:
            return False
        taken = sum(r.get("taken", 0) for r in rounds) / len(rounds)
        avg = sum(seen) / len(seen)
        if taken < 0.10 * st.max_hp or avg >= 0.25 * taken:
            return False
        if self.ready("heal_small_said", 30):
            self.log(f"Not healing: {name or cmd} heals ~{avg:.0f} and the fight's taking ~{taken:.0f} a round — "
                     "attacking instead")
        return True

    HEAL_RUN_WAIT = 2.5      # s after the heal before-run for the HP to show it
    HEAL_RUN_AGAIN = 20.0    # one heal-first per stretch under the run line

    def _heal_before_run(self, now) -> bool:
        """Dan, 12-24 (an idea from mudengine): at the run line, heal once first and run only if the heal didn't lift
        HP back over it — a run drags the room along, splits the party and loses the kill. Not when HP is under half
        the run line (no time), not twice in a row. True = this tick's work (the heal went, or we're seeing it land)."""
        st, cfg = self.st, self.cfg
        if not (getattr(cfg, "heal_before_run", True) and cfg.auto_heal):
            return False
        hr = getattr(self, "_heal_run", None)
        if hr and now - hr < self.HEAL_RUN_WAIT:
            return True                                # the heal's answer first
        if hr and now - hr < self.HEAL_RUN_AGAIN:
            return False                               # healed and still under the line: run
        if st.hp_pct() < cfg.run_pct / 2:
            return False                               # too low to spend a round on it
        if not self.heal_tick():
            return False                               # no heal to give (no mana, no spell): run
        self._heal_run = now
        self.log(f"HP {st.hp}/{st.max_hp} — under the run line ({cfg.run_pct}%): healing first, running if it doesn't help")
        return True

    def heal_tick(self) -> bool:
        """Heal yourself or the party member who needs it most (MegaMUD Spells + Party tabs):
        minor / major heals by HP %, an area heal when enough of the party is hurt, priority
        players counted as lower, and a request for healing if you can't heal yourself."""
        st, cfg = self.st, self.cfg
        now = time.time()
        me = (cfg.my_name or "").lower()
        pri = {n.strip().lower() for n in (cfg.party_heal_priority or []) if n.strip()}
        bonus = int(cfg.party_priority_bonus or 0)
        cands = []          # (score, who-or-None, command)
        mine = None

        def afford(cmd):
            # a heal spell costing more than the mana you have only gets "not enough mana" — a 0-mana priest sent
            # one every 3 s and never asked for a heal (0.8.201, bug hunt: heals ignore mana)
            w = (cmd or "").split()
            if not w or not st.max_ma:
                return True
            sp = self.s.spellbook.find(w[1] if w[0].lower() in ("cast", "c") and len(w) > 1 else w[0])
            return not sp or int(sp.get("ManaCost") or 0) <= st.ma
        # Dan: heal only above a mana % — low in a fight, higher out of one so there's mana left to move on and
        # bless. Someone under 30% HP gets healed whatever the mana
        ma_line = int((cfg.heal_min_ma_fight if st.in_combat else cfg.heal_min_ma_rest) or 0)
        ma_low = bool(ma_line and st.max_ma and 100 * st.ma < ma_line * st.max_ma)

        def mana_ok(hp_pct):
            return not ma_low or hp_pct < 30
        # (Dan, 2026-12-09: party heals can keep their own mana lines — Party tab; ticked 'same' = the ones above)
        if getattr(cfg, "party_heal_ma_same", True):
            pma_low = ma_low
        else:
            pline = int((cfg.party_heal_min_ma_fight if st.in_combat else cfg.party_heal_min_ma_rest) or 0)
            pma_low = bool(pline and st.max_ma and 100 * st.ma < pline * st.max_ma)

        def party_mana_ok(hp_pct):
            return not pma_low or hp_pct < 30
        broke = False       # wanted to heal yourself but can't pay for it
        if st.max_hp:
            hp = st.hp_pct()
            b = bonus if me in pri else 0
            # the biggest heal the HP calls for that you can pay for (Dan, 12-15: "mihe works good for 80-100, mahe
            # for 70-80 and grhe below 70%" — a third, greater heal), else the next one down
            tiers = [(c, p) for c, p in ((getattr(cfg, "greater_heal_cmd", ""), getattr(cfg, "greater_heal_pct", 0)),
                                         (cfg.major_heal_cmd, cfg.major_heal_pct), (cfg.heal_cmd, cfg.heal_pct))
                     if c and hp < (p or 0)]
            if mana_ok(hp):
                c_ = next((c for c, _p in tiers if afford(c)), None)
                if c_:
                    mine = (hp - b, None, c_)
            broke = not mine and mana_ok(hp) and bool(tiers)
            if mine and cfg.smart_rest and not st.in_combat and hp >= int(cfg.smart_rest_safe_hp or 0) \
                    and not self.attackable():
                # smart resting: out of a fight and out of the danger zone, a heal goes out only when it's the
                # quicker way back (mana spent on it has to be meditated back too). None = not enough learned yet
                act = self._smart_act(getattr(self, "_danger_hp", 0) if self.walking else 0, False, [])
                if act is not None and act != "heal":
                    mine = None
            if mine and not st.in_combat and hp >= 30 and self._room_hurts() \
                    and ((cfg.auto_rest and self._under_kinds()) or self.s.remote.holding() or self.x.waiting_on) \
                    and self._hurt_exit() is not None:
                # a room whose spell hurts every tick and a safe room next door: heal there, not here (12-12: greater
                # mend on yourself against the Rancid Underwater Passage took mana from 44 to 1)
                mine = None
            if mine:
                cands.append(mine)
        hurt = 0
        if cfg.party_heal and st.party and (not st.resting or cfg.rest_heal_party):
            fresh = max(30.0, 4 * float(cfg.party_check_secs or 5))
            for name, info in st.party.items():
                low = name.lower()
                if low == me or now - info.get("t", 0) > fresh:
                    continue
                pl = self.s.players.data.get(low) if hasattr(self.s, "players") else None
                if pl and pl.get("dont_heal"):
                    continue
                hp = info.get("hp", 100)
                if info.get("t", 0) <= self._pheal_at.get(low, 0):
                    continue            # healed since that reading — wait for a fresh 'par'
                # (counted only on a fresh reading: an old one recast the area heal every 3 s on members it had
                #  just healed — 0.8.201, bug hunt)
                if hp < cfg.party_area_pct:
                    hurt += 1
                b = bonus if low in pri else 0
                minor = (cfg.party_heal_cmd or "").strip() or (f"{cfg.heal_cmd} {{name}}" if cfg.heal_cmd else "")
                if not party_mana_ok(hp):
                    continue
                ptiers = [(c, p) for c, p in ((getattr(cfg, "party_greater_cmd", ""),
                                               getattr(cfg, "party_greater_pct", 0)),
                                              (cfg.party_major_cmd, cfg.party_major_pct), (minor, cfg.party_heal_pct))
                          if c and hp < (p or 0) + b]
                c_ = next((c for c, _p in ptiers if afford(c)), None)
                if c_:
                    cands.append((hp - b, name, c_))
            if st.max_hp and st.hp_pct() < cfg.party_area_pct:
                hurt += 1
        # area heal
        if cfg.party_heal and cfg.party_area_cmd and hurt >= max(2, cfg.party_area_count) and                 (not pma_low or any(c[0] < 30 for c in cands)):
            major_needed = any(c[2] in (cfg.party_major_cmd, cfg.major_heal_cmd, getattr(cfg, "greater_heal_cmd", ""),
                                        getattr(cfg, "party_greater_cmd", "")) for c in cands if c[2])
            if cfg.area_over_major or not major_needed:
                if self.slot_free() and self.ready("heal", 3):
                    self.status = f"Area heal ({hurt} hurt)"
                    self.log(self.status)
                    self.send(cfg.party_area_cmd)
                    self._self_heal_sent = (now, st.hp)    # it heals us too: see _heal_landing (hunt 12-20 rest)
                    for n in st.party:
                        self._pheal_at[n.lower()] = now
                    self._cool["par"] = now - float(cfg.party_check_secs or 5) + 2; self._par_soon_until = time.time() + 20
                    return True
                return False
        # nobody can heal you? ask for it
        if not mine and cfg.request_heal_pct and st.party and st.max_hp and st.hp_pct() < cfg.request_heal_pct \
                and (broke or not (cfg.heal_cmd or cfg.major_heal_cmd or getattr(cfg, "greater_heal_cmd", ""))) \
                and self.ready("reqheal", 20):
            self.send(cfg.request_heal_cmd.replace("{hp}", str(int(st.hp_pct()))))
            return True
        if not cands or not self.slot_free():
            return False
        if mine and not cfg.heal_party_over_self:
            pick = mine
        else:
            pick = min(cands, key=lambda c: c[0])
        _score, who, cmd = pick
        # mid-fight: heal just after a round goes off and re-arm the attack, so no round is lost —
        # unless it's urgent (a major heal), which goes now
        # (a major heal waits for the window too — only someone about to drop gets it at once)
        hp_now = st.hp_pct() if who is None else (st.party.get(who) or {}).get("hp", 100)
        urgent = cmd in (cfg.major_heal_cmd, cfg.party_major_cmd, getattr(cfg, "greater_heal_cmd", ""),
                         getattr(cfg, "party_greater_cmd", "")) and bool(cmd) and hp_now < 30
        if st.in_combat and not urgent and not self.early_in_round():
            return False
        man = self.manual
        if man.active and not urgent and hp_now >= 30 and time.time() - man.last_attack < man._round():
            return False      # you cast at it this round: a heal now would go out instead of yours (Dan, 12-09)
        if who is None and st.in_combat and self._heal_too_small(cmd):
            return False
        sneaky = self._sneak_mode()
        if sneaky and not st.in_combat and hp_now >= 30 and not self._sneak_heal_room():
            return False                          # sneaking by: heal in the next quiet room, not beside monsters
        if not self.ready("heal", 3):
            return False
        if st.in_combat:
            self._cool["cast"] = 0                # re-arm the attack straight after
        if who is None:
            self.status = "Healing"
            self.send(cmd)
            self._self_heal_sent = (now, st.hp)        # (hunt 12-20 rest: see _heal_landing)
        else:
            self._pheal_at[who.lower()] = now
            self.status = f"Healing {who} ({st.party[who]['hp']}%)"
            self.log(self.status)
            self.send(cmd.replace("{name}", who).replace("{target}", who) if "{" in cmd else f"{cmd} {who}")
            self._cool["par"] = now - float(cfg.party_check_secs or 5) + 2; self._par_soon_until = time.time() + 20   # re-check the party soon
        if sneaky and not st.in_combat and cfg.sneak_cmd:
            # (Dan, 2026-12-09: "kind of a grme;sn double simultaneous command") the cast shows us: hide again at once,
            # before the leader walks us into the next room
            self.send(cfg.sneak_cmd)
            self._follow_sneak_room = (st.room, st.view_seq)
        ac = getattr(self, "_attack_cmd", None)
        if st.in_combat and ac and now - ac[1] < 60 and self._bot_attack_ok() and not self._broke_off(now):
            # the heal stopped the attack the game was repeating: put it straight back, so the next round
            # swings / casts ('gdhe buddy^Msrip dragon' — Dan)
            self.send(ac[0])
            self._cast_sent_at = now
            # (bug hunt 12-20: stamped as a fresh attack, so the *Combat Off* the heal causes isn't read as the fight
            #  ending — that marked melee off and fight() sent the attack again: Buddy 391 of 933 re-arms, 12-19)
            self._attack_cmd = (ac[0], now)
        return True

    # ---------------------------------------------------------- after a death
    def sys_out(self, cmd):
        """'sys goto …' answered "You may not be in autocombat when you do that.": break off and send it again
        straight away, and don't re-engage while it goes (Dan 12-22: "I have to try to get it in before mudpilot re
        engages in combat"). Once per sys goto — a second refusal is left alone."""
        now = time.time()
        if not cmd or now - getattr(self, "_sys_out_at", 0) < 8:
            return
        self._sys_out_at = now
        self._sys_out_until = now + 6
        brk = (getattr(self.cfg, "break_cmd", "") or "bre").strip()
        self.log(f"'{cmd}' refused in combat — breaking off and sending it again")
        self.send(brk)
        self.send(cmd)

    def on_death(self):
        """Died: stop for good (no Rego, no watchdog restart, no resuming after a reconnect), tell your
        phone where and to what, and — if set — hang up once the death has played out."""
        cfg, w = self.cfg, self.s.world
        now = time.time()
        if now - getattr(self, "_death_at", 0) < 20:
            return                                   # the same death, seen twice
        self._death_at = now
        self.s.loopstats.note_death()
        room = getattr(self, "_last_room", None)
        r = w.room(room) if room else None
        mobs = getattr(self, "_last_mobs", None) or []
        where = f" at {r.name} ({room[0]}/{room[1]})" if r else ""
        what = f" fighting {', '.join(mobs)}" if mobs else ""
        if self.walking:
            self.stop("Stopped: character died")
        else:
            self.status = "Stopped: character died"
        self.resume = None                           # Rego / the watchdog won't walk back into it
        self.s._drop_resume = None
        # forget the old life: no queued goto, detour, summon, errand, re-invite or comeback restarts it
        self.detour = None
        self.after_goto = None
        self._pending_goto = None
        self._expect_seq = None
        self.s._reinvite, self.s._reinvite_at = [], 0
        # what you were carrying is on your corpse now: forget it until the next 'i' (gear watch, gear
        # modes, keys for doors and errands all read this)
        self.st.carrying = ""
        self.st.wealth = None
        # 0.8.201, bug hunt: the coins and the encumbrance went with it — a naked character still thought it was
        # full (loot refused coins) and stash / drop sent commands for coins it didn't have
        self.st.coins = {}
        self.st.enc = None
        # and the rest swap: its 'eq <fighting gear>' would fire for gear that's in the corpse (Redress dresses you
        # from what's remembered once the corpse is back)
        self._swap, self._swap_back, self._swap_rested = None, [], False
        self._save_swap_owed([])
        self._search_wait = None
        try:
            self.errands.cancel()                    # (0.8.227.19: not just active=None — the hunted dropper and the
            self.s.remote._summon = None             #  party asks went on into the new life)
            self.s.bosshunt.reset("died")
            self.s.bosses._pending.clear()           # (a boss seen at the exp line isn't killed by our death — deaths 3)
            self.s.trips.reset("died")
            self.s.scrolls.cancel("died")
            self.s.training.reset("died")
            self.s.comeback.reset("died")
        except Exception:
            pass
        self.s.watchdog.gave_up = True
        # a new life has no poison / blindness: a blindness kept past death held the walk and cast cure blind
        # every 4 s (0.8.201, bug hunt: ailments kept after death)
        self.x.ailments.clear()
        try:
            self.x.care._reported.clear()            # (0.8.224.2, review: a new life isn't knocked down either)
        except Exception:
            pass
        self.dead_hold = now                         # nothing walks until you start it yourself (dead_blocked)
        hang = (cfg.death_action or "stay") == "hangup"
        msg = f"Died{where}{what}." + (" Hanging up." if hang else " Staying put — nothing restarts until you do.")
        self.log(msg)
        self.s.on_alert("Died" + where)
        self.s.notify.send("death", msg)
        if hang:
            self._death_hangup_at = now + max(3, int(cfg.death_hangup_secs or 8))

    def dead_blocked(self, what) -> bool:
        """After a death MudPilot never walks by itself — no rejoin, comeback, errand, resume or watchdog
        (Dan, 2026-10-30: 'it should never try to recover by itself' — naked and solo it dies again). Someone
        starting it does: your Go to / Loop / Rego in the window, or a friend's @goto / @summon / @comeback /
        @loop / @rego. That clears it. True = refused."""
        if not getattr(self, "dead_hold", 0):
            return False
        try:
            frames = _callers(2, 10)
        except Exception:
            frames = []
        ui = ("app.py", "gotodlg.py", "pathbuilder.py", "mapview.py", "roominfo.py")
        loop_fns = ("_loop", "main", "mainloop", "callit", "__call__", "_restart_quit")
        auto = ("session.py", "comeback.py", "errands.py", "control.py", "events.py", "watchdog.py",
                "bosshunt.py", "shoptrips.py", "scrolls.py")
        # nearest caller first: a button / menu / Goto pick, or a friend's @command — not the bot's own tick
        # (which runs under the window's loop) and not MudPilot's own automatic walks
        for m, fn in frames:
            if m in auto:
                break
            if (m in ui and fn not in loop_fns) or (m == "remote.py" and fn.startswith(("c_", "_goto_bg"))):
                self.dead_hold = 0
                self.log("Walking again (someone started it) — after the death")
                return False
        if self.ready("dead_hold_note", 20):
            self.log(f"Not {what}: died — nothing walks until you start it yourself (Go to / Loop / Rego)")
        self.status = "Died — waiting for you"
        return True

    def _corpse_first(self) -> bool:
        """Your own corpse is in this room: 'recover corpse' goes out before any attack, and the attack waits a few
        seconds for the answer and the redress (Qzyphus, 12-11: walked into the corpse room naked, the entry attack
        cast pclo and backstabbed a room of 13 before loot() — which recovers corpses — ever ran)."""
        st, cfg = self.st, self.cfg
        if not cfg.recover_corpse or not st.view:
            return False
        now = time.time()
        r = self.redress
        if r.force and r.want_at and now - r.want_at < 6:
            self.status = "Putting your gear back on"
            return True                        # corpse recovered: dress (the 'i' is on its way) before fighting
        me = (cfg.my_name or "").lower()
        if not me:
            return False
        for _q, name in st.view.items or []:
            mc = re.match(r"^corpse of (.+?)[.!]?$", (name or "").strip(), re.I)
            if not (mc and me in mc.group(1).lower()):
                continue
            if self.ready("corpse", 30):
                self.log("Your corpse is here — recovering your things before any fight")
                self.send(f"recover corpse {mc.group(1)}")
                self._after_corpse = now
                self.status = "Recovering your corpse"
                return True
            if now - (getattr(self, "_after_corpse", 0) or 0) < 5:
                self.status = "Recovering your corpse"
                return True                    # asked a moment ago: wait for the answer, not the fight
            return False
        return False

    def _entry_attack(self, mobs, in_range, being_hit) -> bool:
        st, cfg = self.st, self.cfg
        if not (cfg.attack_on_entry and cfg.auto_combat and mobs and in_range) or st.in_combat:
            return False
        seq = st.view_seq
        if getattr(self, "_entry_seq", None) == seq:
            return False
        if self._step_flag("NOATTACK") or self._no_attack_room() or (st.max_hp and st.hp_pct() < max(cfg.heal_pct, cfg.rest_below_hp)):
            return False                       # hurt: heal / rest rules decide first
        mobs = self._leave_alone(mobs)
        if not mobs:
            return False
        self._entry_seq = seq
        self._cool["cast"] = 0
        self._cool["attack"] = 0
        self._cool["pre"] = 0
        self.fight(mobs)
        return True

    def _held_now(self) -> bool:
        """Held, webbed or engulfed (a minute at most since the line — a missed 'you can move again' can't leave
        it on)."""
        a = getattr(self.x, "ailments", None) or {}
        t = a.get("held")
        return bool(t) and time.time() - t < 60

    def attack_last_here(self) -> bool:
        """Attack last on in this room: the box, and where it's set to count (Settings → Party; tankarea)."""
        from . import tankarea
        try:
            return tankarea.attack_last_here(self.s)
        except Exception:
            return bool(self.cfg.attack_last)

    def attack_last_hold(self, mobs, being_hit) -> bool:
        """Attack last no longer holds the attack back (Revolution, 2026-10-31: "it's waiting for others to attack
        first — I want it to attack immediately, then attack again if someone attacks after me"). The attack goes at
        once; _attack_after_party re-sends it when a party member joins in."""
        return False

    def _bot_attack_ok(self) -> bool:
        """The bot's own attack may go out again: not paused, Combat on, and not a fight you've taken over by hand."""
        man = getattr(self, "manual", None)
        fighting = bool(self.cfg.auto_combat or getattr(self, "hunt_target", None))   # (an event's boss: Combat or not)
        return not self.paused and fighting and not (man is not None and getattr(man, "active", False))

    def _broke_off(self, now) -> bool:
        """We've just broken off this fight (a 'break', or safety's low-HP sys goto escape): a mid-fight heal / bless /
        light must not put the attack back. (Bug hunt 12-20, omni 12-20 01:59: HP 32/303, 'break', 'sys goto sil' —
        then 'mend' and the re-armed 'smash baby red dragon' in the same breath)"""
        if now - getattr(self, "_break_at", 0) < 5:
            return True
        e = getattr(getattr(self.s, "safety", None), "_escape", None)
        return bool(isinstance(e, dict) and now - (e.get("t") or 0) < 10)

    AL_OPENER_SECS = 1.5
    AL_ECHO_SECS = 0.1         # the same join printed twice in one burst; every real engage is answered, several a round too (Dan, 12-09)
    AL_UNANSWERED_SECS = 4.0   # our attack with no *Combat Engaged* yet: a join seen now came before it (lag) — no re-send
    AL_PER_ROUND = 12         # re-attacks a round at most: only two MudPilots both on attack last ever reach it

    AL_LAST_CALL_SECS = 0.1    # Dan, 12-09: not last? one more try with this much of the round left, no matter what

    def _al_last_call(self, now):
        """Attack last: a party member engaged after our last attack and we haven't answered (the cap, a re-send still
        in flight, a line we missed) — one more re-attack with ~0.1 s of the round left, whatever else, so we're last
        when it goes off. Once a round."""
        ac = getattr(self, "_attack_cmd", None)
        eng = getattr(self, "_member_engage_at", 0)
        if not ac or eng <= ac[1] or not self._bot_attack_ok():
            return
        clock = getattr(self.s, "clock", None)
        try:
            lf = clock.left(now) if clock is not None else None
        except Exception:
            lf = None
        if not lf or lf[0] > self.AL_LAST_CALL_SECS + 0.05:
            return
        rnd = round((now + lf[0]) * 2) / 2           # this round's own going-off time: once a round
        if getattr(self, "_al_last_round", None) == rnd:
            return
        ra_ = getattr(self, "_room_at", (None, 0))
        if any(e and e[0] == "move" for e in (self.st.pending or [])) or ra_[1] > ac[1]:
            return                                    # stepped on since: the fight's in the room behind
        cmd_ = self._al_resend_cmd(ac[0], now)
        if not cmd_:
            return                                    # (a backstab still to land: a re-send would throw it away)
        self._al_last_round = rnd
        self.send(cmd_)
        self._attack_cmd = (cmd_, now)
        self.log(f"Attack last: one more re-attack just before the round ({lf[0]:.2f} s left)") \
            if self.ready("al_last_call_said", 60) else None

    def _al_resend_cmd(self, cmd, now):
        """Attack last's re-attack. A backstab is a one-off opener: re-sent before it lands it toggles *Combat Off* /
        *Engaged* and is thrown away (12-12, a ranger's report) — None while it's still to land; after that the melee
        command it falls back to, not another 'bs'."""
        if not self.BS_RE.match(str(cmd or "")):
            return cmd
        bw = getattr(self, "_bs_wait", None)
        bt = getattr(self, "_bs_try", None)
        lim_ = self._bs_land_secs() + 1
        if (bw and now - bw < lim_) or (bt and now - bt[1] < lim_):
            return None
        plain = getattr(self, "_bs_plain", None)
        return plain if plain and not self.BS_RE.match(plain) else None

    def _al_pending_tick(self, now):
        """Attack last: a party member joined before our own opening cast landed — re-send once it's had the time."""
        p = getattr(self, "_al_pending", None)
        if not p:
            return
        ac = getattr(self, "_attack_cmd", None)
        if not ac or ac[1] != p[1] or not self.st.in_combat or now - p[1] > 10:
            self._al_pending = None      # (we've attacked again meanwhile, or the fight's over: nothing to re-send)
            return
        if not self._al_opener_wait(p[1], now, ac[0]):
            self._al_pending = None
            self._attack_after_party(p[0])

    def _al_opener_wait(self, sent_at, now, cmd=None) -> bool:
        """Attack last: is our opening attack (sent at sent_at) still waiting for its first round? A fresh attack's
        first cast lands on the next round, whenever that is — not ~0.4 s after *Combat Engaged*. A re-send before
        then toggles *Combat Off* / *Engaged* and that round often has no attack of ours (hunt 12-06 today_logs:
        party 12-05/06 traces, opener + re-send in one round: 84 of ~700 rounds lost, 39% when the re-send came in the
        last second; a re-send just after a round: 0 of 58). With the round clock known, wait for that round to go
        off (then re-send at once); without it, the old 1.5 s."""
        if cmd and self._cmd_spell(cmd, cmd.split()) is None:
            # melee (bash / aa / backstab): no opening cast to throw away — answer the member's join straight away,
            # before the round goes off, so we're last for it (Dan, 2026-12-09: Miserable bashed, Dimebag joined,
            # and Miserable only answered a second later, after the round). The wait stays for spell attacks.
            return False
        clock = getattr(self.s, "clock", None)
        try:
            known = clock is not None and clock.left(now) is not None
        except Exception:
            known = False
        if not known:
            return now - sent_at < self.AL_OPENER_SECS
        period = float(getattr(clock, "period", 5.0) or 5.0)
        return float(getattr(clock, "last_round", 0) or 0) <= sent_at and now - sent_at < period + 1.0

    def _attack_after_party(self, name):
        """Attack last: a party member just joined the fight after us — attack again, so we're the last to."""
        cfg, st = self.cfg, self.st
        ac = getattr(self, "_attack_cmd", None)
        now = time.time()
        if not self._bot_attack_ok():
            return
        if not cfg.attack_last or not ac or now - ac[1] > 30 or not (st.in_combat or now - ac[1] < 5):
            return
        if not self.attack_last_here():
            return                                 # (12-24) not one of this character's tank areas
        ra_ = getattr(self, "_room_at", (None, 0))
        if any(e and e[0] == "move" for e in (st.pending or [])) or ra_[1] > ac[1] or \
                (st.room and ra_[0] and ra_[0] != st.room):
            # (hunt 12-06 walk_fights: we've stepped on since that attack — the member is fighting in the room behind.
            #  A re-send lands in the next room: "You don't see X here!", or a fight with one Sneak by / Eco was
            #  walking past. Party 12-04..06: ~60 a day)
            return
        if not st.in_combat and getattr(self, "_kill_at", 0) > ac[1]:
            # (hunt 12-06 walk_fights: our fight ended in a kill — the member is starting the next one. The old attack
            #  re-sent named a dead monster or bypassed Sneak by / Eco, and fight() then cast again: *Combat Off* /
            #  *Engaged*, a lost round — ~60 a day. fight() picks the next one itself, straight away)
            self._cool["cast"] = 0
            return
        if not st.in_combat and (getattr(st, "combat_on_at", 0) or 0) < ac[1] and \
                now - ac[1] < self.AL_UNANSWERED_SECS:
            # (Dan, 12-22, walk to Jorah on a laggy board: 'smash thin orc rogue' x5 in 0.2 s — one per "X moves to
            #  attack" — and *Combat Engaged* for the first came 1.8 s later. Our attack hasn't been taken yet, so the
            #  game runs it after those joins: we're already last. Re-sends only piled up and the board said "slow down")
            return
        done = getattr(self, "_al_answered", None)
        if not isinstance(done, dict):
            done = self._al_answered = {n: now for n in (done or ())}
        # each member once per attack of ours: a member who attacks again after our last one (a healer whose heal
        # re-arms its attack every round) is answered again — once a fight, Miserable stopped answering Dimebag after
        # the first round and wasn't last any more (Dan, 2026-12-09). The same line twice (the game echoes 'moves to
        # attack') is one join. (No time gap: Evolution joining 1 s after Buddy went unanswered — Dan, 2026-10-31)
        if now - done.get(name.lower(), 0) < self.AL_ECHO_SECS:
            return
        if self.BS_RE.match(str(ac[0])) and not self._al_resend_cmd(ac[0], now):
            # (12-12, a ranger's report "switched to non-bs weapon before bs landed": the re-send of 'bs' toggled
            #  *Combat Off* / *Engaged* — the backstab was thrown away, and the *Combat Off* cleared the wait for it,
            #  so the usual weapon went straight back on. Answer once the backstab's landed or failed: _al_pending_tick)
            self._al_pending = (name, ac[1])
            return
        if self._al_opener_wait(ac[1], now, ac[0]):
            # 0.8.224 (Dan: "fix it please this is big" — PVEREV, 5,781 toggles a week): our attack's first cast lands
            # ~0.4 s after *Combat Engaged*; a re-send before that is *Combat Off* / *Engaged* and the opening cast is
            # thrown away (1,867 of 2,093 re-sends in one trace came before our first cast). Wait till it's had time
            # to land, then re-send (tick: _al_pending_tick)
            self._al_pending = (name, ac[1])
            return
        period = float(getattr(getattr(self.s, "clock", None), "period", 5.0) or 5.0)
        recent = [t for t in getattr(self, "_al_times", []) if now - t < period]
        if len(recent) >= self.AL_PER_ROUND:
            # two MudPilots both on attack last answer each other forever (each re-attack looks like the other
            # joining): a cap a round (was 5; Dan 12-09: 8 a round with six healing and blessing is fine)
            self._al_times = recent
            return
        self._al_times = recent + [now]
        done[name.lower()] = now
        self._al_sent_at = now
        cmd_ = self._al_resend_cmd(ac[0], now) or ac[0]
        self.send(cmd_)
        self._attack_cmd = (cmd_, now)

    # ---------------------------------------------------------- party
    def party_tick(self):
        """MegaMUD-style party check: 'par' every few seconds so the Party window stays current."""
        cfg, st = self.cfg, self.st
        secs = float(cfg.party_check_secs or 0)
        if self.hurrying() and not getattr(self.x, "_following", None):
            # timed pyramid, leading: 41 'par's cost a 4-minute run — but none at all left party heals with no HP
            # to go on (Dan, 2026-11-04: "blessing and healing were both shit"). Every 15 s; followers as usual
            secs = max(secs, 15.0) if secs > 0 else 0
        if secs <= 0:
            return False
        if st.pending and self.walking and time.time() - self._cool.get("par", 0) < secs * 3:
            return False                # mid-move — but never let it lapse for long on a walk
        # (0.8.199: only on our own walk. A follower sitting still with an unanswered look 'pending' held every
        # 'par' back 12 s — and each party heal waits for a fresh 'par': Revolution healed Miserable once every
        # 12-15 s while resting, and the rests ran long — Revolution, 2026-11-15)
        if getattr(self, "_solo", False) and not st.party:
            return False        # the game said we're not in a party: no 'par' until party news (note_line)
        if not st.party and getattr(self, "_par_tries", 0) >= 1 and not self.ready("par_solo", 300):
            return False        # not in a party: just check now and then
        if self.walking and st.party:
            # walking: a 'par' just before a move holds the room back ~0.13 s (Evolution's trace, 0.8.139: 1.87 s vs
            # 1.74 s on 43% of moves — the whole step gap to MegaMUD). Nobody gets hurt between fights, so check once
            # combat is engaged (the round is ticking anyway) and every few seconds in a long fight; out of combat
            # only a 60 s backstop for poison and the like (Dan, 2026-11-01)
            if st.in_combat:
                if not getattr(self, "_par_this_fight", False):
                    self._par_this_fight = True
                    self._cool["par"] = 0
            else:
                self._par_this_fight = False
                if time.time() >= getattr(self, "_par_soon_until", 0):
                    secs = max(secs, 60)
                # (0.8.208: but not while a member is being healed / knocked down / hit: each party heal waits for
                #  a fresh 'par', and the 60 s backstop held it back — Revolution healed Miserable once every 15 s,
                #  7 s median from heal to the next 'par', 40% over 10 s — Dan, 2026-11-19)
        elif st.party and not st.in_combat and not getattr(st, "resting", False) \
                and time.time() >= getattr(self, "_par_soon_until", 0) and self._party_all_well():
            # standing still with everyone full and nothing on them: every 30 s (a report, 12-10: a follower behind a
            # MegaMUD leader sent 15 'par's a minute while idle). A fight, a rest, a hurt member or a heal: normal pace
            secs = max(secs, 30)
        if self.ready("par", secs):
            self._par_tries = getattr(self, "_par_tries", 0) + 1
            self.send("par")
            return True
        return False

    def _party_all_well(self) -> bool:
        st = self.st
        me = (self.cfg.my_name or "").lower()
        try:
            # (our own HP / mana come from the prompt on every line, so 'par' tells us nothing new about us: a leader
            #  regenerating from 81% after a fight sent 'par' every 5 s for minutes, standing idle — report, 12-12.
            #  Under the rest line we're resting, which is the normal pace anyway)
            for n, m in (st.party or {}).items():
                if me and n.lower() == me:
                    continue
                if "hp" not in m or int(m.get("hp", 0)) < 100 or int(m.get("ma", 100)) < 100 \
                        or (m.get("flags") or "").strip():
                    return False
        except Exception:
            return False
        return True

    # ---------------------------------------------------------- walking
    JOIN_WAIT = 40                       # seconds the walk waits for someone invited to start following

    PARTY_BASH = 4                       # bashes each helper sends per ask
    HELP_SECS = 60                       # a door only a follower can open: their go before trying round it
    HELP_MAX = 180                       # ...and in all, when it's the only way
    HELP_ASK_WAIT = 20                   # nobody to ask (not here, not a MudPilot) this long: as before

    def _door_helpers(self, room, d, hands, ex, now) -> bool:
        """A locked door only followers can bash / pick (partyB P4, party3 D3, partyA #4): ask them ('@do bash east'
        / '@do pick east', again every 20 s — _party_bash), try 'open' every few seconds while they work, and only
        after HELP_SECS fetch its key (when something drops / sells it) or go round; the only way: keep at it till
        HELP_MAX. True = handled this tick; False = nobody could be asked, the usual tries go on."""
        hd = getattr(self, "_help_door", None)
        if not hd or hd["at"] != (room, d) or now - hd["seen"] > 15:
            hd = self._help_door = {"at": (room, d), "t0": now, "seen": now, "next": 0.0, "asked": False,
                                    "round": False, "off": False, "op0": getattr(self, "_opened", None)}
        hd["seen"] = now
        if hd["off"]:
            return False
        op = getattr(self, "_opened", None)
        if op and op[1] == d and (op != hd["op0"] or getattr(self, "_opened_at", 0) > hd["t0"]):
            self._help_door = None                   # they got it open: the walk goes through
            return True
        word = DIR_WORDS.get(d, d)
        self._party_bash(d, hands, mine=False)    # (we don't bash this one ourselves)
        hb = getattr(self, "_bash_help", None)
        if hb and hb[0] == room and hb[1] == d and now - hb[2] < 25:
            hd["asked"] = True
        el = now - hd["t0"]
        if not hd["asked"] and el >= self.HELP_ASK_WAIT:
            hd["off"] = True
            return False
        names = ", ".join(hands)
        if hd["asked"] and el >= self.HELP_SECS and not hd["round"]:
            hd["round"] = True
            w = self.s.world
            need = w.exit_need(ex) if ex is not None else None
            # its key, if there's somewhere to get one (not "quest item?" — that ended the Go to with Revolution there
            # to bash it: partyB P4)
            if need and self.errands.source_for(need[0], near=room) and self._fetch_door_key(room, d, ex):
                self._help_door = None
                return True
            if self.route_around(room, d, f"the door {word} didn't open for {names}"):
                self._help_door = None
                return True
            self.log(f"The door {word} is the only way — {names} keep at it")
        if el >= self.HELP_MAX:
            self._help_door = None
            self.stop(f"Stopped: the door {word} is locked — {names} couldn't open it in {self.HELP_MAX // 60} min")
            return True
        if hd["asked"] and now >= hd["next"]:
            hd["next"] = now + 3.0
            self._opening_dir = d
            self.send(f"open {word.lower()}")        # (try it while they work: a picked lock still needs opening)
        self._locked_dir = d                         # (back here next tick: the "locked" answer doesn't pace this)
        verb = "picking" if (ex is not None and not re.search(r"/strength", ex.etype or "", re.I)) else "bashing"
        self.status = (f"Door {word} locked — {names} {verb} it" if hd["asked"]
                       else f"Door {word} locked — waiting for {names} to {verb[:-3]} it")
        self._last_progress = now
        return True

    def _party_bash(self, d, strong=None, mine=True):
        """Leading and bashing a door: the party's MudPilots in the room bash it too (Dan, 2026-10-30) — every
        bash is a roll on that player's strength, so more hands get it open sooner. Asked again every 20 s."""
        cfg, st = self.cfg, self.st
        if not getattr(cfg, "party_bash_help", True) or not self.x.leading():
            return
        hb = getattr(self, "_bash_help", None)
        now = time.time()
        if hb and hb[0] == st.room and hb[1] == d and now - hb[2] < 20:
            return
        try:
            peers = {p.lower() for p in self.s.partysync.peers}
        except Exception:
            peers = set()
        here = {p.split()[0].lower() for p in ((st.view.players if st.view else []) or []) if p}
        me = (cfg.my_name or "").lower()
        helpers = [n for n in (st.party or {}) if n.lower() != me and n.lower() in peers and n.lower() in here]
        if strong:
            # the door wants more strength than yours: the ones who have it — and say so if they're not here
            helpers = [n for n in helpers if n.lower() in {x.lower() for x in strong}]
            if not helpers and self.ready("bash_wait_strong", 20):
                self.log(f"The door needs {', '.join(strong)} to bash it — waiting for them here")
        if not helpers:
            return
        word = DIR_WORDS.get(d, d)
        # each helper does what they're good at: a picker picks, a strong one bashes (Dan, 2026-11-01 — the party
        # sync tells the leader everyone's strength and picklocks)
        rr_ = self.s.world.room(st.room) if st.room else None
        dm = self.DOOR_NEED_RE.search(((rr_.exits.get(d).etype if rr_ and rr_.exits.get(d) else "") or ""))
        need = int(dm.group(1)) if dm and dm.group(1).isdigit() else 0
        try:
            info = {k.lower(): v for k, v in self.s.partysync.info().items()}
        except Exception:
            info = {}
        how = []
        try:
            selfhelp = {k.lower() for k, p in self.s.partysync.peers.items() if p.get("doorhelp")}
        except Exception:
            selfhelp = set()
        for n in helpers[:5]:
            i = info.get(n.lower(), {})
            # (12-20, Dan: a door only Tommy could bash — 71 strength, the leader 60 — got "Asked Tommy (by itself)"
            #  for a minute while the leader only typed 'open'; Tommy bashes along when it *sees* a bash, so nothing
            #  happened and the party went off for the key through a boss fight. mine=False: we aren't bashing it)
            if mine and n.lower() in selfhelp and not (dm and not dm.group(2)):
                # (12-10) a MudPilot that bashes along by itself when it sees us bash: no '@do bash' (an extra bash
                # on a door that's open by then costs them HP too)
                how.append(f"{n} (by itself)")
                self._bash_help = (st.room, d, now)
                continue
            pick_ok = need and int(i.get("pick") or 0) >= need
            bash_ok = not dm or (dm.group(2) and (not need or int(i.get("str") or 0) >= need))
            if need and i.get("str") is not None and not (pick_ok or bash_ok):
                continue                             # (the prismatic dragon's door, 201: nobody's bash does a thing)
            verb = "pick" if pick_ok and not bash_ok else "bash"
            if dm and not dm.group(2):
                verb = "pick"                        # '[or 100 picklocks]': bashing it only hurts
            self.send(f"/{n} @do " + "^M".join([f"{verb} {word}"] * self.PARTY_BASH))
            how.append(f"{n} ({verb})")
            self._bash_help = (st.room, d, now)
        if how:
            self.log(f"Asked {', '.join(how)} to help with the door {word}")

    RUSH_TRIES = 8          # (Dan, 2026-11-20: redoing a timed gate is normal here — never wait on a human)

    def _rushing(self):
        """The lever gate this step is part of, between the first lever and going through (Dan, 2026-10-30: the
        mummy's gate 1/1056 N — levers in 1/1038 and 1/1044 — shuts on a timer; walking too slowly missed it)."""
        return self._rush_gate(hurry_only=True)

    def _rush_gate(self, hurry_only=False):
        mp = self.path if self.walking else None
        for r in (getattr(mp, "rush", None) or []):
            if hurry_only and not r.get("hurry", True):
                continue                             # (a loop's lever-and-alcove: retried, not hurried)
            if r["first"] <= self.idx <= r["gate"]:
                return r
        return None

    def _rush_retry(self) -> bool:
        """'No exit in that direction' at a lever gate: it shut before we got there — back round the levers."""
        r = self._rush_gate()
        if not r or self.idx != r["gate"] or self.st.room not in (None, r["room"]):
            return False
        if self.pilot.on():
            return False                             # Go to: the pilot goes back round the actions itself
        r["tries"] = r.get("tries", 0) + 1
        d = DIR_WORDS.get(r["dir"], r["dir"])
        if r["tries"] > self.RUSH_TRIES:
            self.stop(f"Stopped: the {d} gate in {r['room'][0]}/{r['room'][1]} shut before we got there "
                      f"{self.RUSH_TRIES} times")
            return True
        if r.get("hurry", True):
            self.log(f"The {d} gate shut before we got there — pulling the levers again, faster "
                     f"(try {r['tries'] + 1} of {self.RUSH_TRIES + 1})")
        else:
            self.log(f"No way {d} yet — back to pull the lever again (try {r['tries'] + 1} of {self.RUSH_TRIES + 1})")
        self.idx = r["begin"]
        self._resends, self._expect_seq = (None, 0), None
        self.st.pending.clear()
        return True

    def _must_fight_here(self) -> bool:
        """Can't walk away: held / knocked down / pinned ourselves, or a party member is held."""
        member_held = time.time() < getattr(self, "_member_down_until", 0) or             "member down" in (getattr(self, "holds", None) or {})
        return bool(member_held or self._pinned() or self._held_now())

    def _leave_alone(self, mobs):
        """mobs less the ones nobody attacks (board_fixes.LEAVE_ALONE — jeweled vipers), unless we must fight here."""
        from .board_fixes import LEAVE_ALONE
        if not mobs or not any(((m[1] or {}).get("name") or m[0] or "").lower() in LEAVE_ALONE for m in mobs):
            return mobs
        if self._must_fight_here():
            return mobs
        keep = [m for m in mobs if ((m[1] or {}).get("name") or m[0] or "").lower() not in LEAVE_ALONE]
        if self.ready("leave_alone_said", 30):
            self.log("Leaving the jeweled vipers alone (immune to magic, not worth it) — fighting them only if "
                     "someone's pinned")
        return keep

    def _no_attack_room(self) -> bool:
        """A room nobody attacks in (board_fixes.NO_ATTACK_ROOMS — the jungle's snake pit), walking or following:
        straight through. Fight only when you can't get out (held / knocked down / pinned) or a party member is held."""
        from .board_fixes import NO_ATTACK_ROOMS
        k = self.st.room
        want = NO_ATTACK_ROOMS.get(k) if k else None
        if not want:
            return False
        r = self.s.world.room(k)
        if not r or (r.name or "") != want:
            return False
        member_held = time.time() < getattr(self, "_member_down_until", 0) or \
            "member down" in (getattr(self, "holds", None) or {})
        if member_held or self._pinned() or self._held_now():
            if self.ready("no_attack_fight_said", 20):
                self.log(f"{r.name}: {'a party member is held' if member_held else 'can’t get out'} — fighting here")
            return False
        if self.st.view and self.st.view.monsters and self.ready("no_attack_said", 30):
            self.log(f"{r.name} ({k[0]}/{k[1]}): never fighting here — straight through")
        return True

    def _step_flag(self, name) -> bool:
        if not self.walking or not self.path or not self.path.steps:
            return False
        i = min(self.idx, len(self.path.steps))     # (0.8.225, logs: the lap's last step — idx is past it in flight)
        if name in ("NOATTACK", "DONTREST") and i > 0 and any(p and p[0] == "move" for p in self.st.pending) and \
                (not self.st.view or (self.st.view.t or 0) < (self._step_sent_at or 0)):
            i -= 1          # (0.8.224, real logs — 1,925 chai cast at a No-attack room's monsters on the way out: the
                            #  move is on its way, so we still stand in the room the last step left from)
        if i >= len(self.path.steps):
            return False
        stp = self.path.steps[i]
        on = stp.flag(name) or (name in ("NOATTACK", "DONTREST") and bool(stp.room)
                                and stp.room in self._runthru_rooms())
        # a run-through room (loop editor, 0.8.211): no fighting, no resting — straight out the other side
        if on and name == "NOATTACK" and self._pinned():
            if self.ready("pinned_said", 20):
                self.log("Pinned in a no-attack room (knocked down / can't get out while being hit) — fighting back")
            return False
        return on

    STUCK_AFTER = 2       # a move sent this long ago that didn't take
    PINNED_AFTER = 4      # hit in the same room this long, whatever the reason

    def _pinned(self) -> bool:
        """Can't move: knocked down / held / stunned — fight at once, hit yet or not — or being hit with the path's
        move sent STUCK_AFTER s ago and still here (or PINNED_AFTER s in the room). No attack is for running
        through, not for lying there taking it (Dan, 2026-11-20: Miserable PVE knocked down in the zombie pen's
        no-attack room, 920 -> 88 HP in 33 s without a swing or a spell, then died a room later; "attack
        immediately as soon as he gets knocked down, held, or otherwise can't move")."""
        if self._knocked_down_now():
            return True
        if not getattr(self, "_being_hit", False):
            return False
        room, since = getattr(self, "_room_at", (None, 0))
        if room is None or room != self.st.room:
            return False
        now = time.time()
        sent = getattr(self, "_step_sent_at", 0) or 0
        return (sent > since and now - sent >= self.STUCK_AFTER) or now - since >= self.PINNED_AFTER

    def _runthru_rooms(self) -> set:
        """This path's run-through rooms (loop editor): entered just after a combat round goes off and left
        before the next one, so no round lands there (Dan, 2026-11-19)."""
        mp = self.path
        if not mp:
            return set()
        from .extras import room_text
        key = (os.path.basename(mp.filename) if getattr(mp, "filename", None) else mp.title).lower()
        out = {room_text(t) for t in ((self.cfg.loop_runthru or {}).get(key) or [])} - {None}
        bp = getattr(self, "_boss_pass", None)
        if bp and bp[0] is mp:
            out |= bp[1]                             # boss rooms we're only passing through (_boss_ahead)
        return out

    RUNTHRU_PER_ROOM = 1.0       # seconds to allow for walking into a room and out again
    RUNTHRU_MARGIN = 0.8

    def _round_left(self):
        """(seconds to the next combat round, round length), or None when the beat isn't known. The combat clock
        first (rounds seen landing); else the server tick, which regen ticks while resting keep on the beat too."""
        clock = getattr(self.s, "clock", None)
        try:
            left = clock.left() if clock else None
        except Exception:
            left = None
        if left is not None:
            return left[0], clock.period
        stk = getattr(self.s, "servertick", None)
        try:
            ph = stk.phase_now() if stk else None
        except Exception:
            ph = None
        if ph is None:
            return None
        p = stk.period
        return p - ph[1], p

    def _round_wait(self, step, rt: set) -> bool:
        """Hold before stepping into a run-through room until a combat round has just gone off, so we're in and
        out (every run-through room in a row) before the next one. False = go now."""
        left = self._round_left()
        dest = step.dest
        if left is None:
            if self.ready(f"rt_noclock_{dest}", 60):
                self.log(f"Run-through room {dest[0]}/{dest[1]}: no round timing yet (no fight seen lately) — "
                         f"going straight through")
            return False
        n, mp, i = 0, self.path, self.idx
        while i < len(mp.steps) and mp.steps[i].dest in rt and n < 6:
            n, i = n + 1, i + 1
        rem, period = left
        need = min(period - 0.4, self.RUNTHRU_MARGIN + self.RUNTHRU_PER_ROOM * max(n, 1))
        now = time.time()
        held = getattr(self, "_rt_hold", None)
        if not held or held[0] != (dest, self.idx):
            held = self._rt_hold = ((dest, self.idx), now)
        if rem >= need or now - held[1] > period * 3:
            self._rt_hold = None
            return False                             # a round only just went off: in and out before the next
        self.status = f"Timing the round: into {dest[0]}/{dest[1]} in {rem:.1f}s"
        return True

    def _index_for_current(self, start=0):
        st, mp = self.st, self.path
        if not mp:
            return None
        here = st.room
        n = len(mp.steps)
        # nearest step first (a step or two either side), not the first match round the loop: a loop
        # through look-alike rooms (Rotting Glade, Trail…) shouldn't jump 20 steps back on a hiccup
        order = [start % n]
        for k in range(1, n):
            order.append((start + k) % n)
            order.append((start - k) % n)
        order = list(dict.fromkeys(order))
        if here:
            for j in order:
                if mp.steps[j].room == here:
                    return j
            return None
        # location ambiguous: a path planned on MME's map knows its rooms — one of the candidates must be
        # a step's room (look-alikes share a hash, so the hash alone could jump 100 steps ahead)
        if getattr(mp, "resolve_note", "") == "built from MME" or mp.title.startswith("Go to "):
            cands = set(st.candidates or [])
            for j in order:
                if mp.steps[j].room in cands:
                    return j
            return None
        hashes = {self.s.world.room(c).mega_hash for c in st.candidates if self.s.world.room(c)}
        cands = {tuple(c) for c in st.candidates or []}
        # (pathfiles hunt 11-29 #6) a step whose resolved room is one of the tracker's candidates is exact; a hash
        # match on a step resolved to a room we can't be in is only a fallback (nearest exact one wins over it)
        fallback = None
        for j in order:
            r_ = mp.steps[j].room
            if r_ and tuple(r_) in cands:
                return j
            if mp.steps[j].hash in hashes:
                if not r_ or not mp.resolved:
                    return j                      # nothing better known about this step: the hash is all we have
                if (self.locate_off() or not (self.cfg.locate_cmd or "").strip()):
                    # (stock_boards 2026-12-06, no 'pro': knocked into the Undermountain Caverns, rooms that only look
                    #  like steps 48 and 53 — it walked NE, SW, NE… 14 times "Resynced to step 48/66 / 53/66" and
                    #  stopped. The step's own room isn't one we could be in: not that step)
                    continue
                if fallback is None:
                    fallback = j
        return fallback

    RESYNC_STICK_SECS = 10

    def _resync_hysteresis(self, mp, here, j, now):
        """A loop that passes the same room twice (a dead end: Jungle Trail 13/782 is steps 2 and 4): after a silent
        move the tracker still says that room, and the nearest matching step alternated with each step sent —
        'Resynced to step 2/4' ↔ '4/4', SW/NE ~40 times in 3 s, and the resend guard never tripped because the move
        kept changing (simwalk 11-30 N1). Still in the room we last resynced in, a few seconds on: keep that step, so
        the same move repeats and the resend guard looks / asks 'pro' as it should."""
        if j is None or not mp or not here:
            return j
        lr = getattr(self, "_last_resync", None)
        try:
            if (lr and lr[3] is mp and lr[0] == here and now - lr[2] < self.RESYNC_STICK_SECS and lr[1] != j
                    and lr[1] < len(mp.steps) and mp.steps[lr[1]].room
                    and tuple(mp.steps[lr[1]].room) == tuple(here)):
                if self.ready("resync_stick", 10):
                    self.log(f"Resync: staying on step {lr[1] + 1}/{len(mp.steps)} — {here[0]}/{here[1]} is on the "
                             "loop twice and the room hasn't changed")
                j = lr[1]
        except Exception:
            pass
        if not lr or lr[1] != j or lr[0] != here or lr[3] is not mp:
            self._last_resync = (here, j, now, mp)
        return j

    def _lost_lookalike_goto(self, mp, step, now) -> bool:
        """Knocked off a path into look-alike rooms on a board with no 'pro' (stock MajorMUD): nothing ever tells
        them apart while we stand still, so it pressed Enter for 60 s and stopped — 7 of the first 15 stock loops
        knocked 3-6 rooms off (stock_boards 2026-12-06). Go to the nearest room of the path instead: Go to plans from
        the likeliest look-alike and the next room shows which it was; the path carries on when we get there."""
        st = self.st
        cands = sorted({tuple(c) for c in (st.candidates or [])})
        no_pro = self.locate_off() or not (self.cfg.locate_cmd or "").strip()
        if (not no_pro or not 2 <= len(cands) <= 12 or now - self._last_progress < 4
                or not self.ready("lost_lookalike_goto", 20)):
            return False
        w = self.s.world
        rooms = {tuple(s.room) for s in mp.steps if s.room}
        tgt, seen, frontier = None, set(cands), list(cands)
        for _ in range(12):                          # the path's room nearest any of them
            hit = sorted(c for c in frontier if c in rooms)
            if hit:
                tgt = tuple(step.room) if step.room and tuple(step.room) in hit else hit[0]
                break
            nxt = []
            for k in frontier:
                r = w.room(k)
                for ex in (r.exits.values() if r else []):
                    to = tuple(ex.to) if getattr(ex, "to", None) else None
                    if to and to not in seen:
                        seen.add(to)
                        nxt.append(to)
            frontier = nxt
        tgt = tgt or (tuple(step.room) if step.room else None)
        if not tgt:
            return False
        self.log(f"Lost among {len(cands)} look-alike rooms and this board has no 'pro' — Go to {tgt[0]}/{tgt[1]} "
                 f"on the path, then carry on")
        self.goto_bg(tgt, then=mp)
        return True

    def _loop_rooms_near(self, here, mp, depth=3) -> bool:
        """A room of this path within `depth` moves of here, on MME's map."""
        w = self.s.world
        rooms = {tuple(s.room) for s in mp.steps if s.room}
        if not rooms or not here:
            return False
        seen, frontier = {tuple(here)}, [tuple(here)]
        for _ in range(depth):
            nxt = []
            for k in frontier:
                r = w.room(k)
                for ex in (r.exits.values() if r else []):
                    to = tuple(ex.to) if getattr(ex, "to", None) else None
                    if to and to not in seen:
                        if to in rooms:
                            return True
                        seen.add(to)
                        nxt.append(to)
            frontier = nxt
        return False

    def _anchor(self) -> bool:
        """If we're in a room whose hash matches a step but the path was resolved to a
        look-alike area, re-resolve it from where we really are."""
        here, mp = self.st.room, self.path
        if not here or not mp:
            return False
        if getattr(mp, "resolve_note", "") == "built from MME" or mp.title.startswith("Go to "):
            # a path planned on MME's map already knows its rooms: off it means walk back (replan), never
            # 'this look-alike room must be step 150' — the Great Pyramid is all the same room
            return False
        if any(s.room == here for s in mp.steps):
            return False
        if self._loop_rooms_near(here, mp):
            # a room of the path a step or three away (started beside the loop on the Ocean Floor's open grid): walk
            # back to it — re-anchoring here slid the whole lap onto a parallel look-alike column (m1617c R1, OCDWLOOP)
            return False
        h = self.s.world.room(here).mega_hash
        n = len(mp.steps)
        for k in range(n):
            j = (self.idx + k) % n
            if mp.steps[j].hash == h and anchor_path(self.s.world, mp, j, here):
                self.idx = j
                self.log(f"Path re-anchored at step {j + 1} on {here[0]}/{here[1]}")
                return True
        return False

    # ---------------------------------------------------------- what's holding the walk (pMUD-style)
    def hold(self, source: str, why: str):
        """Something asks the walk to wait. Only that source's release() lets it go again."""
        self.holds = getattr(self, "holds", {})
        if source not in self.holds:
            self.log(f"Walk held by {source}: {why}")
        self.holds[source] = (why, time.time())

    def release(self, source: str):
        h = getattr(self, "holds", {})
        if h.pop(source, None):
            self.log(f"Walk hold released: {source}")

    def regroup_hold(self):
        """After a MudPilot restart the leader waits in place for the party it had, re-inviting them, instead of
        looping solo (Dan, 2026-10-28: Miserable ran off before Buddy was back in the realm). Returns the names
        still missing, or None. Gives up after comeback_wait_mins so a follower who never comes doesn't hang us."""
        rg = getattr(self.s, "_regroup", None)
        if not rg or not self.cfg.reinvite_after_reconnect:
            return None
        now, st = time.time(), self.st
        party = {n.lower() for n in (st.party or {})}
        missing = [n for n in rg["names"] if n.lower() not in party]
        if not missing or now > rg["until"]:
            if missing:
                self.log(f"Regroup: {', '.join(missing)} didn't come back in {self.cfg.comeback_wait_mins:g} min "
                         "— carrying on without them")
            self.s._regroup = None
            return None
        if now - rg.get("asked", 0) > 6:
            rg["asked"] = now
            here = {p.split()[0].strip(".,").lower() for p in (st.view.players if st.view else []) if p.split()}
            for n in missing[:5]:
                if n.lower() in here:
                    self.send(f"invite {n}")          # in the room with us: invite (session adds the @join)
            self.status = f"Regrouping after restart — waiting for {', '.join(missing)}"
        return ", ".join(missing)

    DOWN_MAX_SECS = 600

    def member_downed(self, name):
        """'Tank drops to the ground!' — a party member is mortally wounded and can't move. Stay with them until a
        'par' shows them back up: the healers heal them meanwhile, and if the game took them out of the party they're
        invited back (Dan, 12-21: "heal him and invite him back to party"). Omni 12-21 05:38: the leader aided Tank,
        then walked on to fetch Dimebag; Tank lay at -2 HP alone, dropped out of the party and was found by a dragon."""
        d = self.__dict__.setdefault("_downed", {})
        k, now = name.lower(), time.time()
        if k not in d:
            self.log(f"{name} is down — staying with them till they're back up")
        d[k] = {"name": name, "t": now, "room": tuple(self.st.room) if self.st.room else None, "inv": 0}
        self._cool["par"] = now - float(self.cfg.party_check_secs or 5) + 1
        self._par_soon_until = now + 20                # their HP soon, so the heal goes out

    def downed_hold(self):
        """Names of party members down in this room that the walk waits for, or None. Up = a 'par' since they went
        down shows them above 0 HP. Out of the party but still lying here = invited back. Gone from the room and the
        party (hung up, logged off) or we were moved away = the comeback's job, not this."""
        d = getattr(self, "_downed", None)
        if not d:
            return None
        st, now = self.st, time.time()
        v = st.view
        here = {p.split()[0].strip(".,").lower() for p in ((v.players if v else None) or []) if p.split()}
        party = {n.lower(): rec for n, rec in (st.party or {}).items()}
        waiting = []
        for k, r in list(d.items()):
            name = r["name"]
            if now - r["t"] > self.DOWN_MAX_SECS:
                self.log(f"{name} has been down {self.DOWN_MAX_SECS // 60} min — not waiting any longer")
                d.pop(k, None)
                continue
            if r["room"] and st.room and tuple(st.room) != r["room"]:
                d.pop(k, None)                         # we're somewhere else now (fled, teleported): comeback's job
                continue
            rec = party.get(k)
            if rec and float(rec.get("t") or 0) > r["t"] and not rec.get("guess") and (rec.get("hp") or 0) > 0:
                self.log(f"{name} is back up ({rec.get('hp')}%) — carrying on")
                d.pop(k, None)
                continue
            if not rec and k not in here:
                d.pop(k, None)                         # not here and not in the party: hung up / logged off
                continue
            if not rec and now - r["inv"] > 15:
                # the game took them out of the party while they lay here: ask them back in (the join comes
                # as soon as they can act again)
                if not r["inv"]:
                    self.log(f"{name} isn't in the party any more — inviting them back")
                r["inv"] = now
                self.send(f"invite {name}")
            waiting.append(name)
        return ", ".join(waiting) or None

    def walk_holds(self) -> dict:
        """Every reason the walk is waiting right now, by who asked: {source: why}. The walk runs only
        when this is empty — combat ending can't restart a walk a dropped member or a message rule is holding."""
        st = self.st
        out = {k: v[0] for k, v in getattr(self, "holds", {}).items()}
        hold = self.s.remote.holding()
        f = getattr(self.s.comeback, "fetch", None)
        if hold and f and f.get("phase") == "going" and f.get("name", "").lower() == hold.lower():
            hold = None     # they said @wait (can't move) and @comeback: we're walking to them — that's the point
        if f and f.get("phase") == "going" and f.get("name") and \
                str(out.get("member down", "")).lower().startswith(f["name"].lower() + " "):
            # same for a knock-down that split the party: walking back the one room to them isn't leaving them
            # behind — held here, it stood a room away for the full 30 s while they were up after ~10 (and Dan
            # pressed Stop: party 12-05 22:57; 14 of 22 knock-downs on 12-05/06 waited out the 30 s)
            out.pop("member down")
        if hold:
            out["party @wait"] = f"waiting for {self.s.remote.hold_text(hold)}"
        held = self.s.msgrules.holding_walk()
        if held:
            out["message rule"] = held
        gone = self.s.comeback.holding() if (self.loop or (self.path and self.path.title.startswith("Go to "))) else None
        if gone:
            out["comeback"] = f"waiting for {gone} (regrouping)"
        rg = self.regroup_hold()
        if rg:
            out["regroup"] = f"waiting for {rg} after restart"
        dn = self.downed_hold()
        if dn:
            out["member down (bleeding)"] = f"{dn} is down — staying with them"
        if st.hp is not None and st.max_hp and st.hp <= 0:
            out["mortally wounded"] = "HP 0 or below"        # (0.8.202: at 0 too; max_hp: no prompt read yet)
        if out and self.in_deadly():
            # standing still here kills you (the underwater passage drowns you in ~15 s): nothing holds the walk
            return {k: v for k, v in out.items() if k == "mortally wounded"}
        return out

    def walk(self, mobs, in_range):
        st, cfg, mp = self.st, self.cfg, self.path
        now = time.time()
        if getattr(self, "_lure", None):
            return                             # luring: the step back in is the lure's (see _lure_tick)
        if getattr(self, "_planning", False):
            self.status = "Calculating route — one moment please…"
            return                             # the new route is on its way (bgplan): don't walk the old one
        if self._bs_pending(now):
            # our own backstab is still to land: a step now throws it away (12-12, Sneak by walked out of the room
            # between 'bs small sandworm' / *Combat Engaged* and the backstab going off)
            self.status = "Backstabbing — waiting for it to land"
            self._last_progress = now
            return
        jw = getattr(self.s, "_join_watch", None) or {}
        waiting = [n for n, w in jw.items() if now - w.get("t0", w["t"]) < self.JOIN_WAIT]
        if waiting and self.x.leading() and not self.in_deadly():
            # invited and not following yet ('X started to follow you.' not seen): don't leave them behind
            # (Dan, 2026-10-30: 'if one of them had lagged out and didn't join would he still have gone?')
            self.status = f"Waiting for {', '.join(waiting)} to join"
            return
        if getattr(self, "_drift_release_at", 0) and now >= self._drift_release_at:
            self._drift_release_at = 0
            self.release("drift")
        if getattr(self, "_route_warn_until", 0) and now >= self._route_warn_until:
            self.log("Route warning: not cancelled — walking on")
            self.route_warn_answer(True)        # (the window's timer missed it: no answer = go)
        if getattr(self, "_member_down_until", 0) and now >= self._member_down_until:
            self._member_down_until = 0
            self.release("member down")
        holds = self.walk_holds()
        if holds:
            self.status = "Waiting — " + "; ".join(holds.values())
            self._last_progress = now
            if "message rule" not in holds and "mortally wounded" not in holds:
                self.idle_regen(mobs)
            return
        if now - getattr(self, "_user_moved_at", 0) < float(cfg.pause_on_typed_move or 0):
            self.status = "You're driving — waiting a moment"
            self._last_progress = now
            return
        if self._at_sea(now):
            return
        self._confirm_arrival()
        if self._waiting_for_party_through(now):
            return
        if now - (getattr(st, "cant_act_at", 0) or 0) < 3:
            # 'You are fast asleep.' / 'You are paralyzed!' / 'You are too stunned to move anywhere!': the game ate the
            # move — not the exit's fault; give it a moment instead of resending at once (0.8.202, Wayfarer)
            self.status = "Can't act right now — trying the step again in a moment"
            self._last_progress = now
            return
        if not any(e[0] == "move" for e in st.pending) and not self._awaiting_move(now):
            if st.pending and now - getattr(st, "_sent_at", 0) < 2.0:
                return                               # a look's answer is on its way — no need to time the step out
            st.pending.clear()                       # only looks left over (their rooms already came in): go on
        if st.pending or self._awaiting_move(now):
            # waiting for the result of the last move
            if now - self._step_sent_at > cfg.step_timeout:
                self.log("Step timed out — refreshing")
                self._step_timeouts = getattr(self, "_step_timeouts", 0) + 1   # (pilot._likeliest: not that one)
                st.pending.clear()
                self._expect_seq = None
                self.send("")
                self._step_sent_at = now
            return
        if now < getattr(self, "_door_wait_until", 0):
            self.status = "Waiting for the door"
            return                                   # open / pick / bash went out: hear what happened before moving
        if st.room != self._lock_room:
            self._lock_tries, self._lock_room = {}, st.room
        if self._locked_dir and self._timed_door(st.room, self._locked_dir):
            d, self._locked_dir = self._locked_dir, None
            n = self._lock_tries.get(d, 0) + 1
            self._lock_tries[d] = n
            tr_ = self.__dict__.setdefault("_timed_round_at", {})
            if n > self.TIMED_TRIES and n <= 40 and now - tr_.get((st.room, d), 0) >= self.TIMED_ROUND_SECS:
                # 0.8.224 (Dan, regression walks): the pyramid's timed doors are spliced back into the new route, so
                # going round put the same door back and it re-planned every tick (~12 log lines a second for minutes).
                # Once every TIMED_ROUND_SECS; 'open' every 2 s in between, as before the retries ran out
                tr_[(st.room, d)] = now
                if self.route_around(st.room, d, f"the door {DIR_WORDS.get(d, d)} didn't open ({n - 1} tries)"):
                    return                             # another way round: don't stand here trying for 2 minutes
            if n > 40 and now - tr_.get((st.room, d), 0) >= self.TIMED_ROUND_SECS:
                tr_[(st.room, d)] = now                # (0.8.224.3, loops hunt: the 10 s limit held after try 40 too)
                if not self.route_around(st.room, d, f"the door {DIR_WORDS.get(d, d)} never opened"):
                    self.stop(f"Stopped: the door {DIR_WORDS.get(d, d)} never opened (tried 'open' for 2 minutes)")
                return
            # a door nobody can pick or bash ('[1000 picklocks/strength]'): it's opened some other way, or on a timer
            # (the Great Pyramid's). Try 'open' every few seconds — never walk into it while it's closed (Dan,
            # 2026-11-01: Buddy sent 'e' into the Slum Street Rusted Gate, 1/1169, ~80 times, never 'open east')
            self.status = f"Door {DIR_WORDS.get(d, d)} closed — trying to open it ({n})"
            self._timed_retry_at = now + 2.0
            self._timed_dir = d
            return
        if getattr(self, "_timed_dir", None) and st.room:
            if now < getattr(self, "_timed_retry_at", 0):
                return
            d, self._timed_dir = self._timed_dir, None
            self._opening_dir = d
            self.send(f"open {DIR_WORDS.get(d, d).lower()}")
            self._door_wait_until = now + 2.5
            return
        if self._locked_dir:
            d, self._locked_dir = self._locked_dir, None
            n = self._lock_tries.get(d, 0)
            key = self._door_key(st.room, d)
            lk_ = self.__dict__.setdefault("_lock_keys", {})
            if key and lk_.get((st.room, d)) != key:
                # the key turned up while we stood here (dropped, or handed over): it gets its go — the tries so far
                # were counted without it, and n landed past 'use … key' (partyA #5, the Black House door)
                n = 0
                self._lock_tries.pop(d, None)
            lk_[(st.room, d)] = key
            k = 1 if key else 0                       # pMUD: the key first, then pick, then bash
            picks = int(cfg.attempt_pick or 0) if (cfg.pick_locks or self.can_pick_doors()) else 0
            bashes = int(cfg.attempt_bash or 0)
            rr_ = self.s.world.room(st.room) if st.room else None
            dx_ = rr_.exits.get(d) if rr_ else None
            at_ = self.s.world.action_at(dx_) if dx_ is not None else None
            if at_ and at_ != st.room and self.pilot.redo_remote(st.room, d):
                # opened from another room (a lever down the hall): not 'pull lever' here, not a bash — go and do it
                self._lock_tries.pop(d, None)
                return
            acts = dx_.action_cmds() if (dx_ is not None and dx_.kind == "door") else []
            unbashable = dx_ is not None and "1000 picklocks" in (dx_.etype or "").lower()
            dm = self.DOOR_NEED_RE.search((dx_.etype or "") if dx_ is not None else "")
            if dm and dm.group(1).isdigit() and not (st.strength or st.picklocks) and \
                    getattr(self, "_door_st", None) != (st.room, d):
                # what the door needs is known, your strength and picklocks aren't: 'st' first (Buddy, 2026-11-02:
                # ~20 bashes at the prismatic dragon's door, '[201 picklocks/strength]')
                self._door_st = (st.room, d)
                self._locked_dir = d
                self.send("st")
                self.status = f"Door {DIR_WORDS.get(d, d)} locked — checking your strength first"
                self._door_wait_until = now + 2.5
                return
            if dm and not dm.group(2):
                bashes = 0                            # '[or 100 picklocks]': no strength in it — bashing just hurts
            if dm and dm.group(1).isdigit() and dm.group(2) and st.strength and st.strength < int(dm.group(1)) \
                    and not self.door_hands(dx_):
                bashes = 0                            # too strong a door for you, and for everyone in the party
            if dm and dm.group(1).isdigit() and (st.picklocks or st.strength) and (st.picklocks or 0) < int(dm.group(1)):
                picks = 0                             # (party Miserable, picklocks 0, bashed the Black House door 3x)
            # your picklocks cover this door ('[or 41 picklocks/strength]', you have 60): picking is the first choice —
            # before the key, before bashing (Dan, 2026-11-01: Miserable PVE bashed with Pick locks ticked)
            pick_ok = bool(dm) and (st.picklocks or 0) > 0 and \
                (dm.group(1).lower() == "any" or (st.picklocks or 0) >= int(dm.group(1)))
            if pick_ok:
                picks = max(picks, int(cfg.attempt_pick or 0) or 3)
            weak = dm and dm.group(1).isdigit() and dm.group(2) and st.strength and st.strength < int(dm.group(1)) \
                and self.door_hands(dx_)
            # too weak for it yourself, someone in the party isn't: they bash, you try the door
            self._bash_by = weak if (weak and not key and not pick_ok) else None
            # only a follower can open it (too strong for you to bash, or picklocks-only and yours don't cover it):
            # they bash / pick it, paced on them — not on the instant "locked" answers to your 'open', which used the
            # tries up in ~1 s and called the Go to off (partyB P4, party3 D3, partyA #4)
            mine_ok = pick_ok or bool(dm and dm.group(1).isdigit() and dm.group(2)
                                      and (st.strength or 0) >= int(dm.group(1)))
            # (your strength not read: you bash it yourself, as before — test_only_door, the Darkwood tree house)
            known_ = bool(st.strength) if (dm and dm.group(2)) else bool(st.strength or st.picklocks)
            hands = self.door_hands(dx_) if (dm and dm.group(1).isdigit() and known_ and not key and not mine_ok
                                             and not acts
                                             and not unbashable and getattr(cfg, "party_bash_help", True)
                                             and self.x.leading()) else []
            if hands and self._door_helpers(st.room, d, hands, dx_, now):
                return
            if n == 0 and not key and not acts and dx_ is not None and dx_.kind == "key" and not dm and                     not self.can_pick_doors() and self._fetch_door_key(st.room, d, dx_):
                return                                # '(Key: 476)' alone: no bash opens it — its key first (12-06 hunt)
            if acts:
                # MME knows the room command that unlocks it ('turn stand'): that, then the door — never a bash
                order = ["^M".join(acts), "open {dir}"] * max(
                    [2] + [int(a.get("tries") or 0) for a in dx_.actions])   # (the crowbar's strength test: 4)
            else:
                order = [cfg.pick_cmd] * picks if pick_ok else []
                order += [f"use {key} {{dir}}"] * k
                if pick_ok:
                    order += [cfg.bash_cmd] * bashes  # (the picks went first)
                elif unbashable:
                    order += ["open {dir}"]           # 1000 picklocks/strength: no pick or bash will ever do it
                elif getattr(cfg, "bash_doors_first", True) and not self.can_pick_doors():
                    order += [cfg.bash_cmd] * bashes + [cfg.pick_cmd] * picks + ["open {dir}"]
                else:
                    order += [cfg.pick_cmd] * picks + [cfg.bash_cmd] * bashes
            ul = getattr(self, "_unlocked", None)
            if ul and ul[0] == st.room and ul[1] == d and now - ul[2] < 60:
                cmd = "open {dir}"                      # unlocked a moment ago (the key's gone): just open it
                self._unlocked = None
            elif n < len(order):
                cmd = order[n]
            else:
                if self._fetch_door_key(st.room, d, dx_):
                    return                            # its key: from the party, the floor, or whoever drops it
                if self.route_around(st.room, d, f"the door {DIR_WORDS.get(d, d)} won't open"):
                    return
                keep_bash = bool(cfg.bash_cmd and bashes and not unbashable and n < len(order) + 40)
                # (your picklocks cover it and bashing's no use: keep picking, as bashing keeps going — m14c M14C-2, an
                #  L60 thief left inside the Stone Barracks after 3 missed picks)
                keep_pick = bool(not keep_bash and pick_ok and cfg.pick_cmd and not unbashable and n < len(order) + 40)
                if not (keep_bash or keep_pick):
                    self.stop(f"Stopped: the door {DIR_WORDS.get(d, d)} is locked")
                    return
                # the only way there: keep bashing it (Dan, 2026-11-02: "Need to bash if its closed")
                cmd = cfg.bash_cmd if keep_bash else cfg.pick_cmd
                self._bash_by = None
            self._lock_tries[d] = n + 1
            self.status = f"Door {DIR_WORDS.get(d, d)} locked — {cmd.split()[0]} (try {n + 1})"
            if cmd == cfg.bash_cmd:
                self._party_bash(d, getattr(self, "_bash_by", None))
                hb = getattr(self, "_bash_help", None)
                if not (hb and hb[0] == st.room and hb[1] == d and now - hb[2] < 25):
                    self._bash_by = None      # nobody stronger was asked (not here, not a MudPilot): bash it yourself
            sent_cmd = "open {dir}" if (cmd == cfg.bash_cmd and getattr(self, "_bash_by", None)) else cmd
            for part in sent_cmd.format(dir=DIR_WORDS.get(d, d)).split("^M"):
                self.send(part)               # (your own bash would only hurt you: try the door while they bash)
            if key and sent_cmd.startswith("use ") and getattr(self, "_door_key_num", None):
                self._key_try = (tuple(st.room), d, self._door_key_num, now)   # its 'no effect' → _note_key_dud
            self._opening_dir = d
            self._door_wait_until = now + 3.0
            return
        dca_ = getattr(st, "door_closed_at", None)
        if st.door_closed_dir and dca_ and ((dca_[0] and st.room and tuple(dca_[0]) != tuple(st.room))
                                         or now - dca_[1] > 120):
            # a bump from another room, or long ago (Qzyphus 12-07: typed 'n' into a closed door, opened it by hand,
            # and 40 min later the next Go to sent 'pick north' at a plain exit in Small Path 16/340)
            st.door_closed_dir = None
        if st.door_closed_dir:
            d = st.door_closed_dir
            st.door_closed_dir = None
            mp_ = self.path
            if mp_ and mp_.steps and not self.detour and st.room:
                # the bumped move was this path's last step (walk moved idx on as it sent it): back to that step, so
                # once the door's open the walk goes through it, not on past the room behind it (loopsB B3: dead-end
                # rooms behind doors that weren't shown closed — Guest Quarters 8/688 — were skipped)
                p_ = (self.idx - 1) % len(mp_.steps)
                ps = mp_.steps[p_]
                if ps.room == st.room and (ps.dir or "").upper() == (norm_dir(str(d)) or str(d)).upper():
                    self.idx = p_
            if getattr(cfg, "bash_doors_first", True):
                self._locked_dir = d                 # bash first (closed doors here are nearly always locked)
                return
            self._opening_dir = d
            self.send(f"open {DIR_WORDS.get(d, d)}")
            self._door_wait_until = now + 2.5
            return
        if st.locate_until > now:
            # 'pro' is out: hear where we are before the next move — its answer clears the move queue, so a move sent in
            # between was lost, and in the dark the bot thought it never moved, walled a real exit and stopped (loopsC
            # LC2, Storm Mountain at 16/1020)
            self.status = "Checking location"
            return
        if self._room_task(now):
            return                                   # something to do here before going on (the floating key)
        if self.pilot.on() and self.pilot.prepare(now):
            return                                   # Go to: the pilot is finding out where we are (pilot.py)
        if self.s.scripters.trailing(mobs):
            return                                    # trailing someone scripting our loop, inside it (scripters.py)
        # follow a detour back onto the path first
        if self.detour:
            ex = self.detour[0]
            if now < (getattr(self, "_detour_wait_until", 0) or 0) and st.room == self._detour_from:
                self.status = "Waiting a moment before trying the way out again"
                self._last_progress = now
                return
            if st.room and st.room != self._detour_from:
                # did we arrive where we expected?
                if st.room == self._detour_expect:
                    self.detour.pop(0)
                    self._detour_fails = 0
                    self.__dict__.pop("_only_way_tries", None)
                    if not self.detour:
                        self.detour = None
                        self.idx = self._index_for_current(self.idx) or self.idx
                        return
                    ex = self.detour[0]
                else:
                    self.detour = None   # went somewhere else; recompute
                    return
            elif self._detour_from is not None:
                if not st.room:
                    # the move went somewhere we can't place: look, don't send the old move from who-knows-where
                    if self.ready("detour_look", 3):
                        self.send("")
                    if not self.locate_now("lost on a detour") and now - self._step_sent_at > 15:
                        self.detour = None
                    return
                sw = getattr(self, "_search_wait", None)
                if sw and sw["room"] == st.room and sw["dir"] == ex.dir:
                    self._send_exit(ex)              # still searching for it — not a failed move
                    return
                if st.move_failed == getattr(self, "_detour_fail_seen", None):
                    self._send_exit(ex)              # nothing failed since we last looked (e.g. a refresh)
                    return
                self._detour_fail_seen = st.move_failed
                # still in the room we left: that move failed (confusion eating it doesn't count, nor "You cannot do
                # that right now!" — 2026-11-30, PVE treasure digging: 'climb out' of the Dark Pit 13/322 refused while
                # a caipora was in the pit, counted twice, the pit's only exit planned round for 30 min, and the loop
                # stood there "lost and no route back to the path". Fight it, then climb.)
                if (now - getattr(st, "confused_fail_at", 0) > 6
                        and now - (getattr(st, "cant_act_at", 0) or 0) > 6):
                    self._detour_fails = getattr(self, "_detour_fails", 0) + 1
                rr_ = self.s.world.rooms.get(st.room) if st.room else None
                only_way = bool(rr_ is not None and len(rr_.exits) <= 1)
                if self._detour_fails >= 2 and not only_way:
                    # (2026-12-01 oneway_rooms hunt: other exits that only go in circles or deeper in count too — 1/9462
                    #  'climb ladder' out of the Musty Grottos 'dig grave' drops you in, 17/3236's four self-loops, the
                    #  Flame Pit: "You are held!" twice planned round it and the loop stopped "lost and no route back")
                    only_way = self._no_way_round(st.room, ex.dir)
                if self._detour_fails >= 2 and only_way:
                    # the room's only way out: planning round it leaves nowhere to go — keep trying it, slower
                    self._detour_fails = 0
                    # …but not for ever (review_1201: a climb that never works sent it 2 every ~5 s with the stall
                    #  watchdog held off, and the off-path retry of failed exits brought it straight back)
                    owt_ = self.__dict__.setdefault("_only_way_tries", {})
                    k_ = (tuple(st.room), ex.dir)
                    n_, t_ = owt_.get(k_, (0, now))
                    n_ = 0 if now - t_ > 120 else n_
                    owt_[k_] = (n_ + 1, now)
                    if n_ + 1 >= self.ONLY_WAY_TRIES:
                        owt_.pop(k_, None)
                        mv_ = ex.text_command if ex.kind == "text" and ex.text_command else DIR_WORDS.get(ex.dir, ex.dir)
                        why_ = (f"Stopped: '{mv_}' from {st.room[0]}/{st.room[1]} didn't work "
                                f"in {2 * self.ONLY_WAY_TRIES} tries, and it's the only way out")
                        self.stop(why_)
                        self.s.on_alert(why_)
                        return
                    self.log(f"Detour: {DIR_WORDS.get(ex.dir, ex.dir)} from {st.room[0]}/{st.room[1]} didn't work "
                             "twice — it's the only way out, trying again in a moment")
                    self._detour_wait_until = now + 5
                    return
                if self._detour_fails >= 2:
                    self._detour_fails = 0
                    self.s.world.fail_edge(st.room, ex.dir)
                    self.log(f"Detour: {DIR_WORDS.get(ex.dir, ex.dir)} from {st.room[0]}/{st.room[1]} didn't work "
                             "twice — planning round it")
                    self.detour = None
                    if self._drifted("detour"):
                        return
                    return
            self._send_exit(ex)
            return

        if self.idx >= len(mp.steps):
            last = mp.steps[-1].dest if mp.steps else None
            if last and st.room and st.room != last and not self.loop:
                # didn't actually make the final move — step back and retry
                j = self._index_for_current(0)
                if j is not None:
                    self.idx = j
                    return
            if self.loop and getattr(self, "_lap_sw", None) == (id(mp), st.steps_walked):
                # not a step walked since the last lap was counted: a retry of a last move that didn't land, not another
                # lap — each one counted, firing every lap-end hook (loopsA LA2: the Mummy regen loop's 'n', 4 laps in
                # 0.7 s). (Counted here, where idx wraps, so a last step that's gone round still counts: loopsD R1)
                self.idx = 0
                return
            if self.loop:
                self._lap_sw = (id(mp), st.steps_walked)
                self.idx = 0
                self.laps = getattr(self, "laps", 0) + 1
                rec = self.s.loopstats.lap_end(mp)
                self.s.autotune.lap_end()
                try:
                    self.s.advisor.lap_check(mp)
                except Exception as ex:
                    self.log(f"Advisor: {ex}")
                if self.stop_after_lap:
                    self.stop_after_lap = "clear"     # (stops below, in the first room that isn't a lair)
                if self.x.stash_at_lap_end(mp):
                    return
                if self.s.training.lap_end(mp):
                    return                            # a level banked: off to the trainer (training.py, 0.8.200)
                if self.s.trips.lap_end(mp):
                    return
                if self.lights.lap_end(mp):
                    return                            # short of a light strong enough for this loop: buy one
                if self.s.scrolls.lap_end(mp):
                    return                            # new spells to learn since the level-up: scroll shops
                if self._rotate(mp, rec):
                    return
            else:
                done = mp.title
                nxt = self.after_goto
                self.walking = False
                self.path = None
                self.after_goto = None
                self.status = f"Arrived: {done}"
                self.log(self.status)
                self._arrived_at = time.time()       # (comeback._scattered: a member who didn't make it)
                self._arrived_dest = mp.steps[-1].dest if (mp.steps and done.startswith("Go to ")) else None
                self._check_arrival_meetup(mp.steps[-1].dest if mp.steps else None)
                if done.startswith("Go to "):
                    self.switches_on("Arrived")
                if nxt:
                    self.start_path(nxt)
                return
        if self.stop_after_lap == "clear" and self.loop and self._lap_stop_here():
            return
        step = mp.steps[self.idx]
        if not step.move and (not step.room or st.room == step.room or
                              (not st.room and (not st.candidates or step.room in st.candidates))):
            # in its room: do the commands. Anywhere else (dig dropped you in a Dark Pit) the walker below gets
            # you back first — fight what's down there, 'climb out' — then digging carries on
            return self._stay_step(step, now)
        here = st.room
        mme_path = getattr(mp, "resolve_note", "") == "built from MME" or mp.title.startswith("Go to ")
        on_track = (here == step.room) if (here and step.room) else \
            (step.room in (st.candidates or []) if (mme_path and step.room) else
             any(self.s.world.room(c).mega_hash == step.hash for c in st.candidates if self.s.world.room(c)))
        if on_track and getattr(self, "_loop_reset_pending", None) is mp:
            self._begin_loop(mp)
        if on_track and getattr(self, "_stash_pending", None) is mp:
            # (None back = the pack isn't read yet — just back in after a restart: 'i' asked, tried again next step)
            if getattr(self.x, "_following", None) or \
                    self.stash.on_loop(mp, tell=getattr(self, "_stash_tell", False)) is not None:
                self._stash_pending = self._stash_tell = None
        if not on_track and self._anchor():
            return
        if not on_track:
            j = self._index_for_current(self.idx)
            j = self._resync_hysteresis(mp, here, j, now)
            if j is not None:
                if j != self.idx:
                    lc_, ah_ = getattr(st, "located", None), (j - self.idx) % len(mp.steps)
                    if not (0 < ah_ <= 5) and not (ah_ == len(mp.steps) - 1 and here == mp.steps[j].room) and \
                            not (lc_ and here and lc_[0] == here and now - lc_[1] < 20) and \
                            self.s.world.look_alike(here) and \
                            self.locate_now("the loop would jump to another step"):
                        # (loops_sim 12-01: knocked into look-alikes of two loop rooms far apart — Brackenfen 9810/9811
                        #  look like steps 60/10 — it walked SE, NW, SE… 14 times "Resynced to step 10/67 / 60/67",
                        #  then two drift holds, 45 s. A jump back or far ahead is checked with 'pro' first)
                        return
                    old, n_ = self.idx, len(mp.steps)
                    self.log(f"Resynced to step {j + 1}/{n_}")
                    self.idx = j                      # take the new place first — a held tick mustn't log it again
                    ahead = (j - old) % n_
                    # a step or few further on (the move went through, we just missed the room coming in) is
                    # progress, not drift; backwards, or a big jump, is being knocked off the path
                    # (2026-11-30 sim walk: one step back to the room the move was sent from = it didn't go —
                    #  'Your path is blocked.' 4 times made 7 'drifts' and held the loop ~30 s; the resend guard
                    #  deals with a move that won't go)
                    stayed = ahead == n_ - 1 and here is not None and here == mp.steps[j].room
                    if not (0 < ahead <= 5) and not stayed and self._drifted("resync"):
                        return
                self.idx = j
                step = mp.steps[j]
            elif here and mp.resolved:
                if now - getattr(self, "_replan_at", 0) < 0.8:
                    return                           # replan at most every 0.8 s
                self._replan_at = now
                # 0.8.225.1 (Dan: Miserable PVE's treasure digging kept stopping): a dig that drops you into the Dark Pit
                # is the loop working, not being knocked off it — every lap's climb out counted, 7 in 5 min stopped it
                dug = now - getattr(self, "_dig_at", 0) < self.DIG_DROP_SECS
                if not dug and self._drifted("detour"):
                    return
                targets = {s.room for s in mp.steps if s.room}
                route = self.back_route(here, targets)
                fe_ = getattr(self.s.world, "failed_edges", None)
                if not route and fe_:
                    # (oneway_rooms, 12-01: as Go to does — exits that failed earlier are 'another way first'; when
                    #  they're the only way back (a pit's 'climb out', a grotto's ladder), try them again, don't stop)
                    saved_ = dict(fe_)
                    fe_.clear()
                    self.s.world.forget_routes()
                    route = self.back_route(here, targets)
                    if route:
                        self.log(f"Off path at {here[0]}/{here[1]} — the only way back goes through exits that failed "
                                 "earlier — trying them again")
                    else:
                        fe_.update(saved_)
                        self.s.world.forget_routes()
                if route and self.loop and step.room and step.room != here:
                    # knocked off mid-lap: back to the step we were on when that's only a little further, not the
                    # nearest loop room anywhere — that skipped a whole spur of the lap (dark3 D2, JTVELOO2)
                    own = self.back_route(here, step.room)
                    if own and len(own) <= len(route) + 3:
                        route = own
                need_ = self._detour_needs_goto(here, route) if route else None
                if need_:
                    # (2026-11-30 sim walk: the way back went through 16/551 N, opened by 'tear bark' in 16/569 (Hill
                    #  Giant Chief loop), or over the Terra Fuego boat (Tidepool, Stonecaps…) — a detour only does
                    #  what's done in its own room and knows nothing of voyages: it walked into the wall / sat aboard
                    #  'lost' and stopped. A Go to does both; the loop picks up when it gets there)
                    tgt_ = route[-1].to
                    self.log(f"Off path at {here[0]}/{here[1]} — the way back needs {need_}: Go to "
                             f"{tgt_[0]}/{tgt_[1]}, then the loop")
                    self.goto_bg(tgt_, then=mp)
                    return
                if route:
                    self.log(f"Off path at {here[0]}/{here[1]} — {len(route)}-step detour back")
                    self.detour = route
                    self._send_exit(route[0])
                    return
                self.stop("Stopped: lost and no route back to the path")
                return
            else:
                if here and not mp.resolved and not getattr(self.s, "paths_busy", None) and \
                        now - self._last_progress > 6:
                    # 0.8.224 (Dan, logEVO): a MegaMUD loop that isn't matched to MME's map can't be found again from
                    # a room off it — say so now, not after 60 s of Enter
                    self.stop(f"Stopped: off '{mp.title}' at {here[0]}/{here[1]}, and that loop isn't matched to "
                              "MME's map, so MudPilot can't find its way back — walk to the loop's start and start "
                              "it again")
                    return
                if not here and mp.resolved and self._lost_lookalike_goto(mp, step, now):
                    return
                if self.ready("lost", 3):
                    self.status = "Lost — looking around"
                    self.send("")
                if now - self._last_progress > 60:
                    self.stop("Stopped: couldn't find the path for 60s")
                return
        # skip room if mobs outside range and auto combat on → keep walking
        left = len(mp.steps) - self.idx
        self.status = f"{left} room{'s' if left != 1 else ''} to go  {mp.title}" if not self.loop else \
            f"{left} left this lap  {mp.title}"
        if self._party_gate_ahead(step, here):
            return
        dest_room = self.s.world.room(step.dest) if step.dest else None
        # (12-12, a ranger's report "moving without sneaking when sneak enabled": 'smart' only sneaks into lair rooms
        #  in a party — but a backstabber wants to be sneaking for every wanderer too, so with backstabs on it's always)
        bs_on = bool(cfg.bs_attacks)          # (the box decides — a 'bs …' melee command alone isn't backstabs on)
        sneak_now = (cfg.auto_sneak and (cfg.sneak_mode != "smart" or bs_on or not dest_room or bool(dest_room.lair)
                                         or not st.party)) or bool(cfg.sneak_by)
        if sneak_now and (self._room_unsure() or (st.view and st.view.monsters) or
                          (getattr(self, "_no_sneak_room", None) == st.room and
                           getattr(self, "_no_sneak_seq", None) in (None, st.view_seq))):
            sneak_now = False      # the game won't let you sneak with monsters in the room (even peaceful ones)
                                   # (12-17: or when we have not looked since the picture changed — an unrefreshed
                                   #  room is unknown, not empty)
        if sneak_now and self._sneak_hopeless():
            sneak_now = False
        if sneak_now and bs_on and not st.in_combat and not (st.view and st.view.monsters):
            self._bs_ready()                           # the backstab blade on before sneaking (gear changes end it)
        if sneak_now and not st.sneaking and cfg.sneak_cmd and not st.in_combat and self._sneak_round_wait(now):
            return
        if sneak_now and not st.sneaking and cfg.sneak_cmd and not st.in_combat:
            if cfg.dont_move_unless_sneaking:
                if self.ready("sneak_wait", 2):
                    self.send(cfg.sneak_cmd)
                self.status = "Waiting to sneak before moving"
                return
            self.send(cfg.sneak_cmd)
        self._boss_pass_check(here)
        rt = self._runthru_rooms()
        # pulled a timed gate's lever, or crossing a run-through room: no waiting about till we're through
        rushing = self._rushing() or (here is not None and here in rt)
        if not rushing and self._boss_ahead(step):
            return
        rt = self._runthru_rooms()     # _boss_ahead may have just made the boss room a run-through room (review 11-29)
        if not rushing and self._lair_wait(here):
            return
        if not rushing and self._statue_wait(here, mobs):
            return                                    # the graveyard's weeping statues: wait for the Death Shrieker
        if not rushing and self._danger_ahead(step, mobs):
            return
        if not rushing and self._trap_wall(step):
            return
        if not rushing and self._hurt_ahead(step):
            return
        self._note_trap_step(step)
        if not rushing and self._lair_pace(step, mobs):
            return
        if not rushing and self.s.scripters.holding(mobs):
            return                                    # someone clearing just ahead of us: let them come round
        self._danger_hp = 0
        if self._swap:
            self.end_swap("moving on")           # the rest gear comes off before the next step, not after
            return
        if self._search_gate(step.pre, step.dir, here):
            return
        if self._light_ahead(step):
            return
        if self.lights.before_step(step):
            return                                    # readying a carried light before a dark room (lights.py)
        if self._disarm_gate(step, here):
            return
        self._ward_gear(step)
        if self._key_door(step, here, now):
            return
        if self._guard_first(step, here, now):
            return
        if step.dest and step.dest in rt and here not in rt and not st.in_combat and self._round_wait(step, rt):
            return
        if step.pre and here and getattr(self, "_act_wait", None) and self._act_wait[0] == here and \
                now < self._act_wait[1]:
            self.status = f"'{path_text(step.pre[0])}' didn't work — trying again"
            self._last_progress = now
            return
        kd_ = getattr(self, "_key_done", None)
        rx0_ = self.s.world.room(here) if (here and step.dir) else None
        dx0_ = rx0_.exits.get(step.dir) if rx0_ else None
        door_cmds_ = []
        if dx0_ is not None and dx0_.kind == "door":
            try:
                door_cmds_ = [x.strip().lower() for x in dx0_.action_cmds()]
            except Exception:
                door_cmds_ = []
        v0_ = st.view
        door_open_ = bool(door_cmds_ and v0_ is not None and v0_.exits is not None and step.dir in v0_.exits
                          and step.dir not in (v0_.closed or set()) and not st.stale_view())
        for c in step.pre:
            if door_open_ and path_text(c).strip().lower() in door_cmds_:
                # (report 12-22, Hog: the Warehouse Office switch toggles the trap door — 'open trap door above', then
                #  'pull switch' shut it and 'u' got "The door is closed!", over and over). The door's open: just go
                self.log(f"Door {DIR_WORDS.get(step.dir, step.dir)} is already open — not sending '{path_text(c)}'")
                self._opened = (st.view_seq, step.dir)
                continue
            ks_ = getattr(self, "_key_skip", None)
            if ((kd_ and kd_[0] == here and kd_[1] == step.dir and now - kd_[2] < 120) or
                    (ks_ and ks_[0] == here and ks_[1] == step.dir and now - ks_[2] < 120)) and \
                    re.match(r"^use .*\bkey\b", c, re.I):
                continue                            # unlocked already (the key crumbled), or it didn't work: not again
            mme_ = getattr(self.path, "resolve_note", "") == "built from MME"   # (your own paths: as written)
            ar = self.s.world.action_rooms(c) if (here and mme_) else set()
            if ar and here not in ar:
                # an exit action that's done in another room: the Mausoleum's 'twist sword' (17/2076) went out in the
                # Family Tomb right after 'twist hand' (Miserable PVE, 2026-11-06) — 'no effect', and in a
                # specific-order lock a wrong one can reset it. Only where MME says it's done.
                self.log(f"Not sending '{c}' here ({here[0]}/{here[1]}) — that's done in "
                         + ", ".join(f"{r[0]}/{r[1]}" for r in sorted(ar)[:3]))
                continue
            if not SEARCH_CMD_RE.match(c):
                from .itemspells import ready_use
                rd_ = ready_use(self.s.world, path_text(c), st.carrying or "")
                if rd_:
                    # the item has to be in hand ('You must have that item readied to use it!'): equip, use, back
                    self.log(f"'{path_text(c)}' needs it in hand: " + " · ".join(rd_))
                    # (12-14: what we tried to hold, for a 'You may not use that weapon.' answer — a Mystic and the fork)
                    self._ready_try = (rd_[0][3:].strip(), path_text(c), here, step.dir, now)
                    for x_ in rd_:
                        self.send(x_)
                else:
                    self.send(path_text(c))
                self._action_sent_at = now          # a room action (ask sphinx / push block): watch its answer
                self._action_room = here
                if c.lower().startswith("use ") and step.dir:
                    self._pre_door_dir = step.dir   # 'use lion key w': an unlock of the door this step goes through
        move = step.move
        party_form = False
        if move and move.lstrip(".").lower().startswith(("@party ", "@do ")):
            # a path / learned step written as '@party go vortex': the followers' half of it. Send the real
            # command too (and say it for them) — saying it alone left Miserable standing there
            from .worlddb import clean_move
            move = clean_move(move) or move
            party_form = True
        if st.view and st.view.t and hasattr(self, "step_gaps") and not st.in_combat:
            self.step_gaps.append(now - st.view.t)        # how long we stood here before moving on
            self._lag_from = (now, st.view_seq)            # (EXP_rbox 1: and how long the step takes to show)
        d_ = step.dir
        rx_ = self.s.world.room(here) if here else None
        dex_ = rx_.exits.get(d_) if (rx_ and d_) else None
        if dex_ is not None and dex_.kind == "door" and dex_.action_cmds() and \
                any(c in (step.pre or []) for c in dex_.action_cmds()):
            self._opened = (st.view_seq, d_)       # MME's room command opens this door (sent just now): walk on
        if d_ and st.view and d_ in (st.view.closed or set()) and getattr(self, "_opened", None) != (st.view_seq, d_):
            # pMUD: open a door you can see is closed before walking into it (saves a bump and a round trip);
            # a locked one answers "is locked" and the pick / bash tries take over. Never walked into while it's shown
            # closed and nothing said it opened (Dan, 2026-11-01: "never a reason to walk through a closed gate even
            # once") — the open / pick / bash tries go on until it opens or they run out (then round it, or stop)
            if getattr(self, "_door_seen", None) == (st.view_seq, d_):
                self._locked_dir = d_
                self.status = f"Door {DIR_WORDS.get(d_, d_)} still closed"
                return
            self._door_seen = (st.view_seq, d_)
            if getattr(cfg, "bash_doors_first", True):
                # Dan: closed doors are almost always locked — bash it before even trying to open it (a key you
                # carry still goes first; 'open' is the last thing tried)
                self._locked_dir = d_
                self.status = f"Door {DIR_WORDS.get(d_, d_)} closed — bashing it"
                return
            self._opening_dir = d_
            self.status = f"Opening the door {DIR_WORDS.get(d_, d_)}"
            self.send(f"open {DIR_WORDS.get(d_, d_)}")
            self._door_wait_until = now + 2.5
            return
        if self._no_such_exit(step, here):
            return
        if self._resend_guard(here, move):
            return
        if self._item_step_missing(move, now):
            return
        self._bring_party(step, move, force=party_form)
        self._boat_check(here, move, step)
        self._expect_move()
        self._expect_dest = (step.dest, st.view_seq, here) if step.dest else None
        self.why("step", n=self.idx + 1, of=len(mp.steps), frm=here, move=move, to=step.dest,
                 room_sure=bool(st.room), path=mp.title[:40])
        if move.upper() == "U" and getattr(self, "_hurry", None) and self._hurry.get("seen"):
            self._hurry.update(up_from=here, up_at=now, up_seq=st.view_seq)   # up a level = out of the timed part
        self.send(move.lower() if move in DIR_WORDS else move)     # n / se / u, or a text exit as written
        self._step_sent_at = now
        self._last_progress = now
        self.idx += 1

    def _stay_step(self, step, now):
        """A step that doesn't move — only commands (Path builder, Dan 2026-10-28: dig for treasure in 13/211
        until there are 10 chests at 430% encumbrance, where you couldn't walk a loop anyway). Send them, give the
        game a round to answer (dig freezes about a round before 'you found…'), then the next step / lap."""
        sent = getattr(self, "_stay_sent", None)
        if self._dig_out_of_spades():
            return
        if sent is None or sent[0] is not step:
            if self._swap:
                self.end_swap("moving on")
                return
            digging = any(c.strip().lower().startswith("dig") for c in step.pre or [])
            if digging:
                if getattr(self, "_dig_check", None):
                    return                           # reading the inventory after "Nothing happens."
                if self._dig_in_the_dark(now):
                    return
                self._dig_at = now
            for c in step.pre:
                self.send(path_text(c))
            self._stay_sent = (step, now)
            self.status = "Doing: " + ", ".join(step.pre or ["(nothing)"])
            self._last_progress = now
            return
        if now - sent[1] < 2.5 or self.st.last_prompt < sent[1] + 0.3:
            return
        if any(c.strip().lower().startswith("dig") for c in step.pre or []) and \
                getattr(self, "_dig_result_at", 0) < sent[1] and now - sent[1] < self.DIG_WAIT_MAX:
            # 0.8.227.12 (Dan: "it digs too fast... a 4-5 second lockup after you dig"; Miserable's trace: digs
            # sent every 2.6 s, the game answering one a round, 4.0 s apart — the rest queued up): the next dig
            # goes once this one's "You use your spade and dig up the ground…" is in, so it lands on the next round
            self.status = "Digging — waiting for this dig to go off"
            self._last_progress = now
            return
        self._stay_sent = None
        self._last_progress = now
        self.idx += 1

    SPADE_RE = re.compile(r"\b(?:spades?|shovels?)\b", re.I)

    DIG_MON_RE = re.compile(r"^(?:an?|the|some|\d+)\s+([a-z][\w' -]*?)\s+(?:emerges?|stomps?|crawls?|climbs?|rises?|"
                            r"bursts?|scuttles?|slithers?|leaps?|charges?|appears?|lumbers?|rushes|rush)\b", re.I)

    def _dig_monster_line(self, text):
        """combat 7 / HUNT_exp 6 (11-28/29): what a dig turns up is named in its "…emerges…" line, but the game holds
        the room display a while after a dig — the tick waited the full 2.5 s for a fresh look before the first
        attack (a lost opening round per pit). A known monster named straight after a dig goes on the room's list
        now, so the fight starts on it at once."""
        from .gamestate import leading_prompts, RoomView
        t = text.strip()
        ps = leading_prompts(t)
        if ps and ps[0].start() == 0:
            t = t[ps[-1].end():].strip()
        m = self.DIG_MON_RE.match(t)
        st, w = self.st, self.s.world
        if not m or '"' in t or not getattr(w, "loaded", False):
            return
        name = m.group(1).strip()
        try:
            rec = w.identify_monster(name, room=st.room)
        except Exception:
            rec = None
        if not rec:
            return                               # not a monster ("The ground collapses", a player)
        v = st.view
        if v is None:
            v = st.view = RoomView("(dark)", None, t=time.time())
        if not any(sh.lower() == name.lower() for sh, _r in v.monsters):
            v.monsters = list(v.monsters) + [(name, rec)]
            st.view_seq += 1
        self._dig_mon_at = time.time()

    DIG_WAIT_MAX = 9           # a dig with no "dig up the ground" this long after (no spade: "Nothing happens."): on
    DIG_DROP_SECS = 180        # off the path this soon after a dig: the dig dropped you (the Dark Pit) — not drift
    HEAVY_STOP_SECS = 180      # "too heavy to move" this long (no weakness wearing off): stop and say so

    DIG_DARK_MAX = 3           # digs in a row with the room too dark to see after each: stop digging

    def _dig_in_the_dark(self, now) -> bool:
        """simwalk 11-30 N2: no light and no infravision — the room's too dark to see after every dig. A drop into the
        Dark Pit goes unnoticed (no room name), and the chests a dig turns up can't be seen to loot: it dug on in the
        pit for 6 minutes. 'It's too dark to see' after DIG_DARK_MAX digs in a row: stop and say why."""
        st = self.st
        last = getattr(self, "_dig_at", 0) or 0
        if last and (getattr(st, "dark_at", 0) or 0) > last:
            self._dig_dark = getattr(self, "_dig_dark", 0) + 1
        else:
            self._dig_dark = 0
        if self._dig_dark < self.DIG_DARK_MAX:
            return False
        self._dig_dark = 0
        why = (f"Stopped digging: too dark to see after {self.DIG_DARK_MAX} digs in a row — no light, so a drop into "
               "the pit or a chest it dug up can't be seen. Carry a light (or infravision) to dig here")
        self.stop(why)
        self.s.on_alert("Digging in the dark — stopped (no light)")
        return True

    def _dig_out_of_spades(self) -> bool:
        """Dan, 2026-10-28: 'dig treasure' → "Nothing happens." means you're out of spades. Read the inventory;
        no spade left → stop the dig loop (and say so). Three "Nothing happens" in a row stop it anyway."""
        dc = getattr(self, "_dig_check", None)
        if not dc:
            return False
        st = self.st
        if st.inv_seq == dc["seq"]:
            if time.time() - dc["t"] > 10:
                self._dig_check = None              # no inventory came back: carry on
            return False
        self._dig_check = None
        if not self.SPADE_RE.search(st.carrying or ""):
            self._dig_nothing = 0
            self.stop("Stopped digging: out of spades (\"Nothing happens.\" and none left in your pack)")
            if self.cfg.dig_open_chests or (self.cfg.dig_then_loop or "").strip():
                self._dig_finish_start()
            else:
                self.s.on_alert("Out of spades — digging stopped")
                self.s.notify.send("stop", "Out of spades — digging stopped")
            return True
        if getattr(self, "_dig_nothing", 0) >= 3:
            self._dig_nothing = 0
            self.stop("Stopped digging: \"Nothing happens.\" three times in a row")
            self.s.on_alert("Digging: nothing happens — stopped")
            return True
        return False

    # ---------------------------------------------------------- after the dig (Dan, 0.8.227.11)
    DIG_FINISH_GIVE_UP = 240          # opening chests this long (fights, no answers): stop where we are and say so

    def _dig_finish_start(self):
        """Out of spades: open each chest you dug up (Settings → Loot: drop what a shop pays under the gold line for,
        keep the rest), then loop the one picked there. Runs from tick() while you're stopped."""
        cl = self.s.chestloot
        todo = cl.chests() if self.cfg.dig_open_chests else {}
        self._dig_finish = {"todo": dict(todo), "t0": time.time(), "last": 0.0, "opened": 0}
        cl.force = bool(todo)
        if todo:
            self.log("Out of spades — opening the chests: " + ", ".join(f"{n} {k}" if n > 1 else k
                                                                      for k, n in todo.items()))
            self.status = "Out of spades — opening the chests"

    def _dig_finish_tick(self, now):
        df = self._dig_finish
        cl, st = self.s.chestloot, self.st
        if self.walking or now - df["t0"] > self.DIG_FINISH_GIVE_UP:
            if not self.walking:
                self.log("Out of spades: gave up opening the chests (4 min) — stopped here")
                self.s.on_alert("Out of spades — couldn't finish opening the chests")
            self._dig_finish, cl.force = None, False      # (you started something yourself: that wins)
            return
        if self.cfg.hands_off or st.in_combat or (st.view and st.view.monsters) or cl._open                 or now - df["last"] < 2.0:
            return                                        # a fight, or the last chest's loot still being read
        todo = df["todo"]
        have = cl.chests()
        for k in list(todo):
            if todo[k] <= 0 or not have.get(k):
                del todo[k]
        if todo:
            k = next(iter(todo))
            todo[k] -= 1
            df["last"], df["opened"] = now, df["opened"] + 1
            self.send(f"open {k}")
            return
        self._dig_finish, cl.force = None, False
        if df["opened"]:
            self.log(f"Out of spades: opened {df['opened']} chest{'s' if df['opened'] != 1 else ''}")
        name = (self.cfg.dig_then_loop or "").strip()
        if not name:
            self.s.on_alert("Out of spades — chests opened, stopped")
            self.s.notify.send("stop", "Out of spades — chests opened, stopped")
            return
        low = name.lower()
        found = [p for p in self.s.paths if p.is_loop and p.title.lower() == low] or                 [p for p in self.s.paths if p.is_loop and low in p.title.lower()]
        if not found:
            self.log(f"Out of spades: no loop named '{name}' (Settings → Loot) — stopped here")
            self.s.on_alert(f"Out of spades — no loop named '{name}'")
            return
        mp = found[0]
        self.log(f"Out of spades — off to loop {mp.title}")
        if mp.resolved and mp.steps and mp.steps[0].room and st.room and                 not any(s_.room == st.room for s_ in mp.steps):
            self.goto_bg(mp.steps[0].room, then=mp)
        else:
            self.start_path(mp, loop=True)

    def _finish_room(self, mobs, in_range, now) -> bool:
        """(0.8.227.11, Dan: min mobs 3, a room of 3 — it comet-killed one and walked off from the other two.) Min mobs
        decides whether to start on a room; once a fight's begun there, finish what's left in it."""
        st, cfg = self.st, self.cfg
        eng = getattr(self, "_engaged_room", None)       # (room, last time it had something to fight)
        if eng is not None and ((st.room and st.room != eng[0]) or now - eng[1] > 4):
            self._engaged_room = eng = None              # moved on, or the room's been clear a few seconds
        if mobs and st.room:
            if in_range:
                self._engaged_room = (st.room, now)
            elif eng is not None and eng[0] == st.room and len(mobs) < cfg.min_mobs:
                in_range = True
                self._engaged_room = (st.room, now)
        return in_range

    LIGHT_EARLY = 15.0                  # recast a light spell this long before it's due to fade (~3 rounds)

    def _light_cast_ok(self, now) -> bool:
        """A light spell may go out: one spell a round (slot_free), 20 s after one that took, the next round after one
        that fizzled or was refused."""
        return self.slot_free() and now >= getattr(self, "_light_next", 0)

    def _light_send(self, now):
        cfg, st = self.cfg, self.st
        self._lit_at = now
        self._light_next = now + 20
        self.send(cfg.light_cmd)
        if st.in_combat:
            # (a cast stops the attack the game was repeating: put it straight back, as mid-fight blesses do)
            self._cool["cast"] = 0
            ac = getattr(self, "_attack_cmd", None)
            if ac and now - ac[1] < 60 and not self._broke_off(now):
                self.send(ac[0])
                self._cast_sent_at = now
                self._attack_cmd = (ac[0], now)   # (its *Combat Off* is this re-send, not the fight ending)

    DARK_LOOK_SECS = 4.0

    def _walked_in(self, now) -> bool:
        """A monster just walked into the room (its arrival line put it on the list — Dan, 12-13): fight it now rather
        than after the look's answer. Not when we're already fighting something."""
        st = self.st
        return now - (getattr(st, "walked_in_at", 0) or 0) < 3 and not st.in_combat and \
            bool(st.view and st.view.monsters) and not any(e and e[0] == "move" for e in st.pending)

    DARK_THREAT_SECS = 5.0       # quiet this long after the last attack / arrival before walking on in the dark
    DARK_THREAT_MAX = 40.0       # at most this long in one dark room (something we can't name hitting us: walk on)

    def _dark_threat_hold(self, v, now) -> bool:
        """Dan, 12-17 (Buddy in Gnaj's pitch-black tunnels, no light): gnaj zombies hit him, he took the next step
        anyway — they followed, more joined, 3-4 at once (~176 a round) and he hung up at 16%. In the dark the room's
        list is empty, so nothing held the walk. Something attacked us or walked in while we're in the dark: stand
        and fight it (looking every 2 s so its next swing puts it on the list) until it's been quiet
        DARK_THREAT_SECS. Not in the timed pyramid or a room that kills you if you stay."""
        st = self.st
        if not v or v.name not in ("(dark)", "(blind)"):
            self._dark_threat = None
            return False
        last = float(getattr(st, "mon_threat_at", 0) or 0)
        if now - last >= self.DARK_THREAT_SECS and not (st.in_combat and now - last < 20):
            return False
        if self.hurrying() or self.in_deadly():
            return False
        key = st.room or getattr(self, "_expect_dark_room", None) or "?"
        dt = getattr(self, "_dark_threat", None)
        if not dt or dt["room"] != key:
            dt = self._dark_threat = {"room": key, "since": now, "look": 0.0, "said": False}
        if now - dt["since"] > self.DARK_THREAT_MAX:
            return False
        if not dt["said"]:
            dt["said"] = True
            self.log("Attacked in the dark — standing to fight it instead of walking on (it would follow)")
        if now - dt["look"] >= 2.0 and not st.pending:
            dt["look"] = now
            self.send("")
        self.status = "Attacked in the dark — fighting before walking on"
        return True

    def _dark_hold(self, mobs) -> bool:
        """Dan, 12-13: a room that's lit on the map but dark now — a nanati shadow's globe of darkness — has monsters in
        it you can't see. Walking on ran the party past them and dragged them along in piles. Stop: try the light
        (_dark_light, earlier in the tick), look again every few seconds, fight what attacks, and walk on once you can
        see — or after dark_hold_secs. Rooms that are dark on the map (pyramid level 2, caves) are walked as before,
        and never in the timed pyramid or a room that kills you if you stay."""
        cfg, st = self.cfg, self.st
        v = st.view
        now = time.time()
        if v and v.name and v.name not in ("(dark)", "(blind)"):
            self._dark_stretch = False               # we can see again: the next darkness holds afresh
        if self._dark_threat_hold(v, now):
            return True
        if not getattr(cfg, "dark_hold", True) or not v or v.name != "(dark)" or st.in_combat:
            if not st.in_combat:
                self._dark_held = None
            return False
        key = st.room or getattr(self, "_expect_dark_room", None)
        if not key and self.path is not None and 0 <= getattr(self, "idx", -1) < len(self.path.steps):
            # (Dan's call 12-13: every White Corridor room looks the same, so in the dark the tracker may not know
            #  which one we're in — the loop step's room says, and that's lit on the map: hold)
            key = getattr(self.path.steps[self.idx], "room", None)
        r = self.s.world.room(key) if key else None
        if r is None or int(r.light or 0) < 0 or self.hurrying() or self.in_deadly():
            self._dark_held = None
            return False                             # dark on the map (or unknown): walk it as always
        dh = getattr(self, "_dark_held", None)
        ce = getattr(st, "combat_on_at", 0) or 0
        if not dh or dh["room"] != key:
            stretch = bool(getattr(self, "_dark_stretch", False))
            dh = self._dark_held = {"room": key, "since": now, "look": now, "done": stretch, "fight": ce}
            if stretch:
                # (Dan's call 12-13: one bubble darkens a run of rooms for minutes — once a room has waited the full
                #  time, the rest of the dark stretch is walked; something attacking still stops it, below)
                self.log(f"{r.name} ({key[0]}/{key[1]}) is dark too — same darkness we already waited out, walking on")
            else:
                self.log(f"{r.name} ({key[0]}/{key[1]}) has gone dark — it's lit on the map, so something darkened "
                         f"it and may be in there: holding the walk until you can see (up to {int(cfg.dark_hold_secs)} s)")
        if ce > dh.get("fight", 0):
            # (Dan's call 12-13: a fight here — its own time doesn't count; the wait to see starts again after it,
            #  in a dark stretch too: something attacked, so more may be in here)
            dh["fight"] = ce
            dh["since"], dh["done"] = now, False
            self.log(f"Fought in the dark at {r.name} — waiting to see again (up to {int(cfg.dark_hold_secs)} s)")
        if dh["done"]:
            return False
        if now - dh["since"] > float(cfg.dark_hold_secs or 60):
            dh["done"] = True
            self._dark_stretch = True
            self.log(f"Still dark after {int(cfg.dark_hold_secs)} s — walking on (and through the rest of this "
                     f"darkness unless something attacks)")
            return False
        if now - dh["look"] >= self.DARK_LOOK_SECS:
            if st.pending and now - dh["look"] >= 2 * self.DARK_LOOK_SECS and all(e and e[0] == "look"
                                                                                for e in st.pending):
                # (sim_1213: a look whose answer we never read — glued to a chat line — sat in pending, so no look
                #  went out again and the walk stood blind the whole 60 s after the light was back)
                st.pending.clear()
            if not st.pending:
                dh["look"] = now
                self.send("")
        self.status = f"Room went dark — waiting to see ({int(now - dh['since'])} s)"
        return True

    def _dark_light(self) -> bool:
        """Dan, 12-09 (Omni Miserable, Dark Cave): starlight fades, he's small so it fizzles often, and he fought on
        blind for 30-60 s — the light only went out of combat, and the retry 2 s after a fizzle hit 'You have already
        cast a spell this round!' and then waited 20 s. Now: in the dark, every round until it lands, fights too;
        and recast a little before it's due to fade in rooms that need it."""
        st, cfg = self.st, self.cfg
        if not (cfg.auto_light and cfg.light_cmd and st.view):
            return False
        now = time.time()
        if getattr(self, "_light_pending_name", False) and st.view.name and st.view.name != "(dark)":
            self._light_pending_name = False
            self.__dict__.setdefault("_light_names", set()).add(st.view.name)
        dim = cfg.light_dim_rooms and now - self._dim_at < 3
        if st.view.name == "(dark)" or dim:
            if not self._light_cast_ok(now) or self.lights.defer_dark():
                return False
            # learn how dark is too dark for you (race, gear): the MME light of the room you couldn't see in
            k = st.room or getattr(self, "_expect_dark_room", None)
            lr = self.s.world.room(k) if k else None
            if lr is not None:
                self._too_dark = max(getattr(self, "_too_dark", -10 ** 6), int(lr.light or 0))
            self._light_dark_at = now
            self.status = "Lighting up — can't see"
            self._light_send(now)
            return True
        up, secs = getattr(self, "_light_up_at", 0), getattr(self, "_light_secs", 0)
        if not (up and secs) or now - up < secs - self.LIGHT_EARLY or not self._light_cast_ok(now):
            return False
        names = getattr(self, "_light_names", set())
        too = getattr(self, "_too_dark", None)
        lr = self.s.world.room(st.room) if st.room else None
        if st.view.name not in names and not (too is not None and lr is not None and int(lr.light or 0) <= too):
            return False
        if st.in_combat and not self.early_in_round():
            return False
        self.status = "Renewing the light before it fades"
        self._light_send(now)
        return True

    def _light_line(self, text):
        """Our light spell: when it took (and the room it lit), when it faded (how long it lasts)."""
        cmd = (self.cfg.light_cmd or "").strip()
        if not cmd or not self.cfg.auto_light:
            return
        t = text.strip()
        if not (t.startswith("You cast ") or t.startswith("Your ") or t.startswith("You are surrounded")):
            return
        try:
            nm = ((self.spell_for_cast(cmd) or {}).get("Name") or "").strip().lower()
        except Exception:
            nm = ""
        if not nm:
            return
        low, now = t.lower(), time.time()
        if low.startswith(f"you cast {nm}"):
            self._light_up_at = now
            self._light_next = now + 20
            if now - getattr(self, "_light_dark_at", 0) < 30:
                self.__dict__.setdefault("_light_names", set())
                self._light_pending_name = True        # the next room view is the room it lit
            if self.st.in_combat or now - getattr(self, "_light_dark_at", 0) < 30:
                self._cool["light_look"] = 0
                if self.ready("light_look", 1):
                    self.send("")                     # see the room now — not blind till the next move
        elif low.startswith(f"your {nm} spell fades"):
            up = getattr(self, "_light_up_at", 0)
            if up and 30 <= now - up <= 3600:
                self._light_secs = now - up
            self._light_up_at = 0

    LIGHT_RETRY = 2.5                   # a fizzled light spell: try again about a round later

    def _light_failed(self, low):
        """Miserable on Omniverse (Dan, 12-08): 'You attempt to cast starlight, but fail.' and then 20 s standing in
        the dark (the light cooldown) before the next try — often two or three fails in a row. A fizzle of our own
        light spell just sent: try again next round."""
        lit = getattr(self, "_lit_at", 0) or 0
        if not lit or time.time() - lit > 4 or not (self.cfg.light_cmd or "").strip():
            return
        mf = re.match(r"^you attempt to cast (.+?),? (?:but|and) fail", low)
        said = mf.group(1).strip().lower() if mf else ""
        try:
            sp = self.spell_for_cast(self.cfg.light_cmd) or {}
        except Exception:
            sp = {}
        mine = (sp.get("Name") or "").strip().lower()
        if said and mine and said != mine:
            return                           # some other spell of ours failed
        self._light_next = 0                 # next round (slot_free) — not 20 s
        self._lit_at = 0                     # (the light-ahead check waits 90 s after a cast — this one didn't take)

    def _light_ahead(self, step) -> bool:
        """pMUD: light up *before* walking into a room MME says is as dark as one you've already had to
        light (so the room tracker never loses you in the dark). Learned per session: a character who
        sees in the dark never casts it."""
        cfg = self.cfg
        if not (cfg.auto_light and cfg.light_cmd) or self.st.in_combat:
            return False
        too = getattr(self, "_too_dark", None)
        dr = self.s.world.room(step.dest) if step.dest else None
        self._expect_dark_room = step.dest
        if too is None or not dr or int(dr.light or 0) > too:
            return False
        now = time.time()
        if now - getattr(self, "_lit_at", 0) < 90 or not self._light_cast_ok(now):
            return False
        self.status = "Lighting up — it's dark ahead"
        self._lit_at = now
        self._light_next = now + 20
        self.send(cfg.light_cmd)
        return True

    HEAT_RE = re.compile(r"^You suffer in the desert heat", re.I)
    DRINK_LASTS = 600                    # Dan: a waterskin keeps the heat off for 600 seconds

    def _desert_drink(self, text):
        """Dan, 2026-11-04: the Scorching Desert leaves alone whoever drank from a waterskin (its room spell skips
        anyone under the waterskin's spell) or wears the sunstone wristband. Use it coming into the desert (unless
        the last one is still working), then again only when the heat gets you — a waterskin has 3 uses, so none
        are spent on a timer. Each character does it for themselves — followers too, since it's on every line,
        not on the leader's steps."""
        w = self.s.world
        spn = (getattr(w, "room_spells", None) or {}).get(self.st.room) if self.st.room else None
        drinks = w.spell_drinks(spn) if spn else frozenset()
        if not drinks:
            self._in_desert = False
            return
        now, heat = time.time(), bool(self.HEAT_RE.match(text.strip()))
        last = getattr(self, "_drank_at", 0)
        came_in, self._in_desert = not getattr(self, "_in_desert", False), True
        if not heat and not (came_in and now - last >= self.DRINK_LASTS):
            return
        if heat and now - last < 10:
            return                                    # just drank: the game hasn't caught up
        have = self.held_items() or set()
        if have & (w.spell_items(spn) - drinks):
            return                                    # the sunstone wristband: nothing to drink for
        nm = next((w.item_name(i) for i in drinks & have if w.item_name(i)), None)
        if not nm:
            if heat and self.ready("no_waterskin", 120):
                self.log("Desert heat — and no waterskin to drink from (any shop with waterskins, 25 copper)")
            return
        self._drank_at = now
        self.log(f"Desert: using the {nm}" + (" (the heat got you)" if heat else " (it keeps the heat off)"))
        self.send(f"use {nm}")                     # Dan: "use waterskin works for sure"

    def _ward_gear(self, step):
        """pMUD: the room ahead casts something nasty on whoever walks in (MME room spell) and you carry an
        item that negates it — put it on first."""
        w = self.s.world
        spn = getattr(w, "room_spells", {}).get(step.dest) if step.dest else None
        if not spn:
            return
        sp = w.spells.get(spn) or {}
        from .spells import is_attack_spell
        if not (is_attack_spell(sp) or re.search(r"poison|drain|curse|blind|web|hold|paraly", sp.get("Name") or "", re.I)):
            return
        items = set(getattr(w, "negates", {}).get(spn) or []) & (self.held_items() or set())
        if not items:
            return
        from .gamestate import worn_list
        worn = {n.lower() for n, _slot in worn_list(self.st.carrying)}
        names = [w.item_name(i) for i in items]
        if any(n.lower() in worn for n in names if n):
            return
        nm = next((n for n in names if n), None)
        if nm and self.ready(f"ward_{nm}", 600):
            self.log(f"{w.room(step.dest).name if w.room(step.dest) else 'Next room'} casts {sp.get('Name', 'a spell')} "
                     f"on you — wearing {nm} (it stops that)")
            self.send(f"wear {nm}")

    # ---------------------------------------------------------- traps
    DISARM_OK_RE = re.compile(r"successfully disarmed|trap is already disarmed|there is no trap", re.I)
    DISARM_FAIL_RE = re.compile(r"\b(?:try|attempt)\s+(?:to|and)\s+disarm\s+the\s+trap\b|\bfail\s+to\s+disarm\b|"
                                r"\btrigger\s+the\s+trap\b|spikes\s+jut\s+out|as\s+you\s+fiddle\s+with\s+the\s+wire|"
                                r"an\s+arrow\s+shoots\s+out", re.I)

    def _trap_helper(self):
        """The party's best trap-disarmer standing here (their MudPilot told us its Traps skill), if they're better
        at it than you (Dan, 2026-11-01)."""
        st = self.st
        if not st.party or self.x.leading() is False:
            return None
        try:
            info = self.s.partysync.info()
        except Exception:
            info = {}
        here = {p.split()[0].strip(".,").lower() for p in ((st.view.players if st.view else []) or []) if p.split()}
        mine = int(getattr(st, "traps", 0) or 0) if self.cfg.disarm_traps else 0
        best = max(((int(d.get("traps") or 0), n) for n, d in info.items() if n.lower() in here), default=(0, None))
        return best[1] if best[0] > mine else None

    def _disarm_cmd(self, dw, d):
        word = DIR_WORDS.get(d, d).lower()
        if dw.get("by"):
            self.send(f"/{dw['by']} @do disarm trap {word}")
        else:
            self.send(f"disarm trap {word}")

    def _disarm_gate(self, step, here) -> bool:
        """pMUD: 'disarm trap <dir>' before a trapped exit, and wait for 'successfully disarmed' (or the trap
        going off). A couple of tries, then walk on through. True = waiting. Leading, the party's best disarmer
        does it if they're better at it than you — '@do disarm trap <dir>', and they say how it went."""
        cfg = self.cfg
        d = step.dir
        if not d or self.st.in_combat:
            return False
        r = self.s.world.room(here) if here else None
        ex = r.exits.get(d) if r else None
        # (0.8.208, Dan: Evolution walked the Vine Bridge's '(Spell Trap: 851)' east of 16/1206 without disarming it
        #  and was dropped into the mists — a spell trap is kept 'restricted' for the router, and this only knew '(Trap')
        spell_trap = ex is not None and ex.kind == "restricted" and "spell trap" in (ex.etype or "").lower()
        if not (step.flag("DISARM") or (ex is not None and ex.kind == "trap") or spell_trap):
            return False
        dw = getattr(self, "_disarm", None)
        if dw and dw["room"] == here and dw["dir"] == d:
            if dw["ok"]:
                return False
            wait = 12 if dw.get("by") else 6           # (a partner's answer comes by telepath)
            if dw["fail"] or time.time() - dw["t"] > wait:
                if dw["tries"] >= int(cfg.disarm_tries or 2):
                    dw["ok"] = True                  # walk on through it
                    self.log(f"Couldn't disarm the trap {DIR_WORDS.get(d, d)}"
                             + (f" ({dw['by']} tried)" if dw.get("by") else "") + " — going through anyway")
                    return False
                if dw["fail"]:
                    self.send("")                    # it went off: look at HP before trying again
                dw.update(t=time.time(), fail=False, tries=dw["tries"] + 1)
                self._disarm_cmd(dw, d)
            self.status = f"Disarming the trap {DIR_WORDS.get(d, d)}" + (f" ({dw['by']})" if dw.get("by") else "")
            return True
        helper = self._trap_helper()
        if not cfg.disarm_traps and not helper:
            return False
        self._disarm = {"room": here, "dir": d, "t": time.time(), "tries": 1, "ok": False, "fail": False,
                        "by": helper}
        if helper:
            self.log(f"Trap {DIR_WORDS.get(d, d).lower()} — asking {helper} to disarm it (better at traps)")
        self._disarm_cmd(self._disarm, d)
        self.status = f"Disarming the trap {DIR_WORDS.get(d, d)}" + (f" ({helper})" if helper else "")
        return True

    TRAP_REPORT_RE = re.compile(r"^(\w+) telepaths: \{trap (\w+) (disarmed|not disarmed)\}", re.I)

    def _disarm_line(self, text):
        df = getattr(self, "_disarm_for", None)
        if df and time.time() - df["t"] < 15:
            # disarming for the leader: say how it went (Dan: "the trap disarmer should let the leader know")
            if self.DISARM_OK_RE.search(text) or self.DISARM_FAIL_RE.search(text):
                ok = bool(self.DISARM_OK_RE.search(text))
                self.send(f"/{df['who']} {{trap {df['dir']} {'disarmed' if ok else 'not disarmed'}}}")
                self.log(f"Trap {df['dir']}: {'disarmed' if ok else 'not disarmed'} — told {df['who']}")
                self._disarm_for = None
        dw = getattr(self, "_disarm", None)
        if not dw:
            return
        if dw.get("by"):
            m = self.TRAP_REPORT_RE.match(text.strip())
            if m and m.group(1).lower() == dw["by"].lower():
                if m.group(3).lower() == "disarmed":
                    dw["ok"] = True
                    self.log(f"{dw['by']} disarmed the trap {m.group(2)}")
                else:
                    dw["fail"] = True
            return
        if self.DISARM_OK_RE.search(text):
            dw["ok"] = True
        elif self.DISARM_FAIL_RE.search(text):
            dw["fail"] = True

    # ---------------------------------------------------------- boats
    def _boat_check(self, here, move, step):
        """Boarding a boat (MME: a cast that puts you in a cabin, then a timed voyage): you'll be somewhere
        not on the path for a few minutes — that's the trip, not being lost."""
        r = self.s.world.room(here) if here else None
        ex = next((e for e in (r.exits.values() if r else []) if e.accepts(str(move))), None)
        req = getattr(ex, "req", None) if ex else None
        if req and req.get("voyage"):
            secs = req["voyage"] * 5
            self._boat = {"land": ex.to, "until": time.time() + secs + 90, "secs": secs, "from": here,
                          "ship": self._ship_rooms(req.get("board")), "t": time.time(), "seq": self.st.view_seq,
                          "cmd": str(move)}
            self.log(f"Boarding — about {secs // 60:.0f} min at sea to {ex.to[0]}/{ex.to[1]}")

    def _ship_rooms(self, board) -> set:
        """The ship's rooms: its cabins (the boarding cast's room range) and everything you can walk to from
        them. Empty when the map doesn't say."""
        try:
            m, lo, hi = board
        except (TypeError, ValueError):
            return set()
        w = self.s.world
        todo = [(m, n) for n in range(int(lo), int(hi) + 1) if w.room((m, n))]
        ship = set(todo)
        while todo and len(ship) < 300:
            r = w.room(todo.pop())
            for e in (r.exits.values() if r else []):
                to = tuple(e.to) if getattr(e, "to", None) else None
                if to and to not in ship and getattr(e, "kind", "") != "text" and not getattr(e, "req", None):
                    ship.add(to); todo.append(to)
        return ship

    def _sea_goto(self, here, target, then, ask) -> bool:
        """livewalk_C 11-29 (30/30): a Go to started aboard the Swiftwind (a restart at sea, a follower's @goto, your
        own) was refused 'walk out by hand' — MME's map has no way off a ship, it lands by itself. Wait for the
        landing, then plan from there. True = waiting."""
        gu = getattr(self, "_sea_gave_up", None)
        if not here or (gu and gu[0] == tuple(target) and time.time() - gu[1] < 120):
            return False
        w = self.s.world
        c = getattr(self, "_voyages", None)
        if c is None or c[0] is not w or c[1] != len(w.rooms):
            vs = []
            for k, r in list(w.rooms.items()):
                for e in (r.exits.values() if r else ()):
                    req = getattr(e, "req", None) or {}
                    if req.get("voyage") and req.get("board") and getattr(e, "to", None):
                        vs.append((k, e))
            c = self._voyages = (w, len(w.rooms), vs, {})
        lands, secs, ship_ = set(), 0, None
        for k, e in c[2]:
            bd = tuple(e.req["board"])
            if bd not in c[3]:
                c[3][bd] = self._ship_rooms(bd)
            if tuple(here) in c[3][bd]:
                lands.add(tuple(e.to)); secs = max(secs, int(e.req["voyage"]) * 5); ship_ = c[3][bd]
        if not lands:
            return False
        self._boat = {"land": None, "lands": lands, "until": time.time() + secs + 90, "secs": secs, "from": None,
                      "ship": ship_, "goto": (tuple(target), then, ask)}
        self.log(f"Go to {target[0]}/{target[1]}: aboard the ship — walking on once it lands")
        self.status = "At sea — going on once the ship lands"
        return True

    def _at_sea(self, now) -> bool:
        bt = getattr(self, "_boat", None)
        if not bt:
            return False
        st = self.st
        here = tuple(st.room) if st.room else None
        lands = set(bt.get("lands") or ()) | ({tuple(bt["land"])} if bt.get("land") else set())
        if bt.get("goto") and (here in lands or (here and bt.get("ship") and here not in bt["ship"])
                               or now > bt["until"]):
            # (the Go to started aboard: ashore — or the wait ran out — plan it from here)
            if now > bt["until"] and here not in lands:
                self._sea_gave_up = (bt["goto"][0], now)    # (still aboard: the next try says why, no endless wait)
            else:
                self.log("Landed")
            self._boat = None
            self._expect_seq = None
            st.pending.clear()
            self._last_progress = now
            self.replan(bt["goto"][0], then=bt["goto"][1], ask=bt["goto"][2], retry=False)
            return False
        if st.room is None and bt.get("goto") and lands & set(st.candidates or []):
            st.candidates = [next(iter(lands & set(st.candidates)))]
            return self._at_sea(now)
        if bt.get("goto"):
            self.status = f"At sea — going on once the ship lands (about {max(0, int(bt['until'] - 90 - now))} s)"
            self._last_progress = now
            return True
        if here and bt.get("t") and here == tuple(bt.get("from") or ()) and now - bt["t"] > 5:
            # (teleports hunt 2026-12-06) still on the pier: boarding puts you in a cabin within a second ("You hand
            # over the coins. A man in a skiff rows you out…"). A fare / level / quest check that said no left the walk
            # 'At sea' on the pier for the whole voyage + 90 s (~10 min — and the watchdog counts at sea as held).
            # Once a look shows we're still here, the step's own retries decide (4 → look, 8 → round it / stop)
            if st.view_seq == bt.get("seq"):
                if self.ready("boat_look", 5):
                    self.send("")
            else:
                self.log(f"'{bt.get('cmd')}' didn't get us aboard — still at {here[0]}/{here[1]}")
                self._boat = None
                self._expect_seq = None
                self._last_progress = now
                return False
        if here and bt.get("ship") and here not in bt["ship"] and here != tuple(bt.get("from") or ())                 and here != tuple(bt["land"]):
            # off the boat some other way (Dan, 11-28: used a token of Silvermere out of the voyage — it sat on
            # the Silvermere pier 'At sea — about 22 s to go' and wouldn't walk his new Go to)
            self.log(f"Off the boat ({here[0]}/{here[1]}) — not waiting for it to land")
            self._boat = None
            self._expect_seq = None
            st.pending.clear()
            self._last_progress = now
            return False
        if st.room is None and bt["land"] in (st.candidates or []):
            # ashore in a room that looks like others (Kingsport Harbor, Wharf has 45 twins): the one the boat
            # lands in is among them — that's landing, not the 90 s slack after the estimate (0.8.189, realm walk
            # sweep: it sat 'At sea — about 329 s to go' on the wharf)
            st.candidates = [bt["land"]]
        if st.room == bt["land"] or now > bt["until"]:
            if st.room == bt["land"]:
                self.log("Landed")
                b_ = getattr(self, "_bring", None)
                if b_:
                    # the party sailed with us: their wait to come through starts now, not at boarding (party sim
                    # 2026-12-01: on landing they were 'not through' after 20 s at sea and got '@do secure passage
                    # to terra fuego' — the boat ticket again, on the far pier)
                    if getattr(self.x, "_party_broke_at", 0) >= b_["t"] - 1:
                        b_["broke"] = True
                    b_["t"] = now
            self._boat = None
            self._expect_seq = None
            st.pending.clear()
            self._last_progress = now
            return False
        self.status = f"At sea — about {max(0, int(bt['until'] - 90 - now))} s to go"
        self._last_progress = now
        self._step_sent_at = now
        return True

    ITEM_USE_RE = re.compile(r"^(?:use|drink|quaff|eat|read)\s+(.+?)\s*$", re.I)

    def _item_use(self, move):
        """'use potion of levitation' → 'potion of levitation' when it names an item on the map, else None."""
        m = self.ITEM_USE_RE.match(str(move or "").strip())
        if not m:
            return None
        nm = m.group(1).lower()
        world = self.s.world
        if nm not in getattr(world, "item_names", {}):
            return None
        # a room command the map knows, naming a thing that's part of the room — the red book on the nightstand in the
        # Tower bedroom (10/235 'read book' → Black Ice Cavern). The Stock map has two 'book's: #580 can't be picked up
        # (scenery), #1578 can, and item_names kept the carried one, so the pack was checked for a book and the walk
        # stopped with "no book left" before 'read book' was ever sent (12-19 report). The waterfall's 'use potion of
        # levitation' is a room command too, but every potion of levitation is carried: still an item step
        r = world.room(self.st.room) if self.st.room else None
        if r and any(e.kind == "text" and e.accepts(move) for e in r.exits.values()):
            scenery = world.__dict__.get("_scenery_names")
            if scenery is None:
                scenery = world.__dict__["_scenery_names"] = {
                    i["name"].lower() for i in getattr(world, "items", {}).values()
                    if i.get("name") and not i.get("gettable")}
            if nm in scenery:
                return None
        return nm

    def _item_step_missing(self, move, now) -> bool:
        """A step that uses up an item (the levitation potion up the waterfall): never take it — or tell the party to —
        without one in the pack (12-13: the leader had drunk his, said '@party use potion of levitation', the other
        two floated up and he stayed below: 'You may not cast that spell on an item!'). Re-reads 'i' once first."""
        item = self._item_use(move)
        carrying = (self.st.carrying or "").lower()
        if not item or not carrying or item in re.sub(r"\s+", " ", carrying):
            self._item_chk = None
            return False
        ck = getattr(self, "_item_chk", None)
        if not ck or ck.get("item") != item or now - ck["t"] > 30:
            self._item_chk = {"item": item, "t": now}
            self.send("i")
            self.status = f"Checking for a {item} before '{move}'"
            return True
        if now - ck["t"] < 4:
            return True
        self._item_chk = None
        self.stop(f"Stopped: no {item} left for '{move}' — get one (and one for each member), then Rego")
        return True

    # ---------------------------------------------------------- portals: bring the party through
    def _bring_party(self, step, move, force=False):
        """Followers walk after you on n/e/s/w — but not through 'go portal' / 'dive sinkhole'. Leading:
        say '@party <command>' first so MegaMUD / MudPilot followers do it too, then wait for them."""
        cfg, st = self.cfg, self.st
        m = str(move or "").strip()
        if step.dir or not m or m.startswith(("@", ".", "/")) or not cfg.party_teleport_bring:
            return
        if step.dest and tuple(step.dest) == tuple(getattr(step, "room", None) or st.room or ()) or \
                m.split()[0].lower() in ("stat", "st", "sta", "look", "l", "i", "inv", "inventory", "exp", "par",
                                         "party", "spells", "abil", "sc", "score"):
            return     # a loop's 'stat' step goes nowhere: nobody to bring (12-13: "didn't follow 'stat' — fetching them")
        me = (cfg.my_name or "").lower()
        members = [n for n in st.party if n.lower() != me]
        cb_ = getattr(self.s, "comeback", None)
        f_ = getattr(cb_, "fetch", None) if cb_ is not None else None
        if f_ and f_.get("phase") == "going" and f_.get("name") and not cb_._here(f_["name"]):
            # (hunt 12-20 party_sim_paradigm: walking back through 'go rift' to fetch Buddy, the leader waited 30 s at
            #  the far side for Buddy to 'come through' — '/Buddy @do go rift' in a room with no rift — while he
            #  stood 3 rooms on. The one we're on our way to fetch, not here with us, isn't coming through this)
            members = [n for n in members if n.lower() != f_["name"].lower()]
        if not members or not self.x.leading():
            return
        # MegaMUD followers usually follow a typed exit by themselves — saying '@party go path' as well
        # sends them through it twice (Revolution went straight back out). Only say it for commands
        # they've been seen not to follow.
        r = self.s.world.room(st.room) if st.room else None
        ex = next((e for e in (r.exits.values() if r else []) if e.kind == "text" and e.accepts(m)), None)
        teleport = bool(ex is not None and "(Teleport)" in (ex.etype or ""))
        item = self._item_use(m)
        sysg = bool(re.match(r"^sys\s+goto\s+\w+\s*$", m, re.I))
        if sysg:
            # (Dan 12-14: "@party sys goto kha, sys goto kha and regroup works just fine and saves time") — the party's
            # told '@party sys goto …' as it goes out (comeback.before_send); wait at the landing for everyone
            self.log(f"Taking the party by '{m}' — waiting for everyone where it lands")
            self._bring = {"dest": step.dest, "names": members, "t": time.time(), "from": st.room, "cmd": m,
                           "said": True, "item": None, "sysg": True, "broke": True, "check": True}
            return
        if force or teleport or item or m.lower() in [c.lower() for c in (cfg.party_say_cmds or [])]:
            # (an item that's used up — the levitation potion: followers never follow it by themselves, and finding
            #  that out the hard way costs the leader's potion — 12-13)
            # a room command that moves you by magic (dive sinkhole, go vortex): followers don't follow those
            # — 'go path' / 'go hole' / 'go crack' they do — so say it for them first, then check they made it
            self.log(f"Bringing the party through '{m}'")
            self.send(f"@party {m}")
            said = True
        else:
            said = False
        v_, mm_ = st.view, (getattr(st, "member_moves", None) or {})
        with_ = {n.lower() for n in members if v_ and (
            any(p.split()[0].strip(".,").lower() == n.lower() for p in (v_.players or []) if p.split()) or
            ((mm_.get(n.split()[0].lower()) or (0, ""))[1] == "in" and mm_[n.split()[0].lower()][0] >= (v_.t or 0)))}
        self._bring = {"dest": step.dest, "names": members, "t": time.time(), "from": st.room, "cmd": m,
                       "said": said, "item": item, "with": with_,
                       "sl": getattr(cb_, "_self_left", None) if said and cb_ is not None else None,   # (our '@party')
                       # (12-13 live: the potion float ends everyone's follow — "You are no longer following" — but
                       #  the leader isn't told. Both came up; only Dimebag's @invite got answered, the walk went on
                       #  and Tommy stood at the top of the waterfall. Count it as a broken party: invite everyone
                       #  back and wait till each one has joined)
                       "broke": bool(item),
                       # (12-13 live, Ancient Darkwood portal: 'go portal' ends the follow too — both asked for an
                       #  invite, only Tommy got one, the walk went on without Dimebag. After any of these, read 'par'
                       #  once everyone's here and invite back whoever isn't in it before the next step)
                       "check": bool(said or teleport or item)}

    @staticmethod
    def _queue_rest(cb, missing, now):
        """(review 12-20) Two or more didn't come through a walk-through exit ('go golden'): the first is fetched — the
        rest go in the comeback's queue for after it (only the first was ever fetched; the others stood where they were).
        Still in the party (it didn't break): a 'par' listing them isn't them back (Comeback._next_queued)."""
        q_ = cb.__dict__.setdefault("queued", [])
        f_ = (cb.fetch or {}).get("name") or ""
        party = {p.lower() for p in (getattr(cb.s.state, "party", None) or {})}
        for n in missing[1:]:
            cb.missing.setdefault(n, {"t": now, "why": "left behind", "in_party": n.lower() in party})
            if n not in q_ and n.lower() != f_.lower():
                q_.append(n)

    def _bring_to_comeback(self, missing, partied=False) -> bool:
        """Hand members who didn't make it to the comeback: it holds the walk, asks them @where, walks there,
        invites them again, then picks the walk back up."""
        self._bring = None
        cb = self.s.comeback
        if not self.cfg.party_comeback or not missing:
            return False
        now = time.time()
        missing = [n for n in missing if not cb.is_dismissed(n)]
        if not missing:
            return False
        q_, f_ = cb.__dict__.setdefault("queued", []), cb.fetch
        for n in (missing if f_ else missing[1:]):
            # (hunt 12-20 party_sim_paradigm: 'jump plank' dropped all three somewhere different on Crystal Lake —
            #  "Revolution, Buddy didn't come through in 30 s". Revolution was fetched, then "carrying on" — Buddy
            #  was only noted missing, never queued, and stood alone asking @comeback every minute. Fetch each one)
            if n not in q_ and not (f_ and n.lower() == (f_.get("name") or "").lower()):
                q_.append(n)
        for n in missing:
            cb.missing.setdefault(n, {"t": now, "why": "left behind"})
        if not cb.fetch:
            cb._ask_where(missing[0])
            if partied and cb.fetch and any(x.lower() == missing[0].lower() for x in (self.st.party or {})):
                cb.fetch["no_invite"] = True         # (the party didn't break: still in it — see 'didn't follow')
        return True

    def _waiting_for_party_through(self, now) -> bool:
        b = getattr(self, "_bring", None)
        if not b:
            return False
        st = self.st
        if self.in_deadly():
            # (bug hunt 12-20, danger_flee: 'dive pool' / 'dive well' land the party in the Muddy Underwater Passage —
            #  standing there waiting for the others to come through drowns you. Walk on; the wait starts again in
            #  the first room you can stand in)
            b.update(dest=None, typed=True, land=None, t=now)
            return False
        if b.get("typed") and b["dest"] is None:
            b["dest"] = st.room                     # wherever the portal put us
        if st.room and b.get("land") and st.room not in (b["land"], b.get("dest"), b["from"]) and now - b["t"] > 20 \
                and not self.s.world.look_alike(st.room):
            # (12-19 PVE: 'go fissure', a fight, Dan's Stop + disband + a token to Port Blackwater + a Go to — this
            #  old wait woke up at the gate, '/Buddy @do go fissure' sent him through, and 30 s on a 377-step Go to
            #  set off to fetch him.) We've moved on from where we came through: it's over
            self.log(f"Not waiting for {', '.join(b['names'])} to come through '{b['cmd']}' any more — "
                     f"we've moved on since")
            self._bring = None
            return False
        if getattr(self.x, "_party_broke_at", 0) >= b["t"] - 1:
            b["broke"] = True                       # going through broke the party (vortex): they're not 'in it'
        if st.room != b["dest"] and not (b.get("broke") and st.room != b.get("from")):
            # (once the party's broken, wherever we landed counts — a look-alike room the tracker isn't sure
            # of mustn't let the walk carry on without them)
            if now - b["t"] > 20:
                self._bring = None                  # never got there (failed, or somewhere else)
            return False
        if st.room:
            b["land"] = st.room                     # where we're waiting for them
        cb_ = getattr(self.s, "comeback", None)
        if cb_ is not None and any(cb_.is_dismissed(n) or cb_.offline(n) for n in b["names"]):
            # uninvited: not brought through. Logged off: not waited for or fetched either — the comeback waits for
            # them to come back in (12-20 comeback_offline)
            b["names"] = [n for n in b["names"] if not (cb_.is_dismissed(n) or cb_.offline(n))]
            if not b["names"]:
                self._bring = None
                return False
        f_ = getattr(cb_, "fetch", None) if cb_ is not None else None
        if f_ and f_.get("phase") == "going" and \
                any(n.lower() == (f_.get("name") or "").lower() for n in b["names"]):
            # (hunt 12-20 party_sim_paradigm: the comeback was already walking back for Buddy — this wait held that
            #  walk at the rift for another 10 s, then sent him '@do go rift' where there's no rift. It has him now)
            b["names"] = [n for n in b["names"] if n.lower() != f_["name"].lower()]
            if not b["names"]:
                self._bring = None
                return False
        here = {p.split()[0].strip(".,").lower() for p in (st.view.players if st.view else []) if p.split()}
        missing = [n for n in b["names"] if n.lower() not in here and (n in st.party or b.get("broke"))]
        if not missing:
            if b.get("broke") or b.get("check"):
                # everyone's here, but the party is still broken: invite them back and don't take another step
                # until each one has joined again ("Revolution started to follow you" / a 'par' with them in it)
                me = (self.cfg.my_name or "").lower()
                # Dan, 12-13: "type par, confirm it has as many players as it should in the party before
                # proceeding" — always our own 'par' after everyone's here, and again after inviting anyone back
                if not b.get("par_sent") or getattr(st, "party_read_at", 0) <= b["par_sent"]:
                    if not b.get("par_sent") or now - b["par_sent"] > 6:
                        b["par_sent"] = now
                        self.send("par")
                    self.status = "Checking everyone's in the party (par)"
                    b["t"] = now
                    return True
                out = [n for n in b["names"] if n.lower() != me and not any(
                    p.lower() == n.lower() for p in (st.party or {}))]
                if out:
                    b.setdefault("out_since", now)
                    if now - b["out_since"] > 180:
                        self._bring = None
                        self.stop(f"Stopped: {', '.join(out)} didn't rejoin the party after '{b['cmd']}' (invited for "
                                  f"3 min) — get them back in, then Rego")
                        return True
                    if now - b.get("invited", 0) > 15:
                        if not b.get("invited"):
                            self.log(f"{', '.join(out)} came through — the party broke, inviting back before going on")
                        b["invited"] = now
                        for n in out[:5]:
                            self.send(f"invite {n}")          # session.send adds the @join telepath
                    b["recheck"] = True                       # once they've joined: 'par' again to count them
                    b["t"] = now                              # no 30 s give-up while they're standing here
                    self.status = f"Regrouping — waiting for {', '.join(out)} to join the party"
                    return True
                if b.get("recheck"):
                    b["recheck"], b["par_sent"] = False, None
                    return True
                if b.get("invited"):
                    self.log(f"{', '.join(b['names'])} back in the party (checked with par) — carrying on")
            self._bring = None
            if cb_ is not None and b.get("said") and b.get("sl") and getattr(cb_, "_self_left", 0) == b["sl"]:
                # (party_sim3 12-20: everyone's through and back in: the '@party go rift' window — no comeback for
                #  20 s, they regroup on the other side — is over. Left open, a member who escaped by sys goto 4 s
                #  into the next Go to was "no longer following" inside it: never fetched, 626 steps on alone)
                cb_._self_left = now - 11
            return False
        if b.get("broke") and getattr(self, "_flung_at", 0) >= b["t"] - 1 and missing:
            # Dan, 2026-10-28 pyramid: a trap ('…and vanish!' / 'you fall down through the shaft') split us up,
            # not the block we'd just pushed — they're somewhere else entirely. Don't '@do push block' and walk
            # on after 30 s: ask them @where and go get them
            self.log(f"A trap flung us away from {', '.join(missing)} — finding them (@where)")
            return self._bring_to_comeback(missing)
        if b.get("broke") and not b.get("pulled") and now - b["t"] > (10 if b.get("said") else 1.5) and b.get("cmd"):
            # (told them with '@party' already? they're on their way — only ask again if they haven't come)
            # a vortex / portal breaks the party: they stand on the other side. Ask each one to step through
            # ('@do', the same as you'd type), then invite them again when they show up
            b["pulled"] = now
            for n in missing[:5]:
                self.send(f"/{n} @do {b['cmd']}")
            self.log(f"'{b['cmd']}' broke the party — asked {', '.join(missing)} to come through")
            b["t"] = now                            # give them the full wait from here
        if b.get("sysg"):
            # a sys goto works from anywhere: whoever isn't here yet is asked to use it (once more after 10 s), and the
            # walk never goes back 200 rooms for them — after a minute it stops and says so
            if now - b["t"] > 10 and not b.get("pulled"):
                b["pulled"] = now
                for n in missing[:5]:
                    self.send(f"/{n} @do {b['cmd']}")
                self.log(f"{', '.join(missing)} not here yet — asked them to '{b['cmd']}' too")
            if now - b["t"] > 60:
                self._bring = None
                self.stop(f"Stopped: {', '.join(missing)} didn't arrive after '{b['cmd']}' (a minute) — get them here, "
                          f"then Rego")
                return True
            self.status = f"Waiting for {', '.join(missing)} to arrive ({b['cmd']})"
            if self.ready("bring_look", 4):
                self.send("")
            return True
        if b.get("item"):
            # used up an item to get here (potion up the waterfall): walking back down to fetch them would cost
            # another potion and leave them stranded again (12-13). Ask each one to use theirs, and wait here
            if now - b["t"] > 8 and not b.get("pulled"):
                b["pulled"] = now
                for n in missing[:5]:
                    self.send(f"/{n} @do {b['cmd']}")
                self.log(f"{', '.join(missing)} didn't come up with '{b['cmd']}' — asked them to use theirs; "
                         f"waiting here (not going back down: that costs another {b['item']})")
            if now - b["t"] > 45:
                self._bring = None
                self.stop(f"Stopped: {', '.join(missing)} didn't come through '{b['cmd']}' — waiting here. Send "
                          f"them up by hand (each needs a {b['item']}), then Rego")
                return True
            self.status = f"Waiting for {', '.join(missing)} to use their {b['item']}"
            if self.ready("bring_look", 4):
                self.send("")
            return True
        if now - b["t"] > 8 and not b.get("broke") and b.get("cmd") and b["cmd"].lower() not in \
                [c.lower() for c in (self.cfg.party_say_cmds or [])] and "with" in b and \
                not any(n.lower() in b["with"] for n in missing):
            # (hunt 12-20 party_sim_paradigm: Revolution, held 3 rooms back, "didn't follow 'go golden'" — the
            #  leader learnt 'go golden' as a command to '@party', and from then on Buddy, who had followed it,
            #  got '@party go golden' too and went straight back through. Nobody missing was with us when we
            #  went: fetch them, learn nothing)
            self.log(f"{', '.join(missing)} {'was' if len(missing) == 1 else 'were'}n't with us at '{b['cmd']}' — "
                     f"fetching them")
            self._bring = None
            cb = self.s.comeback
            for n in missing[:1]:
                cb.missing[n] = {"t": now, "why": "left behind"}
                cb._ask_where(n)
            self._queue_rest(cb, missing, now)
            return True
        if now - b["t"] > 8 and not b.get("broke") and b.get("cmd") and b["cmd"].lower() not in [c.lower() for c in (self.cfg.party_say_cmds or [])]:
            # they didn't follow this one: next time say '@party <cmd>' first; this time go and get them
            self.cfg.party_say_cmds = list(self.cfg.party_say_cmds or []) + [b["cmd"]]
            self.s.on_settings_changed()
            self.log(f"{', '.join(missing)} didn't follow '{b['cmd']}' — fetching them; next time I'll "
                     f"@party it first")
            self._bring = None
            cb = self.s.comeback
            for n in missing[:1]:
                cb.missing[n] = {"t": now, "why": "left behind"}
                cb._ask_where(n)
                if cb.fetch and any(x.lower() == n.lower() for x in (self.st.party or {})):
                    # (hunt 12-20 party_sim_stock: the party didn't break, so they're still in it — the next 'par' listing
                    #  them read as "back in the party — not going looking" and the walk went on without them)
                    cb.fetch["no_invite"] = True
            self._queue_rest(cb, missing, now)
            return True
        if now - b["t"] > 30:
            self.log(f"{', '.join(missing)} didn't come through in 30 s — finding them (@where)")
            return self._bring_to_comeback(missing, partied=not b.get("broke"))
        self.status = f"Waiting for {', '.join(missing)} to come through"
        if self.ready("bring_look", 4):
            self.send("")
        return True

    # ---------------------------------------------------------- hidden exits: search, then wait for the answer
    SEARCH_FOUND_RE = re.compile(r"^you (?:found|find|discover|uncover)\b.*\b(?:exit|passage|door|way|opening)|"
                                 r"^you found (?:a|an|the) |"
                                 r"^[a-z]+ (?:found|finds|discovers|uncovers)\b.*\b(?:exit|passage|door|way|opening)",
                                 re.I)          # (a party member helping search found it)
    SEARCH_NONE_RE = re.compile(r"^you notice nothing|^you (?:don'?t|do not) (?:find|notice|see) anything|"
                                r"^you find nothing|^your search (?:reveals|revealed|turns up|turned up) nothing", re.I)

    SEARCH_CHECK_AT = 3                  # searches before looking to make sure it's the right room
    SEARCH_MAX = 40                      # then keep going up to this many (Dan, 2026-11-02: "the exit is there" —
    #                                      Buddy, a half-ogre, missed 10/275's north exit 8 times; 12-23: Tank, a
    #                                      half-ogre, "can take 10-15 searches sometimes" — 20 went round / stopped
    #                                      after ~20 s of searching. ~1 a second: 40 s, then round if there's a way)
    SEARCH_ONLY_WAY = 3                  # the only way there: up to SEARCH_MAX × this before stopping (~2 min;
    #                                      Dan 12-23: about 2x the most anybody should ever need — Tank's worst ~44)
    PARTY_SEARCH = 4                     # each helper searches this many times, asked again every 20 s

    def _search_gate(self, pre, d, here) -> bool:
        """pMUD: 'search north', then wait — 'You found an exit…' means go, 'You notice nothing different'
        means search again — after 3, look to check it's the right room, then on up to SEARCH_MAX — then go round
        (the only way: on up to SEARCH_MAX × SEARCH_ONLY_WAY, then stop). Already in Obvious exits = no search needed.
        True = waiting (don't move this tick)."""
        cmds = [c for c in (pre or []) if SEARCH_CMD_RE.match(c)]   # (MegaMUD writes 'sea n' too — m12pyr #4)
        if not cmds:
            return False
        st = self.st
        if d and st.view and st.view.exits and d in st.view.exits:
            return False                             # it's open already
        sw = getattr(self, "_search_wait", None)
        if sw and sw["room"] == here and sw["dir"] == d:
            if sw["found"]:
                self._search_wait = None
                return False                         # found it: move now
            if sw.get("checking") is not None:
                # 3 searches found nothing: we looked to make sure we're where we think, before searching on
                lc_ = getattr(st, "located", None)
                if st.view_seq == sw["checking"] and time.time() - sw["t"] < 6 and                         not (sw.get("pro") and lc_ and lc_[1] >= sw["pro"]):
                    return True                      # the room hasn't shown yet (nor the board's answer)
                sw["checking"] = None
                if st.room != here or here is None:
                    self._search_wait = None         # somewhere else after all: let the walker sort it out
                    self.log(f"Searching {DIR_WORDS.get(d, d)}: not in "
                             f"{f'{here[0]}/{here[1]}' if here else 'the room we thought'} after all — re-checking")
                    return False
                if st.view and st.view.exits and d in st.view.exits:
                    self._search_wait = None
                    return False                     # it's open now
                self.log(f"Still in {here[0]}/{here[1]} and the {DIR_WORDS.get(d, d)} exit is hidden here — "
                         f"searching on (low Intelligence can take 4 or 5 tries)")
                sw["none"] = True
            if sw.get("checked") and self._party_search(cmds[0], d, sw):
                pass                                 # the party's MudPilots search too (Dan: '@party search north')
            if sw.get("helped") and time.time() - sw.get("looked", 0) > 4:
                sw["looked"] = time.time()
                self.send("")                        # did one of them find it? (the exit shows in the room)
            if sw["none"] or time.time() - sw["t"] > 6:
                if sw["tries"] >= self.SEARCH_CHECK_AT and not sw.get("checked"):
                    # Dan, 2026-10-30: half-ogres and kang need 4 or 5 — look first, make sure it's the right room
                    sw.update(checked=True, checking=st.view_seq, t=time.time(), none=False)
                    self.status = f"Searched {DIR_WORDS.get(d, d)} {sw['tries']} times — checking the room"
                    if here and self.s.world.look_alike(here):
                        # (a look can't tell look-alikes apart — the hidden exit doesn't show either: sim walk 12-06,
                        #  14/1506 City Sewers searched south 20 times from its twin 14/1507, then stopped. Ask the
                        #  board instead; no look with it — its answer drops the look's pending entry)
                        if not getattr(st, "locate_until", 0) or st.locate_until < time.time():
                            self._locate_at = 0
                        if self.locate_now("searching in a look-alike room"):
                            sw["pro"] = time.time()
                            return True
                    self.send("")
                    return True
                if sw["tries"] >= self.SEARCH_MAX * (self.SEARCH_ONLY_WAY if sw.get("again") else 1):
                    self._search_wait = None
                    n = sw["tries"]
                    if sw.get("helped"):
                        # you and the party all searched and nobody found it: not findable from here — a wall for a
                        # day, so the next Go to doesn't climb up to it again
                        self.s.note_unfindable(here, d)
                    who = " (the party searched too)" if sw.get("helped") else ""
                    self._only_way_hit = None
                    if self.route_around(here, d, f"Searched {DIR_WORDS.get(d, d)} {n} times and found nothing{who}"):
                        return True
                    if self._only_way_hit == (here, d) and not sw.get("again"):
                        # (report 12-22, a half-ogre: "…the only way — staying with it" then stopped at once, twice on
                        #  a boss hunt; Rego walked straight through. It's the only way: search another round first)
                        self._only_way_hit = None
                        self._search_wait = dict(sw, again=True, t=time.time(), none=False, tries=n + 1)
                        self.status = f"Searching {DIR_WORDS.get(d, d)} (try {n + 1}) — it's the only way"
                        self.send(cmds[0])
                        return True
                    self.stop(f"Stopped: searched {DIR_WORDS.get(d, d)} {n} times, no exit")
                    return True
                sw.update(t=time.time(), none=False, tries=sw["tries"] + 1)
                self.status = f"Searching {DIR_WORDS.get(d, d)} (try {sw['tries']})"
                self.send(cmds[0])
            return True
        self._search_wait = {"room": here, "dir": d, "t": time.time(), "tries": 1, "found": False, "none": False}
        self.status = f"Searching {DIR_WORDS.get(d, d)}"
        self.send(cmds[0])
        return True

    def _party_search(self, cmd, d, sw) -> bool:
        """The party's MudPilots in the room search with you ('@do search north' ×4, again every 20 s): a half-ogre
        can miss an exit 8 times running that the druid finds first go (Dan, 2026-11-02)."""
        now = time.time()
        if now - sw.get("asked", 0) < 20:
            return False
        st, cfg = self.st, self.cfg
        try:
            peers = {p.lower() for p in self.s.partysync.peers}
        except Exception:
            peers = set()
        me = (cfg.my_name or "").lower()
        here_ = {p.split()[0].strip(".,").lower() for p in ((st.view.players if st.view else []) or []) if p.split()}
        helpers = [n for n in (st.party or {}) if n.lower() != me and n.lower() in peers and n.lower() in here_]
        if not helpers:
            return False
        sw["asked"], sw["helped"] = now, True
        for n in helpers[:5]:
            self.send(f"/{n} @do " + "^M".join([cmd] * self.PARTY_SEARCH))
        self.log(f"Asked {', '.join(helpers)} to help search {DIR_WORDS.get(d, d).lower()}")
        return True

    def _search_line(self, text):
        t = text.strip()
        if (getattr(self, "_search_left", 0) or getattr(self, "_search_look", 0)) and (self.SEARCH_FOUND_RE.search(t) or
                                                 re.match(r"^you notice (?!nothing)", t, re.I)):
            # auto Search turned something up: the next search can go now. Every one of the N searches is done —
            # a 2nd can turn up more (Dan, 2026-12-05, Grimor: the Crypt's coins stopped it at 1 every room); the
            # look after the last one shows the lot for the Get button
            self._search_answered = True
        if self.SEARCH_NONE_RE.search(t):
            self._search_answered = True             # auto Search: the next one can go now
        sw = getattr(self, "_search_wait", None)
        if not sw:
            return
        if self.SEARCH_FOUND_RE.search(t):
            sw["found"] = True
        elif self.SEARCH_NONE_RE.search(t):
            sw["none"] = True

    # ---------------------------------------------------------- keys, failed exits, ways round
    def _room_task(self, now) -> bool:
        """board_fixes.TASKS: in 12/2005 the floating key has to die (melee — spells don't touch it) and its
        golden lion key picked up fast, before the key door ahead. Missed it? Step out and back: it respawns."""
        st = self.st
        tb = getattr(self, "_task_back", None)
        if tb and st.room and st.room != tb[0] and not self.walking:
            # stepped out to bring the monster back, with no path to take us in again: step back in
            self._task_back = None
            if now - tb[2] < 30:
                self._resends = (None, 0)
                self.send(tb[1].lower())
                return True
        task = (getattr(self.s.world, "room_tasks", None) or {}).get(st.room)
        mp = self.path
        er = getattr(self.errands, "active", None) if hasattr(self, "errands") else None
        on_errand = bool(task and er and any(t.get("num") == task["item"] for t in er.get("todo", [])))
        # standing in the room with nothing to walk (a Go to that ended here, or you walked in): get it anyway —
        # PVE, 2026-10-28, Go to 12/2005 arrived and stood next to the floating key for minutes
        idle_here = bool(task) and not self.walking
        if task and getattr(self.x, "_following", None) and not on_errand:
            # following: the leader gets the key and opens the door (Dan, 2026-11-09: he killed the floating
            # key leading Revolution, who then @'d him to hand it over). The leader asks us if we pick it up.
            self._task_state = None
            return False
        if not task or ((not mp or not mp.steps) and not on_errand and not idle_here):
            self._task_state = None
            return False
        # (on the errand for this very item — the Go to ended here — it's needed too: 0.8.79 stood there 6 min)
        need = on_errand or idle_here or any(task["get"].split()[-1] in " ".join(s.pre or []) or "lion key" in
                                             " ".join(s.pre or []) for s in mp.steps[self.idx:])
        if not need:
            return False
        got = self.picked_items()
        held = self.held_items() or set()
        if task["item"] in held or task["item"] in got:
            if getattr(self, "_task_state", None):
                self.log(f"Got the {task['item_name']} — on to the key door")
                self._task_state = None
            return False
        ts = self._task_state = getattr(self, "_task_state", None) or {"t": now, "respawned": 0, "out": None}
        # tries survive stepping out and back (the state resets when we leave the room — PVE, 2026-10-28, did
        # 'e'/'w' for 3+ minutes one room away from 12/2005, never reaching the give-up)
        tries = self.__dict__.setdefault("_task_tries", {})
        n0, t0 = tries.get(st.room, (0, now))
        if now - t0 > 600:
            n0, t0 = 0, now
        ts["respawned"] = max(ts["respawned"], n0)
        v = st.view
        holder = getattr(self, "_task_holder", None)
        if holder and now - holder[1] < 120:
            # a party member grabbed it (Revolution's MegaMUD auto-loot): ask them to hand it over
            if self.ready("task_ask", 20):
                me = self.cfg.my_name or ""
                self.log(f"{holder[0]} has the {task['item_name']} — asking them for it")
                self.send(f"/{holder[0]} @do give {task['item_name']} to {me}")   # (without 'to' MegaMUD said ok, gave nothing)
            self.status = f"Waiting for {holder[0]} to hand over the {task['item_name']}"
            return True
        floor = " ".join(n for _q, n in (v.items if v else [])).lower()
        if task["item_name"] in floor:
            if self.ready("task_get", 0.8):
                self.status = f"Grabbing the {task['item_name']}"
                self.send(task["get"])
            return True
        mob = next((sh for sh, _r in (v.monsters if v else []) if task["monster"] in sh.lower()), None)
        if mob:
            if not st.in_combat and self.ready("task_attack", 3):
                self.status = f"Killing the {task['monster']} (melee) for its {task['item_name']}"
                self.log(self.status)
                tw_ = self.target_word((mob, None))
                atk_ = self.cfg.attack_cmd.format(target=tw_)
                self.send(f"a {tw_}" if self.BS_RE.match(atk_) and not self.cfg.bs_attacks else atk_)
            return True
        if st.in_combat:
            return True
        # not here and no key on the floor: out and back in brings it back
        if now - ts["t"] > 4 and self.ready("task_respawn", 6):
            out, back = task["respawn"]
            if ts["respawned"] in (0, 2, 4) and not ts.get(f"pro{ts['respawned']}") and self.locate_now("room task"):
                # every pyramid room looks the same ('Great Pyramid', four doors): no key here — are we really in
                # the key room, or one room off? (Dan typed 'pro' and it walked straight there)
                ts[f"pro{ts['respawned']}"] = True
                self.log(f"No {task['monster']} at {st.room[0]}/{st.room[1]} — checking it's the right room "
                         f"({self.cfg.locate_cmd})")
                return True
            ts["respawned"] += 1
            tries[st.room] = (ts["respawned"], t0)
            if ts["respawned"] > 6:
                self.stop(f"Stopped: couldn't get the {task['item_name']} in {st.room[0]}/{st.room[1]}")
                return True
            self.log(f"No {task['monster']} here — stepping {DIR_WORDS.get(out, out).lower()} and back to bring it back")
            self._resends = (None, 0)             # deliberate repeats, not a move that isn't working
            self.send(out.lower())                # (a plan brings us straight back in; standing still, _task_back does)
            if not self.walking:
                self._task_back = (st.room, back, now)
            return True
        self.status = f"Waiting for the {task['monster']}"
        return True

    def _fetch_door_key(self, room, d, ex) -> bool:
        """A locked door we can't pick or bash and whose key we don't carry (the Black House door, Key 172 —
        black star key): ask the party for it, pick it up if it's lying here, else go and get it (a wandering
        monster that drops it is hunted right here). Dan, 2026-10-28. True = on it."""
        w = self.s.world
        need = w.exit_need(ex) if ex is not None else None
        if not need or not cfg_auto_get(self.cfg) or not self.walking or not self.path:
            return False
        num = need[0]
        if num in (self.held_items() or set()):
            return False
        mp, loop = self.path, self.loop
        ok, why = self.errands.plan(mp, loop, [num], near=room)
        if not ok:
            self.log(f"The door {DIR_WORDS.get(d, d).lower()} needs the {w.item_name(num)} — {why}")
            return False
        self.walking = False
        self.set_mode("auto")
        self.status = f"Getting the {w.item_name(num)} for the door"
        return True

    def _key_door(self, step, here, now) -> bool:
        """A path step 'use lion key w' through a closed door (pyramid, 2026-10-28): it used the key, our own
        locked-door handler used it again ('You don't have lion key'), walked into the still-shut door, then
        opened it. Now: the key once, hear the answer, 'open west', then walk."""
        d_ = step.dir
        st = self.st
        if not (d_ and here and st.view and d_ in (st.view.closed or set())):
            return False
        keys = [c for c in (step.pre or []) if re.match(r"^use .*\bkey\b", c, re.I)]
        if not keys or getattr(self, "_opened", None) == (st.view_seq, d_):
            return False
        kd = getattr(self, "_key_done", None)
        if kd and kd[0] == here and kd[1] == d_ and now - kd[2] < 120:
            if kd[3]:                                # open already went out: walk
                return False
            self._key_done = kd[:3] + (True,)
            self._opening_dir = d_
            self._door_wait_until = now + 2.5
            self.status = f"Unlocked — opening the door {DIR_WORDS.get(d_, d_).lower()}"
            self.send(f"open {DIR_WORDS.get(d_, d_).lower()}")
            return True
        if now < getattr(self, "_door_wait_until", 0):
            return True
        # (twice with no "unlocked" — "You don't have …", "doesn't fit", a key that crumbled on an earlier lap: stop
        #  sending the path's key text; the normal locked-door handling takes over — MME's key, pick / bash, an errand
        #  or round it. m1617c K1: 'use chiseled key(1264) SW' every 2.5 s, forever)
        kt = self.__dict__.setdefault("_key_tries", {})
        n_, t0_ = kt.get((here, d_), (0, now))
        if now - t0_ > 120:
            n_, t0_ = 0, now
        if n_ >= 2:
            self._key_skip = (here, d_, now)
            return False
        kt[(here, d_)] = (n_ + 1, t0_)
        for c in keys:
            self.send(path_text(c))
        self._pre_door_dir = self._opening_dir = d_
        self._door_wait_until = now + 2.5
        self.status = f"Unlocking the door {DIR_WORDS.get(d_, d_).lower()}"
        return True

    TIMED_TRIES = 6        # a '1000' door: 'open' this many times (~12 s), then round it if there's a way (Dan: 40 was "wildly excessive")

    def _timed_door(self, room, d) -> bool:
        """A door no one can pick or bash ('[1000 picklocks/strength]') — it opens on its own timer."""
        r = self.s.world.room(room) if room else None
        ex = r.exits.get(d) if r else None
        strict = bool(ex is not None and ex.kind == "door" and re.search(r"\[\s*1000 picklocks", ex.etype or "", re.I)
                      and not ex.action_cmds())      # (one a room command opens — 'turn stand' — isn't on a timer)
        if strict:
            return True
        if ex is not None and ex.kind == "door" and time.time() - getattr(self, "_creak_at", 0) < 30:
            # "Doors on this level creak and thump!" — some cycle by themselves, but not all: 12/2046's east door
            # took 'e' over and over until Dan bashed it (2026-10-28). A door you can pick or bash: do it now (PVE,
            # level 3 later that night — walked into 12/2046 E and 12/2031 W five times each, then 'pick' opened
            # them first try). Only one you can't gets ~5 s to open by itself first.
            if self.door_doable(ex) is not False:
                return False
            now = time.time()
            ct = self.__dict__.setdefault("_creak_tries", {})
            n, t0 = ct.get((room, d), (0, now))
            if now - t0 > 90:
                n, t0 = 0, now
            ct[(room, d)] = (n + 1, t0)
            if n < 5:
                return True
            if n == 5:
                self._lock_tries.pop(d, None)        # the waiting tries don't count against bash / pick
                self.log(f"The door {DIR_WORDS.get(d, d).lower()} didn't open by itself — trying it")
        return False

    def _key_dud_file(self):
        from . import config as _cfgmod
        return os.path.join(_cfgmod.board_dir(self.s.settings.board), "key_no_effect.json")

    def _key_duds(self) -> set:
        """(map, room, dir, key number): a key that got 'Your command had no effect.' at that door — the far side of
        a key door MME has as a plain locked one (1/1810 W, the large iron key; 12-12 report). Kept per board."""
        kd = self.__dict__.get("_key_dud_set")
        if kd is None:
            kd = set()
            try:
                import json
                with open(self._key_dud_file(), encoding="utf-8") as f:
                    for m_, r_, d_, n_ in json.load(f) or []:
                        kd.add((int(m_), int(r_), str(d_), int(n_)))
            except Exception:
                pass
            self._key_dud_set = kd
        return kd

    def _key_dud(self, room, d, num) -> bool:
        try:
            return (int(room[0]), int(room[1]), str(d), int(num)) in self._key_duds()
        except Exception:
            return False

    def _note_key_dud(self, room, d, num):
        """Remember a door that doesn't take this key (and don't plan on fetching it for that door any more)."""
        try:
            k = (int(room[0]), int(room[1]), str(d), int(num))
        except Exception:
            return
        kd = self._key_duds()
        if k in kd:
            return
        kd.add(k)
        try:
            import json
            from . import jsonfile             # (atomic — 12-20)
            jsonfile.save(self._key_dud_file(), sorted(list(x) for x in kd))
        except Exception:
            pass
        self.log(f"The {self.s.world.item_name(num) or 'key'} doesn't work on the door "
                 f"{DIR_WORDS.get(d, d).lower()} here ('Your command had no effect.') — bashing / picking it from now on")

    def _door_key(self, room, d):
        """The key MME says opens this door, if you're carrying it (its name, as you'd type it)."""
        r = self.s.world.room(room) if room else None
        ex = r.exits.get(d) if r else None
        if not ex:
            return None
        need = self.s.world.exit_need(ex)
        if not need and ex.kind == "door":
            # (0.8.223, regr222 #3: the inside of a key door, typed as a plain locked door — the same door, same key)
            tw = self.s.world.key_twin(ex)
            need = self.s.world.exit_need(tw) if tw is not None else None
            if need:
                # most key doors take the key from one side only (Dan, 12-12: 1/1810 W said 'Your command had no
                # effect.' to the large iron key, and bashes open). The far side you can bash / pick: do that; the
                # twin key only where nobody can (the Fiery Lair's inside door for a weak walker)
                try:
                    held_ = set(self.held_items() or ()) - {need[0]}
                    b_ = self.s.world.door_beaten(ex, held_)
                    if b_ is None:                   # (door power not synced yet: your own strength / picklocks)
                        st_, dm_ = self.s.state, self.DOOR_NEED_RE.search(ex.etype or "")
                        if dm_ and dm_.group(1).isdigit() and int(dm_.group(1)) < 1000:
                            nn_ = int(dm_.group(1))
                            b_ = (st_.picklocks or 0) >= nn_ or bool(dm_.group(2) and (st_.strength or 0) >= nn_)
                    if b_ is True:
                        return None
                except Exception:
                    pass
        if not need:
            return None
        have = self.held_items() or set()
        if need[0] not in have:
            return None
        if self._key_dud(room, d, need[0]):
            return None                              # 'Your command had no effect.' last time: bash / pick it (12-12)
        self._door_key_num = need[0]
        name = self.s.world.item_name(need[0]) or ""
        # the whole name, always: 'use large iron key e', never 'use iron key e' - a shortened name clashes with
        # something else you carry sooner or later (the iron keyring at Thrag's door, Revolution; Dan, 2026-11-21:
        # "it should use the entire text of the item")
        return name or None

    def _detour_needs_goto(self, here, route):
        """What on `route` a plain detour can't do, as words, or None: an exit opened from another room (a lever
        down the hall, 'tear bark'), or a boat (the voyage puts you aboard, off any route)."""
        w, cur = self.s.world, tuple(here) if here else None
        for ex in route or ():
            if not hasattr(ex, "kind"):
                return None                         # (a plain list of commands: nothing to check)
            at = w.action_at(ex)
            if at and cur and tuple(at) != cur:
                return (f"the {DIR_WORDS.get(ex.dir, ex.dir).lower()} exit of {cur[0]}/{cur[1]} opened from "
                        f"{at[0]}/{at[1]}")
            if (getattr(ex, "req", None) or {}).get("voyage") and cur:
                return f"a boat from {cur[0]}/{cur[1]}"
            cur = tuple(ex.to) if ex.to else None
        return None

    def back_route(self, here, target):
        """A route for getting back on track: same rules as Go to (avoid list, keys you carry, your
        level), and round any exit that's just failed."""
        w, cfg = self.s.world, self.cfg
        avoid = self.avoid_set()
        avoid = avoid - self._avoid_pocket(here, avoid) if here and avoid else avoid   # (a pocket: as Go to)
        if here and (tuple(here) in avoid or (cfg.avoid_mode or "ask").lower() == "allow"):
            # already in the avoided area (a loop you run in the Negative Power Plane / Black Wasteland / Webbed Mine),
            # or avoiding is off: the same rule Go to's own planning uses (loopsB B2: "lost and no route back to the
            # path" one room off the NPP loops)
            avoid = frozenset()
        route = w.route(here, target, level=self.route_level(),
                        have=self.held_items() or set(), avoid=avoid)
        try:                                         # back from the bank: round Shadow Master too (0.8.185)
            return self._boss_free_route(here, target, route)
        except Exception:
            return route

    def _no_way_round(self, here, d) -> bool:
        """Would planning round exit d of here leave no way back to the path / detour's end? (oneway_rooms, 12-01)"""
        w = self.s.world
        tg = {tuple(s.room) for s in (self.path.steps if self.path else []) if s.room}
        if self.detour:
            tg.add(tuple(self.detour[-1].to))
        tg.discard(tuple(here))
        if not tg:
            return False
        if not hasattr(w, "failed_edges"):
            w.failed_edges = {}
        had = w.failed_edges.get((here, d))
        w.failed_edges[(here, d)] = time.time() + 60   # (not fail_edge(): that also rotates a hidden exit's wording)
        w.forget_routes()
        try:
            return not self.back_route(here, tg)
        finally:
            if had is None:
                w.failed_edges.pop((here, d), None)
            else:
                w.failed_edges[(here, d)] = had
            w.forget_routes()

    ONLY_WAY_TRIES = 10   # a detour's only way out that keeps failing: tried again this many times (2 moves each), then stop
    EATEN_MAX = 20        # moves eaten by "You cannot do that right now!" in a row not counted against the exit, then they are
    ROUND_SAME_SECS = 180  # one exit 'gone round' over and over (a spliced segment door): this long, then stop
    TIMED_ROUND_SECS = 10  # a timed door that won't open: go round it at most this often (0.8.224)

    DEADLY_PCT = 100          # a lair expected to do this much of the weakest member's max HP could kill them

    def _deadly_on(self, route, target, old=()):
        """(room, monster name, % of HP) for the first lair on `route` (not on the way we had, `old`) that could kill
        the party's weakest member: a hostile spawn expected to do DEADLY_PCT% of their max HP. None = none."""
        if not route or not getattr(self.s.world, "danger_fn", None):
            return None
        st = self.st
        hps = [h for h in (st.max_hp, self._weakest_hp()) if h]
        known = st.known_spells or self.cfg.attack_spells or st.char_class or self.cfg.char_class
        if not hps or not known:
            return None
        hp = min(hps)
        for ex in route:
            rm = tuple(ex.to)
            if rm == tuple(target) or rm in old:
                continue
            try:
                est, _n, worst = self.lair_danger(rm)
            except Exception:
                continue
            if worst and est >= hp * self.DEADLY_PCT / 100 and self.hostile(worst):
                return rm, worst.get("name") or "?", int(round(100 * est / hp))
        return None

    ACT_FAIL_RE = re.compile(r"\byou fail to (?!cast\b)\w|\byou are unable to (?:move|clear|budge|push|pull|lift|"
                             r"shift|unblock|open|climb)|\b(?:does|do|will) ?n[o']t (?:budge|move)\b")
    ACT_TRIES = 10          # a room command that works now and then ('clear rubble'): this many tries, then as before

    def _unwall_shown(self, here):
        """A walled / failed exit that the room on screen now shows (opened by hand: 'aim fork west' → "crumbling hole
        west") is open again — Tommy, 12-14: opened it himself and the Go to still said "no way into that area"."""
        v = self.st.view
        w = self.s.world
        if not here or v is None or not v.exits or time.time() - (v.t or 0) > 30:
            return
        shown = {norm_dir(str(e)) or str(e).upper() for e in v.exits}
        # a door still shown *closed* isn't open now: the locked door we just gave up on is in the exits line too
        # (sim 12-20: 'won't open — going round it' → 'shows open now' → back to the door, 544 times in 3 minutes)
        shown -= {norm_dir(str(e)) or str(e).upper() for e in (getattr(v, "closed", None) or ())}
        for store in (getattr(w, "walls", None), getattr(w, "failed_edges", None)):
            for k in [k for k in (store or {}) if k[0] == here and (norm_dir(str(k[1])) or str(k[1]).upper()) in shown]:
                store.pop(k, None)
                w.forget_routes()
                self.log(f"The {DIR_WORDS.get(k[1], k[1]).lower()} exit of {here[0]}/{here[1]} shows open now — "
                         "planning with it again")

    def _act_retry(self) -> bool:
        """'No exit' straight after the room command that opens it said it failed ("you fail to unblock the
        entrance"): not a wall — wait a moment and do it again (Dan, 12-14: "it clearly knows there's a path as it
        has done this walk already 10 times"). True = handled."""
        af = getattr(self, "_act_failed", None)
        st = self.st
        now = time.time()
        if not (af and self.walking and self.path and st.room and af[0] == st.room and now - af[1] < 8):
            return False
        self._act_failed = None
        tr = self.__dict__.setdefault("_act_tries", {})
        n, t0 = tr.get(st.room, (0, now))
        if now - t0 > 600:
            n, t0 = 0, now
        if n >= self.ACT_TRIES:
            tr.pop(st.room, None)
            self.log(f"'{af[2]}' {n} times at {st.room[0]}/{st.room[1]} — giving up on it for now")
            return False
        tr[st.room] = (n + 1, t0)
        self._no_exit, self._resends = None, (None, 0)
        self._act_wait = (st.room, now + 3.0)
        self.log(f"'{af[2]}' — trying again in a moment ({n + 1} of {self.ACT_TRIES})")
        return True

    def _unfail_lacking(self):
        """(pathing_stock 12-20) Exits gone round because the item that opens them wasn't in hand (Sandbar 16/287's
        'dig sand' without the king crab claw): usable again once it is — the 30-min fail would leave a Go to with the
        claw fetched saying "No walkable route"."""
        lk = getattr(self, "_lacking_edges", None)
        if not lk:
            return
        held = set(self.held_items() or ())
        w = self.s.world
        for key, items in list(lk.items()):
            if items <= held:
                lk.pop(key, None)
                (getattr(w, "failed_edges", None) or {}).pop(key, None)
                (getattr(w, "walls", None) or {}).pop(key, None)
                w.forget_routes()

    def route_around(self, here, d, why) -> bool:
        """An exit on the path won't work: remember it, and take another way to where the path goes next
        (Go to: plan the whole trip again without it). False = there's no other way."""
        if not here or not self.path:
            return False
        # the same exit 'gone round' again and again: board_fixes' splice puts a pyramid segment's door back into the
        # new route (that's how the timed doors get their retries), so a door that never opened was re-planned every
        # ~3 s forever (m12pyr L1). A few minutes of that per door, then "no other way" — the caller stops, saying why.
        # (Back-to-back only: the same door failing once a lap on a loop, minutes apart, isn't this)
        now_ = time.time()
        rt_ = self.__dict__.setdefault("_round_tries", {})
        n_, t0_, last_ = rt_.get((here, d), (0, now_, now_))
        if now_ - last_ > 30:
            n_, t0_ = 0, now_
        if n_ >= 3 and now_ - t0_ > self.ROUND_SAME_SECS:
            if self.ready("round_same", 30):
                self.log(f"…the {DIR_WORDS.get(d, d).lower()} exit of {here[0]}/{here[1]} keeps coming back as the way "
                         f"({n_} times in {int(now_ - t0_)} s) — not going round it again")
            rt_[(here, d)] = (n_, t0_, now_)
            return False
        rt_[(here, d)] = (n_ + 1, t0_, now_)
        w = self.s.world
        w.fail_edge(here, d)
        try:
            # (0.8.224, real logs — 1/160: 'ask Lord code', 'ask Lord code word', 'ask Lord codeword'… each tried 7
            #  times, 5 min standing still. A text exit that failed: its other wordings to the same room fail too)
            r_ = w.room(here)
            ex_ = r_.exits.get(d) if r_ else None
            if ex_ is not None and ex_.kind == "text":
                for d2, e2 in r_.exits.items():
                    # (report 12-11: only the wordings with the same check — 1/160 'ask Lord teleport' needs no quest
                    #  flag and was failed along with 'ask Lord code', so the Go to stopped with "the only way")
                    if d2 != d and e2.kind == "text" and tuple(e2.to) == tuple(ex_.to) and \
                            (getattr(e2, "req", None) or {}) == (getattr(ex_, "req", None) or {}):
                        w.fail_edge(here, d2)
        except Exception:
            pass
        self.log(f"{why} — going round it")
        # on the bottom bar too, while it walks the long way (Dan: "it doesn't say why")
        self.route_note = (f"Went round: {why.lower()} at {here[0]}/{here[1]}", time.time())
        self.why("route_around", frm=here, exit=d, why=why)
        mp = self.path
        if mp.title.startswith("Go to ") and mp.steps and mp.steps[-1].dest:
            dest, then = mp.steps[-1].dest, self.after_goto
            way_ = self.back_route(here, dest)
            deadly_ = self._deadly_on(way_, dest, {tuple(s_.dest) for s_ in mp.steps[self.idx:] if s_.dest})
            if deadly_:
                # (Dan, 12-11: Golem → Dhelvanen went round through the baby green dragons and died — "that should be
                #  avoided unless everybody's plenty big enough not to die to green dragons". A way round the wall
                #  that walks into a lair that could kill one of us isn't taken by itself: stop and say so)
                rm_, nm_, pct_ = deadly_
                self.stop(f"Stopped: {why}, and the way round goes through {nm_} at {rm_[0]}/{rm_[1]} "
                          f"(~{pct_}% of the weakest's HP) — Rego to go that way anyway, or pick another way")
                return True
            if not way_:
                (getattr(w, "failed_edges", None) or {}).pop((here, d), None)
                # (and the wall: left up, every Go to after said "MME's map has no way into that area at all" —
                #  the necromancer walk, 12-14)
                (getattr(w, "walls", None) or {}).pop((here, d), None)
                fu_ = getattr(self.s, "forget_unfindable", None)
                if fu_:
                    fu_(here, d)                     # (and off the disk: a restart put it back — report 12-20)
                w.forget_routes()
                self.log(f"…but the {DIR_WORDS.get(d, d).lower()} exit is the only way to {dest[0]}/{dest[1]} — "
                         "staying with it")
                self._only_way_hit = (here, d)       # (the hidden-exit search keeps searching on this)
                self.route_note = None
                return False
            if self.goto(dest, then=then, _retry=True):
                return True
            return False
        j = min(self.idx, len(mp.steps) - 1)
        while j < len(mp.steps) and mp.steps[j].room == here:
            j += 1                                   # rejoin past this room
        targets = [s.dest for s in mp.steps[max(0, j - 1):] if s.dest and s.dest != here][:6]
        for t in targets:
            route = self.back_route(here, t)
            if route and len(route) <= 60:
                self.log(f"…{len(route)}-step way round to {t[0]}/{t[1]}")
                self.detour, self._detour_from = route, None
                # the next visit to that room from here on, wrapping round a loop — not the first one in the path
                # (0.8.201, bug hunt: a loop through a hub twice jumped back to the earlier visit, re-walking half
                # the lap)
                n_ = len(mp.steps)
                self.idx = next((i % n_ for i in range(j, j + n_) if mp.steps[i % n_].room == t), self.idx + 1)
                self._send_exit(route[0])
                return True
        return False

    def _no_such_exit(self, step, here) -> bool:
        """The step says 'e' but the room on screen has no east exit (and the map has no hidden one there):
        we're not where we think — a look-alike room (48 'Rocky Trail's). Don't type into a wall over and
        over: ask the board where we are, then take the map route from there to where this step goes."""
        st = self.st
        d_ = step.dir
        v = st.view
        if self.in_deadly():
            return False                             # drowning: just take the step
        if not d_ or not v or v.exits is None or d_ in v.exits or v.name == "(dark)":
            self._wall = None
            return False
        r = self.s.world.room(here) if here else None
        ex = r.exits.get(d_) if r else None
        if ex is not None and not ex.visible:
            return False                             # a hidden exit MME knows about: the step opens/uses it
        now = time.time()
        w = getattr(self, "_wall", None)
        # (keyed on the room and step, not the redraw: each try's own blank line redraws the room, which used to start
        #  the count over, so it never stopped — loopsB B1, an endless 'pro' at 8/654 on the Dark-elf Moat loop)
        key = (tuple(here) if here else None, self.idx, d_)
        if not w or w[0] != key:
            self._wall = w = [key, now, 0, None, 0.0]
            shown = ", ".join(sorted(DIR_WORDS.get(x, x) for x in v.exits)) or "none"
            self.why("wall", step=self.idx + 1, move=d_, room=here, shown=sorted(v.exits))
            self.log(f"Step {self.idx + 1} goes {DIR_WORDS.get(d_, d_)}, but this {v.name} only shows "
                     f"{shown} — finding out where we really are")
            if self.locate_now("step goes through a wall"):
                return True
        if now - w[1] < 4 and st.locate_until > now:
            self.status = "Checking location"
            return True                              # the locate answer is on its way
        if w[2] and w[3] == st.view_seq and now - w[4] < 6:
            return True                              # the last try's room redraw isn't back yet
        lc = getattr(st, "located", None)
        tgt = getattr(self, "_goto_target", None)
        sure = st.room and lc and lc[0] == st.room and tuple(st.room) == tuple(step.room or ()) and now - lc[1] < 20
        wr = getattr(self, "_wall_replan", None)
        again = wr and wr[:2] == (tuple(st.room or ()), d_) and now - wr[2] < 60
        if tgt and self.path.title.startswith("Go to ") and (getattr(self, "_regoto_at", 0) or sure) and not again:
            # the room is known for sure (or a re-plan is already queued): plan the Go to again from here instead
            # of counting redraws to a stop — once per room and way (bug hunt 11-29: 'pro' said 13/530 at 10:07:25,
            # the queued re-plan was due at 27.4, and three redraws stopped the Go to at 27.0)
            self._wall_replan = (tuple(st.room or ()), d_, now)
            self._regoto_at = 0
            self.log(f"Step {self.idx + 1}: no {DIR_WORDS.get(d_, d_)} exit here — planning the Go to again")
            self.goto_bg(tgt, then=self.after_goto)
            return True
        w[2] += 1
        w[3], w[4] = st.view_seq, now
        here = st.room
        dest = step.dest
        if here and dest and here != dest:
            route = self.back_route(here, dest)
            if route and len(route) <= 40:
                self.log(f"At {here[0]}/{here[1]} — taking the map's way to step {self.idx + 1}'s room "
                         f"({len(route)} step{'s' if len(route) != 1 else ''})")
                self.detour, self._detour_from = route, None
                self.idx += 1                        # rejoin at the room this step leads to
                self._send_exit(route[0])
                return True
        if here:
            targets = {x.room for x in self.path.steps if x.room}
            route = self.back_route(here, targets) if targets else None
            if route:
                self.log(f"Off path at {here[0]}/{here[1]} — {len(route)}-step way back")
                self.detour = route
                self._send_exit(route[0])
                return True
        if w[2] >= 3 and now - w[1] >= 8:            # (3 tries AND 8 s: three quick redraws took 0.6 s — bug hunt 11-29)
            self.stop(f"Stopped: step {self.idx + 1} goes {DIR_WORDS.get(d_, d_)} but there's no such exit here, "
                      "and I can't tell which room this is")
            self.s.on_alert("Stopped — lost (no exit that way)")
        elif w[2] < 3:
            self.send("")
        return True

    def backstep(self) -> bool:
        """pMUD's Backstep: one step back to the room you came from (the exit that leads there)."""
        st, w = self.st, self.s.world
        hist = [h for h in st.history if h]
        here = st.room
        if not here or len(hist) < 2:
            self.log("Back: I don't know where you came from")
            return False
        # Back again (and again) walks further back along the way you came, not to and fro between the last two
        # rooms: the history holds the Back moves too (Grimor 12-07: six Backs went w, e, w, e, w, e). A Back
        # pressed in the room the last Back went to carries on down the same trail.
        bk = getattr(self, "_back_trail", None)
        if bk and bk["expect"] == tuple(here) and time.time() - bk["t"] < 300:
            trail, pos = bk["trail"], bk["pos"]
        else:
            # (12-25 report, 'back button going in circles after a few rooms': when the room after a Back wasn't the
            #  one expected — look-alike Slum Street rooms — the trail was rebuilt from a history holding the Back
            #  moves, so the next Back went to the room just left and on down that way. Now a step that returns to
            #  the room before cancels the step out (a breadcrumb trail): rebuilt, it still leads the way you came)
            trail = []
            for h in list(hist) + [here]:
                h = tuple(h)
                if trail and trail[-1] == h:
                    continue
                if len(trail) >= 2 and trail[-2] == h:
                    trail.pop()
                else:
                    trail.append(h)
            pos = len(trail) - 1
        if pos < 1:
            self.log("Back: that's as far back as I know")
            self._back_trail = None
            return False
        prev = trail[pos - 1]
        r = w.room(here)
        ex = next((e for e in (r.exits.values() if r else []) if tuple(e.to) == prev), None)
        if not ex:
            self.log("Back: no exit from here leads back")
            self._back_trail = None
            return False
        self._back_trail = {"trail": trail, "pos": pos - 1, "expect": prev, "t": time.time()}
        self.send(ex.text_command if ex.kind == "text" and ex.text_command else ex.dir.lower())
        return True

    def _check_arrival_meetup(self, target):
        """Arrived where a party member summoned us, but they aren't here (Dan, 2026-10-28: Miserable 'arrived' on
        Revolution but wasn't actually with him — a look-alike room, or he moved). Verify our room (pro) and ask
        them @where, then go to them."""
        sm = getattr(self.s.remote, "_summon", None)
        if not sm or sm.get("to") != target or time.time() - sm.get("t", 0) > 180:
            return
        by = sm.get("by")
        st = self.st
        here = {p.split()[0].strip(".,").lower() for p in (st.view.players if st.view else []) if p.split()}
        if not by or by.lower() in here:
            self.s.remote._summon = None                 # met up — nothing to chase
            return
        self.log(f"Arrived where {by} summoned me, but {by} isn't here — checking the room (pro) and asking @where")
        self.locate_now("summoner isn't in the room")
        self.s.remote._summon = None
        if self.cfg.party_comeback:
            cb = self.s.comeback
            cb.missing[by] = {"t": time.time(), "why": "left behind"}
            cb._ask_where(by)

    def locate_now(self, why="") -> bool:
        """Ask the board for the room number right away (pro → 'Location: 10,23')."""
        st, cfg = self.st, self.cfg
        cmd = (cfg.locate_cmd or "").strip()
        now = time.time()
        if not cmd or self.locate_off() or self.x.stunned() or st.in_combat or now - self._locate_at < 6 or \
                (self.in_deadly() and st.room):
            return False                         # (drowning and the tracker knows the room: don't stop to ask)
        self._locate_at, self._locate_seen = now, st.locate_ok
        self._known_since_locate = False
        st.locate_until = now + 4
        self.status = f"Checking location ({cmd})"
        self.send(cmd)
        return True

    def _drop_bad_learned(self):
        """The step that just failed used a way MudPilot 'learned' (not MME's): it was a bad guess — forget it,
        and plan the Go to again without it."""
        mp = self.path
        if not mp or not mp.steps:
            return
        for st_ in mp.steps[max(0, self.idx - 2):self.idx + 1]:
            if not st_.room or not st_.move:
                continue
            w = self.s.world
            r = w.rooms.get(st_.room)
            ex = next((e for e in (r.exits.values() if r else []) if w.LEARNED_TAG in (e.etype or "")
                       and (e.accepts(st_.move) or e.dir.lower() == st_.move.lower())), None)
            if ex and w.remove_learned(st_.room, st_.move, ex.to):
                self.log(f"Map: forgot '{st_.move}' at {st_.room[0]}/{st_.room[1]} — it was learned from a wrong "
                         "guess and doesn't work there; planning again without it")
                try:
                    self.s._learned_saved = -1
                    self.s.save_learned()
                except Exception:
                    pass
                tgt = getattr(self, "_goto_target", None)
                if tgt and mp.title.startswith("Go to "):
                    self._regoto_at = time.time() + 2.5      # once 'pro' has answered
                return

    def _confirm_arrival(self):
        """The room after a step: if what the game shows (name + exits + who's here, from one display) fits
        the room the path says we walked into, that's where we are — even when look-alike rooms
        (Rotting Glade, Trail…) leave the tracker unsure or it guessed a twin."""
        if self.pilot.on():
            self._expect_dest = None                 # Go to: the pilot places us (pro / tracker), never the path
            return
        ed = getattr(self, "_expect_dest", None)
        st = self.st
        if not ed or st.view is None or st.view_seq == ed[1] or st.pending:
            return
        self._expect_dest = None
        dest, origin = ed[0], ed[2]
        v = st.view
        if st.room == dest or v.name == "(dark)" or (origin and st.room == origin):
            return                                   # arrived as planned — or the move didn't happen
        lc = getattr(st, "located", None)
        if lc and st.room == lc[0] and time.time() - lc[1] < 20:
            return                                   # 'pro' just told us where we are: that beats the path's guess
        if self.s.world.match_room(dest, v.name, set(v.exits or [])):
            was = st.room or f"{len(st.candidates)} look-alikes"
            st.candidates = [dest]
            self.log(f"Placed by the path at {dest[0]}/{dest[1]} (the tracker had {was})")

    # ---------------------------------------------------------- one move at a time
    def _expect_move(self):
        self._expect_seq = self.st.view_seq
        self._expect_fail = self.st.move_failed

    def _awaiting_move(self, now) -> bool:
        """A move went out and the game hasn't answered yet (no new room, no 'you can't go that way').
        Never send the next step (or the same one again) until it does — otherwise a text exit like
        'go hole' that the room tracker didn't queue gets sent over and over while the room is coming in."""
        if self._expect_seq is None:
            return False
        st = self.st
        if st.view_seq != self._expect_seq or st.move_failed != self._expect_fail or st.dead:
            self._expect_seq = None
            return False
        return now - self._step_sent_at < min(float(self.cfg.step_timeout or 10), 10.0)   # never wait forever

    def _drifted(self, kind) -> bool:
        """pMUD's drift policy: knocked off the path (resync / detour) more than 6 times in 5 min, or 3 times
        the same way from the same room → stop and say so, instead of wandering."""
        now = time.time()
        here = self.st.room
        self._drift = [d for d in getattr(self, "_drift", []) if now - d[0] < 300] + [(now, kind, here)]
        same = sum(1 for d in self._drift if d[1] == kind == "detour" and d[2] == here and here)
        if len(self._drift) > 6 or same >= 3:
            why = (f"knocked off the path {len(self._drift)} times in 5 min" if len(self._drift) > 6
                   else f"the same {kind} from {here[0]}/{here[1]} 3 times")
            self._drift = []
            if now - getattr(self, "_drift_warned", 0) > 600:
                # first time: stop moving for a moment, look properly, then carry on
                self._drift_warned = now
                self.log(f"Drift: {why} — pausing 10 s and looking before carrying on")
                self.hold("drift", why)
                self._drift_release_at = now + 10
                self.st.pending.clear()
                self.send("")
                return True
            if self.st.room and now - getattr(self, "_drift_soft_at", 0) > 300:
                # we do know where we are (the room's certain): look properly, find our place, carry on —
                # an unattended night shouldn't end on a few missed room displays
                self._drift_soft_at = now
                self.log(f"Drift: {why} again — at {self.st.room[0]}/{self.st.room[1]} for sure, so pausing 30 s, "
                         "finding my place and carrying on")
                self.hold("drift", why)
                self._drift_release_at = now + 30
                self.st.pending.clear()
                if not self.locate_now("drifting"):
                    self.send("")
                return True
            self.stop(f"Stopped: {why} again — Copy diagnostics shows what happened")
            self.s.on_alert(f"Stopped: {why}")
            self.s.notify.send("stop", f"Stopped: {why}")
            return True
        return False

    CHANCE_TRIES = 40      # a '(Chance)' exit ('dig grave'): this many tries in its room, then stop

    def _chance_exit(self, here, move):
        """The '(Chance)' exit this move takes from here (it works now and then: 'dig grave'), or None."""
        r = self.s.world.room(here) if here else None
        m = str(move).strip()
        for ex in (r.exits.values() if r else []):
            if getattr(ex, "chance", False) and (ex.dir.lower() == m.lower() or ex.accepts(m)):
                return ex
        return None

    def _chance_item_gone(self, cn) -> bool:
        """A chance step's item ('dig grave' → the shovel) isn't in the pack any more: a Go to plans again (its
        needed-items check fetches another); anything else stops, saying what's missing."""
        nm = self.s.world.item_name(cn["num"]) or "item it needs"
        mp = self.path
        self._resends = (None, 0)
        if mp and mp.title.startswith("Go to ") and mp.steps and mp.steps[-1].dest and cfg_auto_get(self.cfg):
            self.log(f"'{cn['move']}' had no effect and the {nm} isn't in your pack any more — planning again to get one")
            self.goto_bg(mp.steps[-1].dest, then=self.after_goto, retry=True)   # (it says why if it can't)
            return True
        self.stop(f"Stopped: '{cn['move']}' needs the {nm}, and it isn't in your pack any more")
        self.s.on_alert(f"Need the {nm} for '{cn['move']}'")
        return True

    def _st_unanswered(self, pa, now) -> bool:
        """A Go to parked for 'st' (_goto_check): wait for the answer, up to 10 s. Re-planning at 3 s without it set off
        with the HP wall / door stats still unknown, and the 30 s 'st' cooldown wouldn't ask again (regr3 #5)."""
        if abs(self._cool.get("goto_st", 0) - pa[3]) > 1 or now - pa[3] > 10:
            return False
        st = self.st
        return not (st.max_hp_read and (st.picklocks or st.strength))

    def _move_kind(self, here, move) -> str:
        r = self.s.world.room(here) if here else None
        m = str(move).strip()
        if m.startswith((".", "@", "/")) or "@party" in m.lower() or "@do" in m.lower():
            return "party"
        for ex in (r.exits.values() if r else []):
            if ex.dir.lower() == m.lower() or ex.accepts(m):
                return ex.kind
        return ""

    def _heavy_weak(self) -> bool:
        """A weakness (strength drained, 'held') is why we're too heavy: it wears off by itself."""
        try:
            if "held" in (self.s.msgrules.conditions or {}):
                return True
        except Exception:
            pass
        return "held" in (getattr(self.x, "ailments", None) or {})

    HEAVY_COINS = ("copper farthing", "silver noble", "gold crown")     # never platinum or runic

    def _heavy_relief(self) -> bool:
        """'You are too heavy to move!' with no weakness: the pack's over its limit (chest loot, coins). Drop junk
        (Item rules / usual junk), then the cheapest coins not kept for the stash, as many as the overweight needs
        (3 coins an encumbrance point). With a party MudPilot standing here, stash coins (gold) may go too and that
        member is asked to pick them up. One drop every 8 s, each followed by a fresh 'i'."""
        st, cfg = self.st, self.cfg
        if not self.ready("heavy_relief", 8):
            return False
        enc = getattr(st, "enc", None)
        at = f" ({enc[0]}/{enc[1]} encumbrance)" if enc and len(enc) > 1 else ""
        try:
            if self.x.drop_unwanted():
                self.log(f"Too heavy to move{at} — dropping junk first")
                self.send("i")
                return True
        except Exception:
            pass
        if not enc or len(enc) < 2:
            return False                          # the 'i' after the refusal hasn't come back yet
        need = max(1, int(enc[0]) - int(enc[1]) + 1)
        keep = set(cfg.stash_coins or [])
        helper = False
        try:
            me = (cfg.my_name or "").lower()
            peers = {p.lower() for p in self.s.partysync.peers}
            here_ = {p.split()[0].strip(".,").lower() for p in ((st.view.players if st.view else []) or [])
                     if p.split()}
            helper = any(n.lower() != me and n.lower() in peers and n.lower() in here_ for n in (st.party or {}))
        except Exception:
            helper = False
        for k in self.HEAVY_COINS:
            have = int((st.coins or {}).get(k, 0) or 0)
            if have <= 0 or not cfg.drop_small_coins or (k in keep and not helper):
                continue
            n = min(have, need * 3)
            word = k + ("s" if n != 1 else "")
            self.log(f"Too heavy to move{at} — dropping {n} {word} to get going")
            self.send(cfg.drop_cmd.format(qty=n, item=word))
            st.coins[k] = max(0, have - n)
            if st.room:
                self._no_coin = {kk: t for kk, t in getattr(self, "_no_coin", {}).items() if time.time() - t < 300}
                self._no_coin[(st.room, k)] = time.time()       # (don't loot them straight back up; the party's
                # own MudPilots pick them up if their Loot settings want them — no asking, Dan 12-18)
            self.send("i")
            return True
        if self.ready("heavy_nothing_say", 60):
            self.log(f"Too heavy to move{at} — nothing cheap to drop (Loot: drop cheaper coins, stash coins and "
                     f"items are kept); trying again, stopping after {self.HEAVY_STOP_SECS // 60} minutes")
        return False

    def _resend_guard(self, here, move) -> bool:
        """Same move from the same room again and again without getting anywhere: refresh, then stop.
        A paid move (toll, boat fare) or a party command is never sent twice: a delayed answer would mean
        paying twice, or the whole party crossing a portal twice."""
        if self._lock_tries and (norm_dir(str(move)) or str(move).upper()) in {
                (norm_dir(str(k)) or str(k).upper()) for k in self._lock_tries}:
            return False                         # picking/bashing this door: retrying the move is the point
                                                 # (not a door left from somewhere else — loopsD D1: 'n' blocked forever)
        cn_ = getattr(self, "_chance_need", None)
        if cn_:
            if self.st.inv_seq == cn_["seq"] and time.time() - cn_["t"] < 10:
                self.status = "Checking your pack…"
                return True                          # the 'i' is on its way
            self._chance_need = None
            if self.st.inv_seq != cn_["seq"] and cn_["num"] not in (self.held_items() or set()):
                return self._chance_item_gone(cn_)
        key = (here, str(move).lower())
        last, n = self._resends
        if last == key and here and self._move_kind(here, move) in ("toll", "party"):
            self.stop(f"Stopped: '{move}' got no answer — not sending it again (it costs money or moves the party)")
            self.s.on_alert(f"Stopped at '{move}' — check the screen")
            return True
        if last == key and here and time.time() - getattr(self, "_heavy_move_at", 0) < 6:
            # 0.8.227.2 (Dan: PvP Miserable stopped): "You are too heavy to move!" is your pack, not the exit — never
            # counted against it (it went round NE, SW, E, then stopped on NW, the only way). A weakness wears off;
            # still too heavy after HEAVY_STOP_SECS: stop and say why. Try again every few seconds, not 6 a second
            now = time.time()
            if now - getattr(self, "_heavy_since", now) > self.HEAVY_STOP_SECS:
                self._resends = (None, 0)
                enc = getattr(self.st, "enc", None)
                at = f" ({enc[0]}/{enc[1]} encumbrance)" if enc and len(enc) > 1 else ""
                why = f"Stopped: too heavy to move{at} for {self.HEAVY_STOP_SECS // 60} minutes — drop something"
                self.stop(why)
                self.s.on_alert(why)
                return True
            # (bug hunt 11-29 stops N4: chest loot left Miserable at 7,666/5,040 and the comeback said "a weakness
            #  wears off" — there was no weakness. Weak: wait it out. Just heavy: drop cheap coins / junk, ask a peer.)
            if self._heavy_weak():
                if self.ready("heavy_wait_say", 20):
                    self.log("Too heavy to move — weakened; waiting for it to wear off, then trying again")
            else:
                self._heavy_relief()
            self.status = "Too heavy to move — waiting"
            self._resends = (key, n)
            if now - getattr(self, "_step_sent_at", 0) < 4:
                return True
            return False
        cant_ = last == key and here and time.time() - (getattr(self.st, "cant_act_at", 0) or 0) < 6
        if cant_:
            # (review_1201: a monster nobody fights keeps answering "You cannot do that right now!" — uncounted, the
            #  move went every ~3 s for ever; after EATEN_MAX in a row they count, so it looks, goes round, or stops)
            ek_, en_, et_ = getattr(self, "_eaten", (None, 0, 0))
            en_ = en_ + 1 if ek_ == key and time.time() - et_ < 60 else 1
            self._eaten = (key, en_, time.time())
            cant_ = en_ <= self.EATEN_MAX
        if last == key and here and (time.time() - getattr(self.st, "confused_fail_at", 0) < 6 or cant_):
            # (and "You cannot do that right now!" — a monster in the Dark Pit while climbing out, 2026-11-30)
            # confused / afraid: the game ate the move — that's not the exit failing, so don't count it
            if time.time() - getattr(self, "_confused_said", 0) > 20:
                self._confused_said = time.time()
                self.log("The game ate that move (confused, or can't act right now) — trying again")
            self._resends = (key, n)
            return False
        n = n + 1 if (last == key and here) else 0
        self._resends = (key, n)
        if n == 4:
            # a talk/command teleport behind a quest flag ('ask Jorah transport', NeutralQuest 2+) that does nothing:
            # the game ignores it without a word when the flag isn't yours — no use asking 4 more times. Go round it
            # (its other wordings too) and read the flags again (Grimor, 2026-12-02)
            w_ = self.s.world
            r_ = w_.room(here)
            ex_ = next((ex for ex in (r_.exits.values() if r_ else ())
                        if ex.dir.lower() == str(move).lower() or ex.accepts(str(move))), None)
            if ex_ is not None and ex_.kind == "text" and w_.ABIL_GATE_RE.search(ex_.etype or ""):
                self._quest_poke = time.time()
                self._resends = (None, 0)
                if self.route_around(here, ex_.dir, f"'{move}' from {here[0]}/{here[1]} did nothing (4 tries) — "
                                                    "it needs a quest flag you may not have"):
                    return True
                self._resends = (key, n)
            self.log(f"'{move}' from {here[0]}/{here[1]} hasn't moved me after 4 tries — looking around first")
            self.st.pending.clear()
            self._expect_seq = None
            self.send("")
            self._step_sent_at = time.time()
            return True
        if n >= 8 and self._chance_exit(here, move) is not None:
            # a '(Chance)' exit (a ~5% dig): failing is what it does — keep at it here, never 'round it' to the next
            # graveyard room with the same dig (m12 #4: 52 digs in 400 s, grave to grave); CHANCE_TRIES, then stop
            if n >= self.CHANCE_TRIES:
                self._resends = (None, 0)
                self.stop(f"Stopped: '{move}' from {here[0]}/{here[1]} didn't take me anywhere in {n} tries "
                          "(it only works now and then)")
                return True
            return False
        if n >= 8:
            self._resends = (None, 0)
            d = next((ex.dir for ex in (self.s.world.room(here).exits.values() if self.s.world.room(here) else [])
                      if ex.dir.lower() == str(move).lower() or ex.accepts(str(move))), str(move).upper())
            if self.route_around(here, d, f"'{move}' from {here[0]}/{here[1]} isn't getting anywhere"):
                return True
            self.stop(f"Stopped: '{move}' from {here[0]}/{here[1]} isn't getting anywhere (8 tries)")
            return True
        return False

    # ---------------------------------------------------------- loop rotation
    def rotation_loops(self) -> list:
        keys = [k.lower() for k in (self.cfg.rotate_loops or [])]
        by = {self.x.loop_key(mp): mp for mp in self.s.paths if mp.is_loop}
        return [by[k] for k in keys if k in by]

    def _rotate(self, mp, rec) -> bool:
        """End of a lap on a rotation loop: move on to the next one when this one's lairs came up
        mostly empty (it needs time to refill) or after N laps — the other loop refills meanwhile."""
        cfg = self.cfg
        if not cfg.rotate_on or self.s.autotune.active:
            return False                 # (an auto-tune test stays on one loop)
        loops = self.rotation_loops()
        key = self.x.loop_key(mp)
        keys = [self.x.loop_key(x) for x in loops]
        if len(loops) < 2 or key not in keys:
            return False
        why = None
        if cfg.rotate_mode == "laps":
            if self.laps >= max(1, int(cfg.rotate_laps or 1)):
                why = f"{self.laps} lap{'s' if self.laps != 1 else ''} done"
        elif rec:
            tot = rec["lairs_full"] + rec["lairs_empty"]
            if tot and 100.0 * rec["lairs_empty"] / tot >= int(cfg.rotate_empty_pct or 50):
                why = f"{rec['lairs_empty']}/{tot} lairs were empty"
        if not why:
            return False
        nxt = loops[(keys.index(key) + 1) % len(loops)]
        if not nxt.resolved or not nxt.steps or not nxt.steps[0].room:
            self.log(f"Rotation: can't place '{nxt.title}' on the map — staying on {mp.title}")
            return False
        self.log(f"Rotation: {why} on {mp.title} — moving on to {nxt.title}")
        self._rotating_to = nxt
        if self.goto(nxt.steps[0].room, then=nxt):
            return True
        self._rotating_to = None
        return False

    # ---------------------------------------------------------- danger check
    def _stretch_damage(self):
        """(damage, what) the next steps of the path can do: a trap on this step and the rooms just ahead whose room
        spell hurts (magma, a bog, a river without a raft) — the whole stretch, MME's most per room."""
        w, mp = self.s.world, self.path
        if not mp or not mp.steps:
            return 0, ""
        have = self.held_items() or set()
        total, traps, rooms = 0, 0, 0
        for i, s in enumerate(mp.steps[self.idx:self.idx + 60]):
            d = 0
            ex = step_exit(w, s)                    # (0.8.201, walk check: room-command exits too)
            if ex is not None and ex.kind == "trap":
                m = w.TRAP_RE.search(ex.etype or "")
                d += int(m.group(1)) if m else 30
                traps += 1
            sd = w.room_damage(s.dest, have) if s.dest else 0
            if sd:
                rooms += 1
            d += sd
            if not d:
                break
            total += d
            if ex is not None and ex.kind == "trap" and not sd:
                break                                # (a trap into a room that doesn't hurt: you can rest there before
                                                     #  the next one — the Ebon Blade corridor's 33 traps read as one
                                                     #  9,975-damage stretch, so it never rested: m58 R1)
        what = " and ".join(([f"a trap" if traps == 1 else f"{traps} traps"] if traps else []) +
                            ([f"{rooms} room{'s' if rooms > 1 else ''} that hurt"] if rooms else []))
        return total, what

    def _rest_barred(self) -> bool:
        """should_rest won't sit down right now (Stop's 2 minutes, a message rule's 'keep going', the pyramid timer):
        holding a step to 'rest first' would then stand there until that runs out (0.8.221, bug hunt: Black Dragons
        6/415). Same test as should_rest's."""
        if time.time() < getattr(self, "_no_rest_until", 0) and not self._fled and self.st.hp_pct() > 30:
            return True
        sk = getattr(self, "_rest_skip", 0)
        force = getattr(self, "_rest_skip_force", None)
        if sk and force is not None and time.time() - sk < self.SKIP_HOLD_SECS and self._under_kinds() <= force:
            return True                       # ⏩ clicked under a rest line (12-12): see should_rest
        if sk and time.time() - sk < 30 and not self._under_rest_line():
            # (Grimor, 12-10: "skip rest button not working" — ⏩ during 'Danger ahead — resting to 100% HP first'
            #  was taken, but this step hold kept him sitting till full. The ⏩ lets the danger top-up go as well)
            return True
        # (0.8.227.57, Dan's report 12-08 — Stock CaveWorm loop: the step out of 1/865 is marked don't-rest, and
        #  'Danger ahead — resting to 87% HP first' held the walk there while should_rest refused to sit down: he stood
        #  1-4 min a lap waiting on natural regen)
        return self._step_flag("DONTREST") and not self._fled and not self._dontrest_window([])

    def _trap_wall(self, step) -> bool:
        """12-20 (Dan, #57): a known trap on this step that would take you under the low-HP escape / hang-up line even
        at full HP — the Omni party leader walked into a 200-damage wheel trap with 227 max HP, sys-goto'd out and split
        the party. Take another way when there is one; else stop here and say so (Rego walks in anyway). Resting can't
        fix it, so it isn't tried. Not with disarming set up (a disarmed trap does nothing) or a 'go anyway' to this
        trip's damage. True = holding the step (gone round, or stopped)."""
        cfg, st, w = self.cfg, self.st, self.s.world
        thr = int(cfg.hangup_hp_pct or 0) if cfg.hangup_low_hp else 0
        if thr <= 0 or not st.max_hp or st.in_combat or not step.dest or not step.room:
            return False
        ex = step_exit(w, step)
        if ex is None or ex.kind != "trap":
            return False
        dmg, what = self._stretch_damage()
        if not dmg or st.max_hp - dmg >= st.max_hp * thr / 100:
            return False                             # full HP keeps you over the line: _hurt_ahead rests up for it
        if cfg.disarm_traps or self._trap_helper():
            return False                             # (disarmed first: _disarm_gate)
        mp = self.path
        goal = mp.steps[-1].dest if mp and mp.steps else None
        if goal and w.stretch_allowed(goal):
            return False
        here = tuple(step.room)
        key = (here, tuple(step.dest))
        go = getattr(self, "_trap_go", None)
        if go and go[0] == key and time.time() - go[1] < 1800:
            return False                             # you Rego'd past the stop: walk in
        r = w.room(here)
        d = next((k for k, e in r.exits.items() if e is ex), None) if r is not None else None
        why = (f"{what.capitalize()} {DIR_WORDS.get(d, d or '').lower()} of {here[0]}/{here[1]} can do up to {dmg} "
               f"damage — even at full HP ({st.max_hp}) that's under your {thr}% escape line")
        if d and self.route_around(here, d, why):
            return True
        self._trap_stopped = key
        self.stop(f"Stopped: {why}, and there's no other way — Rego to walk in anyway")
        return True

    def _note_trap_step(self, step):
        """The step about to go through a known trap: safety's low-HP check doesn't escape / hang up for that trap's
        own hit when nothing's in the room (12-20, Dan #62)."""
        try:
            ex = step_exit(self.s.world, step) if step.room and step.dest else None
            if ex is not None and ex.kind == "trap":
                self._trap_step = (tuple(step.room), tuple(step.dest), time.time())
        except Exception:
            pass

    def _hurt_ahead(self, step) -> bool:
        """0.8.190 (Dan): rest to full before a trap or a stretch of rooms that hurt (Volcano magma, a bog, a river
        without a raft) when what you have wouldn't take it without going under the hang-up line. Already full and it
        still wouldn't: go anyway (said once) — sitting there won't make it smaller."""
        cfg, st = self.cfg, self.st
        if not cfg.auto_rest or not st.max_hp or st.in_combat or not step.dest:
            return False
        if self._rest_barred():
            return False
        if step.room and self.s.world.room_damage(step.room, self.held_items() or set()):
            return False                             # in the middle of it already: sitting here hurts too — on out
        dmg, what = self._stretch_damage()
        if not dmg:
            return False
        line = st.max_hp * ((int(cfg.hangup_hp_pct or 0) if cfg.hangup_low_hp else 0) + 5) / 100
        key = (step.room, step.dest)
        if st.hp - dmg > line:
            return False
        if st.hp >= st.max_hp or st.max_hp <= dmg:
            # full already, or full wouldn't cover it either (0.8.222, Dan — walk_D2 D2-3: it rested ~2 min to full
            # when slightly under; a room or trap that can do your whole max HP isn't planned at all)
            if getattr(self, "_hurt_said", None) != ("full", key):
                self._hurt_said = ("full", key)
                self.log(f"{what.capitalize()} ahead can do up to {dmg} damage — more than you can spare even at full "
                         f"HP; going on")
            return False
        now = time.time()
        if not getattr(self, "_danger_hp", 0):
            self._danger_since = now
        if now - getattr(self, "_danger_since", now) > 600 and not st.resting:
            return False                             # couldn't rest up (something keeps interrupting) — carry on
        self._danger_hp = 100
        if getattr(self, "_hurt_said", None) != key:
            self._hurt_said = key
            self.log(f"{what.capitalize()} ahead (up to {dmg} damage) — resting to full first")
        return True

    def _guard_first(self, step, here, now) -> bool:
        """0.8.190 (Dan): a portal / hole MME only lets you use with the room clear ('nomonsters': the Deranged Priest's
        'go hole', the master assassin's 'push panel'): fight what's there first, then go. True = holding the step."""
        st, cfg, w = self.st, self.cfg, self.s.world
        mv = str(step.move or "")
        r = w.room(here) if here else None
        ex = next((e for e in r.exits.values() if e.accepts(mv)), None) if (r and mv and not step.dir) else None
        guarded = bool(ex is not None and (getattr(ex, "req", None) or {}).get("nomonsters"))
        guards = [rec for _s, rec in ((st.view.monsters if st.view else None) or [])
                  if guarded and rec and float(rec.get("exp") or 0) > 0]
        if not guards:
            if getattr(self, "_guard_hunt", False):
                self._guard_hunt, self.hunt_target = False, None
                self._guard_at = None
            return False
        names = ", ".join(sorted({g["name"] for g in guards}))
        # (Combat off too — Dan, 2026-11-13: "if the mobs need to be cleared prior to taking an exit" it fights them:
        # the Altar of Blood's teleport is the only way out of there)
        ga = getattr(self, "_guard_at", None)
        if not ga or ga[0] != here:
            est = self._fight_too_strong(guards)
            if est and not st.in_combat:
                # (0.8.223, m349 #5: an L10 took on the 1000-HP ancient willow — the same 'can I win this?' check as
                #  any fight we choose)
                # (livewalk_C 11-29, 7/7: the Shadow Lord wanders onto Talgarn's Ruined Bridge 14/10097 'jump west' —
                #  there's a longer way round, so take it; stop only when this exit is the only way)
                d_ = next((k for k, e in r.exits.items() if e is ex), None) if r is not None else None
                if d_ and self.route_around(here, d_, f"{names} guards '{mv}' here — too strong for you "
                                                      f"(~{est:.0f} damage)"):
                    return True
                self.stop(f"Stopped: {names} guards '{mv}' here — too strong for you (~{est:.0f} damage to you, max HP "
                          f"{st.max_hp}); not fighting it")
                return True
            self._guard_at = (here, now)
            self.log(f"{names} guards '{mv}' here — fighting it first")
        elif now - ga[1] > 300:
            self.stop(f"Stopped: couldn't clear {names} from {here[0]}/{here[1]} for '{mv}' in 5 minutes")
            return True
        if not self.hunt_target:
            self.hunt_target, self._guard_hunt = guards[0], True
        if not st.in_combat and self.ready("guard_look", 6):
            self.send("")                            # (did it die / leave? the room shows who's still here)
        self.status = f"Clearing the way — {names} guards '{mv}'"
        self._last_progress = now
        return True

    def _danger_ahead(self, step, mobs) -> bool:
        """Next room is a lair whose full spawn could take more HP than we can spare: rest up first."""
        cfg, st = self.cfg, self.st
        if not cfg.danger_check or not step.dest or st.in_combat or mobs:
            return False
        if self._rest_barred():
            return False
        dest = self.s.world.room(step.dest)
        if not dest or not dest.lair:
            return False
        need, a = self.s.danger.needed_pct(step.dest)
        if need is None:
            return False
        if not a.get("observed"):
            # only MME's numbers so far (no fights seen here yet): a heads-up on loops, never a forced rest
            if need > 100 and self.loop and self.s.danger._said.get(("sim", step.dest)) is None:
                self.s.danger._said[("sim", step.dest)] = 1
                self.log(f"Heads-up: MME says up to {a['count']}× {a['mob']} at {step.dest[0]}/{step.dest[1]} could hit "
                         f"hard (~{a['dmg']} damage). It'll know for sure after a few fights there.")
            return False
        lap = getattr(self, "laps", 0)
        key = (step.dest, lap)
        said = self.s.danger._said
        if need > 100:
            if said.get(step.dest) != lap:
                said[step.dest] = lap
                msg = (f"Danger: up to {a['count']}× {a['mob']} at {step.dest[0]}/{step.dest[1]} could do ~{a['dmg']} "
                       f"damage — more than your HP")
                self.log(msg)
                if cfg.danger_stop:
                    self.s.notify.send("stop", msg)
                    self.stop(f"Stopped: {msg}")
                    return True
            need = 100
        if st.hp_pct() < need - 0.5 and cfg.auto_rest:
            if not getattr(self, "_danger_hp", 0):
                self._danger_since = time.time()
            if time.time() - getattr(self, "_danger_since", time.time()) > 600 and not st.resting:
                return False                    # couldn't rest up (something keeps interrupting) — carry on
            self._danger_hp = need
            if said.get(("rest",) + key[:1]) != lap:
                said[("rest",) + key[:1]] = lap
                self.log(f"Danger ahead: up to {a['count']}× {a['mob']} ({a['dpr']}/round each, ~{a['dmg']} damage) — "
                         f"resting to {need:.0f}% HP first")
            return True
        return False

    # ---------------------------------------------------------- lair refill pacing
    def _lair_learn(self, now):
        """Feed the lair clock: what each lair looked like when we walked in, and when we left it empty."""
        st, lc = self.st, self.s.lairclock
        room = st.room
        if not room or not st.view or st.pending:
            return
        dg = getattr(self, "_dg", None)
        if dg and dg["room"] != room:
            if dg["fought"]:
                self.s.danger.observe(dg["room"], dg["hp0"] - dg["min"])
            self._dg = dg = None
        elif dg:
            dg["min"] = min(dg["min"], st.hp)
            dg["fought"] = dg["fought"] or st.in_combat
        r = self.s.world.room(room)
        if not r or not r.lair:
            self._lc_room = room
            return
        if getattr(self, "_lc_room", None) != room:
            self._lc_room = room
            self._dg = {"room": room, "hp0": st.hp, "min": st.hp, "fought": st.in_combat}
            stocked = any(rec for _sh, rec in st.view.monsters)
            lc.arrive(room, stocked, now)
            if not stocked and self.walking and self.loop:
                self.s.scripters.lair_empty(room, now)   # someone else just cleared it? (scripters.py)
            self._lc_empty_t = now
        elif not st.view.monsters and not st.in_combat and now - getattr(self, "_lc_empty_t", 0) > 2:
            self._lc_empty_t = now
            lc.seen_empty(room, now)
        lc.save()

    LAIR_PACING = False                       # the whole feature, whatever the profile's lair_pace says

    def _lair_pace(self, step, mobs) -> bool:
        """Next room is a lair that won't have refilled yet, and we're not full: rest/meditate here
        for those seconds instead of walking in on an empty room and resting later anyway.
        Switched off for now (Dan, 2026-11-01: "it still has issues waiting for lairs — disable that feature entirely
        and circle back to it down the road"): LAIR_PACING."""
        if not self.LAIR_PACING:
            self._pace_until = 0
            return False
        cfg, st = self.cfg, self.st
        now = time.time()
        pu = getattr(self, "_pace_until", 0)
        if pu:
            if now < pu and (st.resting or now - getattr(self, "_pace_set", now) < 8):
                self.status = f"Lair ahead refills in {pu - now:.0f} s — resting meanwhile"
                if not st.resting:
                    self.idle_regen(mobs, why=f"pacing: lair ahead refills in {pu - now:.0f} s")
                return True
            self._pace_until = 0
            return False
        if not cfg.lair_pace or not self.loop or not step.dest or mobs or st.in_combat:
            return False
        if self.s.scripters.catching_up():
            return False                              # someone just ahead clearing our lairs: catch up, don't wait
        dest = self.s.world.room(step.dest)
        if not dest or not dest.lair or not st.max_hp:
            return False
        if st.hp_pct() >= 100 and (not st.max_ma or st.ma_pct() >= 100):
            return False                              # full anyway: nothing to gain by stopping
        # (not "only below the rest line" — 0.8.128 tried that for Revolution, Dan 2026-10-31: walking on reaches the
        #  lair before it's back and its spawn is lost for the lap; the wait is spent anyway, so meditate through it)
        if [n for n in st.party if n.lower() != (cfg.my_name or "").lower()] and self.x.leading() is False:
            return False                              # following: not our call
        rem = self.s.lairclock.remaining(step.dest, now)
        if rem is None or rem < 4 or rem > int(cfg.lair_pace_max or 45):
            return False
        refill = self.s.lairclock.estimate(step.dest) or 0
        period = float(getattr(getattr(self.s, "clock", None), "period", 5.0) or 5.0)
        lap = len(getattr(self.path, "steps", None) or []) * period       # ~a round a room, before any fighting
        try:
            # better: how long your laps really take, fights and all (Evolution, 2026-11-01: 10 rooms ≈ 50 s by the
            # count, but 0.8–1.5 min a lap really — and it paced at every sentry lair, 332k/hr down to 163k/hr)
            lap = max(lap, self.s.loopstats.lap_secs(self.path) or 0)
        except Exception:
            pass
        if refill and lap >= refill:
            # we're back round before it refills anyway: it'll be full next lap, so waiting only slows the lap
            # (Dan, 2026-10-31, the dark-elf sentries: "30 second regen, 10 or so rooms at 5 seconds a piece —
            # they're full by the time you hit the next lap")
            return False
        self._pace_until, self._pace_set = now + rem, now
        self.log(f"Lair {step.dest[0]}/{step.dest[1]} ahead refills in ~{rem:.0f} s — resting here meanwhile")
        self.idle_regen(mobs, why=f"pacing: lair ahead refills in {rem:.0f} s")
        return True

    STATUE_WAIT_MAX = 20 * 60

    def _statue_wait(self, here, mobs) -> bool:
        """0.8.227.11 (Dan: "a loop that'll wait for the weeping statues to spawn a Death Shrieker before continuing
        on"). On a loop, a room whose spell turns an item lying there into a monster (worlddb.statue_spawns: the
        Blackwood graveyard's weeping statues → Death Shrieker): while the item's still there, stay — resting
        meanwhile — until the monster comes (the fight takes over) and the item's gone, then walk on. No statue (it
        already turned, someone else's kill): straight on. 20 minutes at most in one room."""
        st = self.st
        if not self.loop or not here or st.in_combat or mobs:
            return False
        sp = self.s.world.statue_spawns().get(tuple(here))
        if not sp:
            self._statue_at = None
            return False
        item, mon = sp
        w = self.s.world
        iname = (w.item_name(item) or "").lower()
        mname = (w.monsters.get(mon) or {}).get("name") or "the monster"
        v = st.view
        if not iname or not v or iname not in " ".join(n for _q, n in (v.items or [])).lower():
            self._statue_at = None
            return False                             # no statue here (it's turned already): on we go
        sa = getattr(self, "_statue_at", None)
        now = time.time()
        if not sa or sa[0] != tuple(here):
            sa = self._statue_at = (tuple(here), now)
            self.log(f"Waiting at the {iname} ({here[0]}/{here[1]}) for a {mname} to come")
        waited = now - sa[1]
        if waited > self.STATUE_WAIT_MAX:
            if getattr(self, "_statue_gave_up", None) != sa:
                self._statue_gave_up = sa
                self.log(f"No {mname} at the {iname} in {self.STATUE_WAIT_MAX // 60} min — walking on")
            return False
        self.status = f"Waiting at the {iname} for a {mname} ({int(waited // 60)}:{int(waited % 60):02d})"
        if not st.resting and self.ready("statue_look", 15):
            self.send("")                            # see whether it's come (and the statue's gone)
        self.idle_regen(mobs, why=f"waiting at the {iname}")
        return True

    def _lair_wait(self, here) -> bool:
        """Optional: on a loop, an empty lair room makes us wait a few seconds for it to fill."""
        cfg, st = self.cfg, self.st
        secs = int(cfg.lair_wait_secs or 0)
        if not secs or not self.loop or not here or (st.view and st.view.monsters):
            self._lair_wait_at = None
            return False
        r = self.s.world.room(here)
        if not r or not r.lair:
            return False
        if getattr(self, "_lair_wait_at", None) is None or self._lair_wait_room != here:
            self._lair_wait_at, self._lair_wait_room = time.time(), here
        left = secs - (time.time() - self._lair_wait_at)
        if left > 0:
            self.status = f"Waiting {left:.0f}s for the lair to fill"
            if self.ready("lair_look", 4):
                self.send("")
            return True
        return False

    def _boss_ahead(self, step) -> bool:
        """Stop before walking into a boss's room (Settings → Other → Bosses), like MegaMUD."""
        cfg = self.cfg
        dest = step.dest
        if not dest or getattr(self, "_boss_ok", None) == dest:
            return False
        if dest == getattr(self, "_goto_target", None) and self.path and self.path.title.startswith("Go to "):
            return self._boss_prep(dest)      # you asked to go there: get ready outside, then in
        if not cfg.stop_before_boss:
            return False
        bosses = self.s.world.bosses_by_room().get(dest) or []
        skip = {n.strip().lower() for n in (cfg.boss_no_stop or [])}
        gt = getattr(self, "_goto_target", None)
        want = self._goal_bosses({gt}) if gt and self.path and self.path.title.startswith("Go to ") else set()
        bosses = [b for b in bosses if b["name"].lower() not in skip and not self._is_hunted(b)
                  and b.get("exp", 0) > 0 and self.hostile(b)     # not the boatman or a shopkeeper
                  and not self._boss_refused(b)                   # (nor one the game won't let you attack)
                  and not self._boss_dead(b) and b["num"] not in want     # (or the boss this Go to is for)
                  and not self._boss_said_go(b)]
        if not bosses:
            return False
        pct = int(getattr(cfg, "boss_stop_pct", 40) or 0)
        st = self.st
        if pct and st.max_hp:
            from .danger import fight_estimate
            try:
                est = fight_estimate(self.s.danger, bosses, room=dest)
            except Exception:
                est = None
            if est is not None and est < st.max_hp * pct / 100:
                if getattr(self, "_boss_easy_said", None) != dest:
                    self._boss_easy_said = dest
                    self.log(f"{', '.join(sorted({b['name'] for b in bosses}))} ahead — about {est:.0f} damage "
                             f"expected, under {pct}% of your HP: walking straight in")
                return False                  # a minor boss for you (the rakshasha sage at 47): no stopping
        r = self.s.world.room(dest)
        names = ", ".join(sorted({b["name"] for b in bosses}))
        if self._boss_pass_ok(step, bosses):
            bp = getattr(self, "_boss_pass", None)
            if not bp or bp[0] is not self.path:
                bp = self._boss_pass = (self.path, set())
            if dest not in bp[1]:
                bp[1].add(dest)
                self.log(f"{names}'s room ({dest[0]}/{dest[1]}) is on the way, not where we're going — timing the "
                         f"round to walk in and out before the next one goes off")
            self._boss_passing = (dest, bosses, time.time())
            return False                              # a run-through room now: _round_wait times it, no attacking
        self.status = f"Stopped before {names} — Alt+R to go in"
        if getattr(self, "_boss_hold", None) != dest:
            self._boss_hold = dest
            for b_ in bosses:
                try:
                    if not self.s.bosses.rec(b_).get("manual"):
                        self.s.bosses.track(b_)  # on the Bosses tab now, with its Stop box to untick
                except Exception:
                    pass
            self.log(f"Stopped before {names}'s room ({dest[0]}/{dest[1]} {r.name if r else ''}). "
                     f"Alt+R (Options → Resume) walks in; untick its Stop box on the Bosses tab to never stop for it.")
            self.s.on_alert(f"Stopped before {names}")
            self.s.notify.send("stop", f"Stopped before {names} — Alt+R to go in")
        return True

    PREP_MARGIN = 150                    # s: blesses with less than this left are recast outside a boss's room

    def prep_margin(self) -> int:
        return self.PREP_MARGIN if time.time() < getattr(self, "_prep_bless_until", 0) else 0

    def _boss_prep(self, dest) -> bool:
        """(Dan, 12-10: "nice to bless the group before we go in swinging. Mudpilot's not real good about stopping
        before entering which unless the party is way overpowered should be a thing it does regularly") A Go to
        whose end is a boss's room stops in the room before: the party together, blesses that would run out soon
        recast (the MudPilot followers' too: '@mpsync prep'), rested to 90% HP — then in. A boss that's no match for
        you (expected to do under boss_prep_pct of your HP) is walked straight in on. Gives up waiting after
        boss_prep_secs (time spent resting doesn't count)."""
        cfg, st = self.cfg, self.st
        if not getattr(cfg, "boss_prep", True) or getattr(self, "_prep_done", None) == dest:
            return False
        bosses = [b for b in (self.s.world.bosses_by_room().get(dest) or [])
                  if b.get("exp", 0) > 0 and self.hostile(b) and not self._boss_refused(b) and not self._boss_dead(b)]
        if not bosses:
            return False
        names = ", ".join(sorted({b["name"] for b in bosses}))
        now = time.time()
        p = getattr(self, "_prep", None)
        if not p or p.get("dest") != dest:
            pct = int(getattr(cfg, "boss_prep_pct", 15) or 0)
            if pct and st.max_hp:
                from .danger import fight_estimate
                try:
                    est = fight_estimate(self.s.danger, bosses, room=dest)
                except Exception:
                    est = None
                if est is not None and est < st.max_hp * pct / 100:
                    self._prep_done = dest
                    self.log(f"{names} ahead — about {est:.0f} damage expected, under {pct}% of your HP: no need to "
                             "get ready, walking straight in")
                    return False
            p = self._prep = {"dest": dest, "spent": 0.0, "last": now, "said": ""}
            self.log(f"Outside {names}'s room ({dest[0]}/{dest[1]}) — getting ready before going in: party together, "
                     "blesses topped up, HP up")
            try:
                self.s.partysync.tell_prep(int(getattr(cfg, "boss_prep_secs", 90) or 90))
            except Exception:
                pass
        dt = now - p["last"]
        p["last"] = now
        if dt < 3 and not st.resting:
            p["spent"] += dt                  # (a rest doesn't use up the wait)
        limit = int(getattr(cfg, "boss_prep_secs", 90) or 90)
        self._prep_bless_until = now + 5
        why = ""
        me = (cfg.my_name or "").lower()
        mates = [n for n in (st.party or {}) if n and n.lower() != me]
        if mates:
            here = {(w or "").split()[0].lower() for w in ((st.view.players if st.view else None) or []) if w}
            missing = [n for n in mates if n.lower() not in here]
            if missing:
                why = "waiting for " + ", ".join(missing)
        if not why and st.max_hp and st.hp_pct() < 90:
            self._danger_hp = max(getattr(self, "_danger_hp", 0) or 0, 90)
            why = "resting up"
        if not why and not self._bless_keeps_sneak():
            # (report 12-13: sneaking, buffs_tick never casts a bless — it would end the sneak — so "blessing (pilg,
            #  apaw, grze)" stood outside Yeshuz for the whole wait with nothing going out)
            due = [b.get("cast") for b in (cfg.buffs or []) if b.get("enabled", True) and b.get("cast")
                   and self.buff_status(b)[0] and not self._not_my_spell(b)]
            if due:
                why = "blessing (" + ", ".join(due[:3]) + ")"
        if why and p["spent"] < limit:
            self.status = f"Outside {names}: {why}"
            if p["said"] != why:
                p["said"] = why
            return True
        self._prep, self._prep_done, self._prep_bless_until = None, dest, 0
        self.log(f"Ready — going in on {names}" + (f" (stopped waiting: {why})" if why else ""))
        return False

    def note_loop(self, mp):
        """The loop you're running, kept for '@reloop' — also across a restart (by its file name)."""
        self.last_loop_path = mp
        key = os.path.basename(getattr(mp, "filename", "") or "") or mp.title
        if key and self.cfg.last_loop != key:
            self.cfg.last_loop = key
            try:
                self.cfg.save()
            except Exception:
                pass

    def note_loop_mates(self):
        """Who's in my party while I lead a loop — '@reloop' invites them back (Dan, 2026-12-02). Kept across a
        restart; a party that broke mid-loop doesn't wipe it."""
        if not (self.walking and self.loop) or getattr(self.x, "_following", None):
            return
        me = (self.cfg.my_name or "").lower()
        mates = sorted(n for n in (self.s.state.party or {}) if n and n.lower() != me)
        if mates and mates != list(self.cfg.last_loop_mates or []):
            self.cfg.last_loop_mates = mates
            try:
                self.cfg.save()
            except Exception:
                pass

    def last_loop_mp(self):
        """The last loop run: this session's, else the one saved from before a restart (None if it's gone)."""
        mp = getattr(self, "last_loop_path", None)
        if mp is not None:
            return mp
        key = (self.cfg.last_loop or "").lower()
        if not key:
            return None
        for p in self.s.paths or []:
            if os.path.basename(getattr(p, "filename", "") or "").lower() == key or p.title.lower() == key:
                return p
        return None

    def _boss_pass_ok(self, step, bosses) -> bool:
        """0.8.227.12 (Dan: "Rather than stopping before entering a bosses room if its one we're just passing by, lets
        time rounds and get through the room without the round going off" — Shadowmaster, Harbinger, Headbanger the
        Void): the boss room isn't the end of the walk and the round timing is known — go through it like a loop's
        run-through room (in just after a round, out before the next, no attacking). Only a boss that stays put (not
        the Bloody Executioner, which comes after you). The end of a Go to, or no beat to time by: stop, as before."""
        mp = self.path
        if not mp or not self.walking:
            return False
        if not self.loop and self.idx >= len(mp.steps) - 1:
            return False                              # it's where this walk ends
        if self._round_left() is None:
            return False                              # no beat to time by
        return not any(self._boss_follows(b) for b in bosses)

    FOLLOW_BOSSES = {"bloody executioner"}            # known to come after you (Dan, 2026-11-28)

    def _boss_follows(self, b) -> bool:
        """A boss that comes after you out of its room: stop before it, as ever. MME's Type 3 (stationary) never does;
        the Bloody Executioner does; any other that turned up in the next room after we passed it is remembered on
        the Bosses tab (_boss_pass_check)."""
        if (b.get("attack_data") or {}).get("mtype") == 3:
            return False
        if b.get("name", "").lower() in self.FOLLOW_BOSSES:
            return True
        try:
            return bool((self.s.bosses.data.get(str(b["num"])) or {}).get("follows"))
        except Exception:
            return False

    def _boss_pass_check(self, here):
        """After walking through a boss's room between rounds: it's in the next room with us — it follows. Noted, so
        we stop before it from now on."""
        bp = getattr(self, "_boss_passing", None)
        if not bp or here is None:
            return
        now = time.time()
        if here == bp[0]:
            self._boss_passing = (bp[0], bp[1], now, True)     # in its room: the check is for the room after
            return
        if len(bp) < 4:
            if now - bp[2] > 60:
                self._boss_passing = None                       # never went in
            return
        v = self.st.view
        if now - bp[2] > 20:
            self._boss_passing = None
            return
        if not v or (v.t or 0) <= bp[2]:
            return                                              # the next room's not shown yet
        self._boss_passing = None
        try:
            seen = {b["num"] for b in self.s.bosses.bosses_in_view()}
        except Exception:
            return
        for b in bp[1]:
            if b["num"] in seen:
                try:
                    self.s.bosses.rec(b)["follows"] = True
                    self.s.bosses.save()
                except Exception:
                    pass
                self.log(f"{b['name']} followed us out of its room — stopping before it from now on")

    def _boss_dead(self, b) -> bool:
        """Dead by its own clock (the Bosses tab: killed, not due back yet). 0.8.189, realm walk sweep: a wandering
        boss has a row of rooms (the Bloody Executioner, 17/590–594) — killed in the first, the walk still stopped
        before each of the others ('Alt+R to go in'), and an unattended walk just stood there."""
        try:
            _txt, left = self.s.bosses.status(b["num"])
        except Exception:
            return False
        return left is not None and left > 0

    BOSS_GO_SECS = 300

    def _boss_said_go(self, b) -> bool:
        """Alt+R went in for this boss on this walk a moment ago. stock_walk 2026-12-01: a wandering boss has a row of
        rooms (the Bloody Executioner, 17/590-611 on the Winding Trail) — after Alt+R the walk stopped again before
        each of the next ~20 ('Alt+R to go in' 11-24 times on one Go to). He's in one of them; you said go."""
        g = getattr(self, "_boss_go", None)
        return bool(g and self.path is not None and g[0] == self.path.title and b["num"] in g[1]
                    and time.time() - g[2] < self.BOSS_GO_SECS)

    def resume_boss(self):
        """Walk into the boss room we stopped before."""
        if getattr(self, "_boss_hold", None):
            try:
                self._boss_go = (self.path.title if self.path else None,
                                 {b["num"] for b in self.s.world.bosses_by_room().get(self._boss_hold) or []},
                                 time.time())
            except Exception:
                self._boss_go = None
            self._boss_ok, self._boss_hold = self._boss_hold, None
            self.log("Going in")
            return True
        return False

    def _send_exit(self, ex):
        if self._swap:
            self.end_swap("moving on")
        self._detour_from = self.st.room
        self._detour_expect = ex.to
        self._detour_fail_seen = self.st.move_failed
        if ex.kind == "hidden" and "search" in ex.etype.lower() and \
                self._search_gate([f"search {DIR_WORDS.get(ex.dir, ex.dir).lower()}"], ex.dir, self.st.room):
            return
        if ex.kind == "hidden" and "search" in ex.etype.lower():
            pass                                     # searched (and found) by _search_gate
        elif ex.kind in ("hidden", "door") and ex.action_cmds() and self.s.world.action_at(ex) in (None, self.st.room):
            for c in ex.action_cmds():           # 'pull lever' etc. opens it
                self.send(c)
        cmd = ex.text_command if ex.kind == "text" and ex.text_command else ex.dir.lower()
        if self.st.room and self._resend_guard(self.st.room, cmd):
            return
        self.status = f"Detour → {ex.to[0]}/{ex.to[1]}"
        self._expect_move()
        self.send(cmd)
        self._step_sent_at = time.time()
        self._last_progress = time.time()
