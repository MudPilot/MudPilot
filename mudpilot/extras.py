"""More MegaMUD behaviours, kept out of automation.py's main loop:

* cures (poison, blindness, disease, held/webbed) and the Spells-tab extras
  (HP/mana regen when resting, a spell when HP/mana tops out, max attack casts per fight)
* party: party blesses, @wait/@ok while resting, leader waits for the party, attack
  what the leader attacks, help bash, share cash, @panic when running, par after combat
* PvP spells: a prioritised list cast each round at a player (e.g. mystic mist every
  25 rounds, sleep every round), then melee
* auto-roam: wander through allowed exits, opening doors where allowed
"""
from __future__ import annotations

import random
import re
import time

from .gamestate import CHAT_LINE_RE
from .worlddb import DIR_WORDS, norm_dir


def room_text(txt):
    r"""'14/6534' as a (map, room) key, and also '14\6534', '14 6534', '14,6534', '14-6534'. 0.8.200: Miserable's
    Stonecaps stash was typed as '14\6534'; only '/' was read, so the loop had no stash room and kept its cash."""
    m = re.match(r"^\s*(\d+)\s*[/\\,\s-]\s*(\d+)\s*$", txt or "")
    return (int(m.group(1)), int(m.group(2))) if m else None


def coin_kind_(name):
    from .gamestate import coin_kind
    return coin_kind(name)


def parse_carry(text):
    from .gamestate import parse_item_list
    return parse_item_list(text or "")

STATUS_RES = {
    # ("You feel sick." is the rotting beholder's stench, not poison — gamestate.sick has it; as poison it cast
    #  cure poison every 4 s and "You feel less sick." never cleared it. 0.8.201, bug hunt)
    "poison": (re.compile(r"you (?:are|have been|were) poisoned|poison (?:courses|seeps)", re.I),
               re.compile(r"no longer poisoned|poison (?:wears off|is cured|leaves)|you feel (?:much )?better|cured? (?:of )?(?:the )?poison", re.I)),
    "blind": (re.compile(r"you (?:are|have been|go) blind|you can'?t see a thing|you are blinded|blinds you", re.I),
              re.compile(r"(?:you can|able to) see again|no longer blind|your (?:sight|vision) (?:returns|clears)", re.I)),
    "disease": (re.compile(r"you (?:are|have been|feel) diseased|you feel (?:feverish|a disease)|disease (?:takes|spreads)", re.I),
                re.compile(r"no longer diseased|disease (?:wears off|is cured|leaves)|fever breaks", re.I)),
    "held": (re.compile(r"you are (?:held|paralyz|webbed|entangled|stuck|engulfed)|you can'?t move|holds you in place", re.I),
             re.compile(r"you can move again|you (?:are|break) free|no longer (?:held|paralyz|webbed|entangled|engulfed)|"
                        r"you (?:are released|escape|struggle free)", re.I)),
    "confused": (re.compile(r"you (?:are|feel) confused", re.I), re.compile(r"no longer confused|mind clears", re.I)),
    "knocked": (re.compile(r"you are knocked (?:off your feet|down|to the ground)|you are flat on your back", re.I),
                re.compile(r"you (?:get|climb|scramble|struggle) back (?:on|onto|to) your feet|you stand (?:back )?up", re.I)),
    "stunned": (re.compile(r"^you are stunned|^you have been stunned|stuns you\b", re.I),
                re.compile(r"no longer stunned|you (?:recover|shake off) (?:from )?(?:the |your )?stun|"
                           r"^the shock wears off", re.I)),
}
WEAR_OFF_RE = re.compile(r"wears? off|no longer|fades?\b|dissipates?|disappears?|vanish|returns? to normal|less (?:protected|"
                         r"evasive|quick)|you feel (?:less|weaker|slower|vulnerable)", re.I)
OTHER_OUTPUT_RE = re.compile(r"travel party|^obvious exits|^also here|^you notice|^\[|experience|^\*combat|"
                             r"^you (?:gain|hit|miss)|^the following|telepaths|gossips|says|^\w+ just ", re.I)
# party / movement / state lines that say "no longer" but are never a bless (Dan, 2026-11-12: PVEREV's crozier
# learned "You are no longer following Evolution." as divine intervention's wear-off, so it was never recast)
NOT_BLESS_RE = re.compile(r"follow|party|\bgroup\b|no longer (?:hidden|sneaking|resting|meditating|afk|in |on |at )|"
                          r"you (?:stop|are no longer) (?:resting|meditating|sneaking|hiding)|^-- ", re.I)
# a hit is never a wear-off: "A fire elemental appears and scorches X for 300 damage, then vanishes!"
DAMAGE_RE = re.compile(r"\bfor \d+ damage\b", re.I)
# a cure cast on someone: "You cast cure poison on Hog!", "Evolution casts cure poison on Buddy!"
CURE_ON_RE = re.compile(r"^(?:You|[A-Z][A-Za-z'-]+) casts? (?:cure \w+(?: \w+)?|freedom|remove curse) (?:on|upon) "
                        r"([A-Za-z'-]+)", re.I)
CAST_NOISE_RE = re.compile(r"^(?:you cast|you attempt|you don't have|you can't|huh\?|\[hp=|obvious exits|also here|you notice)", re.I)
PICKUP_RE = re.compile(r"^You picked up (\d+) (.+?)\.?$", re.I)
BASH_RE = re.compile(r"^([A-Z][a-z]+) (?:bashes|smashes|tries to bash|throws (?:him|her)self against) (?:the |a )?(?:\w+ )?"
                     r"(?:door|gate|portcullis)[^.]*?\b(north(?:east|west)?|south(?:east|west)?|east|west|up|down|above|below)", re.I)
PVP_ON_RE = re.compile(r"^([A-Z][a-z]+)\s+(?:swings|attacks|hits|slashes|smashes|stabs|bashes|punches|kicks|strikes|lunges|"
                       r"casts|fires|shoots|backstabs|crushes|cuts|pierces|whips|clubs|jumpkicks)\b.*?\b([A-Z][a-z]+)\b")
DEAD_RE = re.compile(r"^([A-Z][a-z]+) (?:collapses|falls to the ground|is dead|dies|has been slain)", re.I)


class Extras:
    def __init__(self, bot):
        self.b = bot
        self.ailments: dict = {}          # name -> since
        from .partycare import PartyCare
        self.care = PartyCare(self)
        self._was_full_hp = self._was_full_ma = True
        self._casts_this_fight = 0
        self._cast_unresolved = 0.0       # when the last counted cast went out, until its round shows (0 = shown)
        self._pblessed: dict = {}         # (cast, name) -> time cast
        self.pvp_target: str | None = None
        self.pvp_seen = 0.0
        self._pvp_cast: dict = {}         # cast -> time
        self._sent_wait = False
        self._wait_since = 0.0
        self._left_behind = None
        self._behind_since = 0.0
        self._leader_gone_since = 0.0
        self._followed = None
        self._leader_target = None        # (monster word, time)
        self.roaming = False
        self.waiting_on: list = []
        self._roam_from = None
        self._roam_cmd_room = None
        self._last_cast_buff = None       # (buff key, time) — to learn its start message
        self._bless_active: dict = {}     # buff key -> since
        self._was_combat = False
        self.looted: set = set()          # items the Get button picked up this session (to stash)
        self.held_for_me: dict = {}       # member -> {item: count} they picked up because it was too heavy for us
        self._pvp_curse: dict = {}
        self._pvp_pending = None
        try:
            cfg = bot.cfg
            if cfg.pvp_base:
                self._pvp_restore()      # PvP is off at start-up: your usual settings back (PvP hang-up and all)
            cfg.pvp_mode = False
            if cfg.active_config == self.PVP_SLOT:
                cfg.switch_config(cfg.pvp_back_slot or "1")
        except Exception:
            pass

    @property
    def st(self):
        return self.b.st

    @property
    def cfg(self):
        return self.b.cfg

    def send(self, c):
        self.b.send(c)

    def me(self):
        return (self.cfg.my_name or "").lower()

    def leader(self) -> str | None:
        cfg, st = self.cfg, self.st
        if cfg.party_leader:
            return None if cfg.party_leader.lower() == self.me() else cfg.party_leader
        fl = getattr(self, "_following", None)     # "You are now following Revolution."
        if fl and (not st.party or any(n.lower() == fl.lower() for n in st.party)):
            return fl
        first = next(iter(st.party), None)         # MajorMUD lists the leader first
        return first if first and first.lower() != self.me() else None

    def leading(self) -> bool:
        st = self.st
        if not st.party:
            return False
        if self.cfg.party_leader:
            return self.cfg.party_leader.lower() == self.me()
        return self.b.walking or self.roaming or getattr(self, "_own_party", False)

    # ------------------------------------------------------------ leader gone
    LEADER_LEFT_RE = re.compile(r"^([A-Z][a-z]+) just (left the Realm|disconnected|hung up|logged off)", re.I)
    LEADER_BACK_RE = re.compile(r"^([A-Z][a-z]+) just entered the Realm", re.I)
    BEHIND_SECS = 30
    WALKS_IN_RE = re.compile(r"^([A-Z][a-z]+) (?:walks|sneaks|runs|wanders) into the room from", re.I)
    WALKED_IN_SECS = 8

    def _walk_in_break(self, t, now):
        """Someone outside the party walks in — or logs back in here ("Miserable walks into the room from nowhere")
        — on a PvP realm: no area spells from this moment (walked_in() holds them until the room list shows who's
        here), and if the game is repeating our area spell, break off at once so the next round doesn't hit them.
        Dan, 2026-11-18: Miserable logged back in where he'd hung up, straight into Revolution's tempest; holding
        area spells the whole time a member is out would cost too much in rooms that spawn big."""
        cfg, st = self.cfg, self.st
        if not cfg.pvp_realm:
            return
        m = self.WALKS_IN_RE.match(t)
        if not m:
            return
        n = m.group(1)
        if n.lower() == self.me() or any(n.lower() == x.lower() for x in (st.party or [])):
            return
        self._walked_in = (n, now)
        if not st.in_combat or not cfg.break_cmd or now - (getattr(self.b, "_area_cast_t", 0) or 0) > 60:
            return
        self.b._area_cast_t = 0
        self.b.log(f"{n} walked in while the area spell is repeating — breaking off so it doesn't hit them")
        self.b.send(cfg.break_cmd)

    def walked_in(self, now=None) -> str | None:
        """Who walked in just now (under 8 s, until a fresh room list says who's here)."""
        w = getattr(self, "_walked_in", None)
        now = now or time.time()
        if not w or now - w[1] > self.WALKED_IN_SECS:
            return None
        v = self.st.view
        if v is not None and (v.t or 0) > w[1] + 0.5:
            return None                       # the room list after they came in: aoe_blocked reads the players there
        return w[0]

    def _leader_lines(self, t, now):
        self._walk_in_break(t, now)
        fl = getattr(self, "_following", None) or getattr(self, "_followed", None)
        m = self.LEADER_LEFT_RE.match(t)
        if m and not getattr(self, "_following", None) and \
                now - (getattr(self, "_followed_t", 0) or 0) >= self.b.s.LEADER_MEMORY:
            # someone we followed hours ago isn't our leader any more: their logging off and back on mustn't send
            # us across the realm to them (Evolution, 2026-11-21: camping outside Lallim, 3.5 h after leaving
            # Miserable's party — Miserable restarted for an update and Evolution walked 481 steps, through 10
            # dangerous lairs, to the zombie pen)
            fl = None
        tr = getattr(self.b.s, "training", None)
        if m and fl and m.group(1).lower() == fl.lower() and tr is not None and tr.holding_comeback() \
                and m.group(2).lower() == "left the realm":
            # the leader went to train (its 'trip on' came first): a realm excursion, back in a moment and it
            # invites us again — no alarm, no waiting game (0.8.200 auto-train)
            self._followed = fl
            self.b.log(f"Leader {fl} is training — waiting for its invite")
            return
        if m and fl and m.group(1).lower() == fl.lower():
            self._followed = fl
            self._leader_gone_since = now
            why = m.group(2).lower()
            self.b.log(f"Leader {fl} {why} — staying put and resting up")
            self.b.s.notify.send("leader", f"{fl} (your party leader) {why}. Waiting where we are.")
            self.b.s.on_alert(f"Leader {fl} {why}")
            return
        m = self.LEADER_BACK_RE.match(t)
        if m and getattr(self, "_leader_gone_since", 0) and m.group(1).lower() == (fl or "").lower():
            self._leader_gone_since = 0
            self.b.log(f"Leader {m.group(1)} is back in the Realm — asking for an @invite, then @rego")
            self.b.s.notify.send("leader", f"{m.group(1)} is back in the Realm")
            # Dan, 2026-10-29: Buddy stood in Revolution's room for 8 minutes after Revolution came back, waiting
            # to be invited — ask, join, then @rego them (same as after our own restart)
            self.b.s._rejoin = {"leader": m.group(1), "t": now, "asked": now - 15, "tries": 0, "joined": False,
                                "ask_first": True}

    @property
    def leader_gone(self) -> str | None:
        """Our leader logged off / dropped, or we've been left behind in another room."""
        if not self.cfg.leader_watch:
            return None
        fl = getattr(self, "_followed", None)
        if getattr(self, "_leader_gone_since", 0) and fl:
            return f"{fl} left the Realm"
        return getattr(self, "_left_behind", None)

    def portal_follow(self) -> bool:
        """The leader stepped through a portal that breaks the party (the Negative Power Plane vortex):
        go through after them. The leader invites us again on the far side (Join if invited / @join)."""
        pw = getattr(self, "_portal_watch", None)
        st = self.st
        if not pw:
            return False
        tr = getattr(self.b.s, "training", None)
        if tr is not None and tr.holding_comeback():
            self._portal_watch = None                 # the party broke for a training trip, not a portal (0.8.200)
            return False
        now = time.time()
        if now - pw["t"] > 10 or not self.cfg.party_teleport_bring or st.in_combat:
            self._portal_watch = None
            return False
        if now - pw["t"] < 1.0 or not st.view or (pw["room"] and st.room and st.room != pw["room"]):
            return False
        # the party broke because the leader left the game, or because we joined someone else's party — nobody went
        # through anything (live 12-20 13:25: Dimebag logged off for the 0.8.299 update, "You are no longer following
        # Dimebag" came next, and Tommy typed the room's only command, 'disarm trap sw': spikes, 97 HP; 12-13/14/17
        # the same on leader update restarts; 12-18 Buddy joining another party 'followed' with 'buy 0 raft' 4 times)
        gone = getattr(self, "_leader_gone_since", 0) and \
            (getattr(self, "_followed", None) or "").lower() == pw["leader"].lower()
        fl = getattr(self, "_following", None)
        if gone or (fl and fl.lower() != pw["leader"].lower()):
            self._portal_watch = None
            return False
        if any(pw["leader"].lower() == p.split()[0].strip(".,*").lower() for p in (st.view.players or []) if p):
            return False                              # still here — it was a plain disband
        if abs(pw["t"] - getattr(self, "_leader_walked", 0)) < 10:
            self._portal_watch = None                 # the leader walked out an ordinary exit: comeback's job
            return False
        r = self.b.s.world.room(st.room) if st.room else None
        cmds, dest = [], {}
        for ex in (r.exits.values() if r else []):
            if ex.kind == "text" and ex.text_commands:
                cmds.append(ex.text_commands)
                if not ex.chance and not ex.scatter:
                    dest[ex.text_commands[0]] = ex.to
        wd = pw.get("word") or ("", 0)
        word = wd[0] if abs(pw["t"] - wd[1]) < 15 else ""   # (an old 'steps into' from minutes ago isn't this one)
        pick = None
        if word:
            pick = next((c[0] for c in cmds if any(w in " ".join(c).lower() for w in word.split()[-1:])), None)
        if pick is None and len(cmds) == 1:
            pick = cmds[0][0]
        self._portal_watch = None
        if not pick:
            return False
        self.b.log(f"{pw['leader']} went through ('{pick}') and the party broke — following")
        self.send(pick)
        if dest.get(pick):
            # where it takes us, so '@where' answers right even if the far side is pitch black (Omni 12-28: Tank
            # kept saying 7/1008 from the dark plane and the leader gave up looking)
            self.b.s.state.set_room(dest[pick])
        return True

    def leader_watch(self):
        """Following someone and they're not in our room any more for a while (we got left behind:
        resting, held, a door): say so once, and on the phone."""
        cfg, st = self.cfg, self.st
        if self.portal_follow():
            return
        fl = getattr(self, "_following", None)
        if fl:
            self._followed = fl
            self._followed_t = time.time()
        if not cfg.leader_watch or not fl or self.b.walking or st.in_combat or not st.view:
            self._behind_since = 0
            self._left_behind = None
            return
        here = {p.lower() for p in (st.view.players or [])}
        # a pitch-black room shows nobody — that's not the leader gone (Revolution, 2026-11-06, in the Frozen
        # Cavern's Dark Hole with Miserable right there: '@wait', 'Miserable isn't here — left behind')
        # (hunt 12-20: blind is the same — "You are blind." for every room the leader leads us into; 30 s on it said
        #  'left behind' and '@wait' stopped the leader for the whole blindness)
        dark = st.view.name in ("(dark)", "(blind)") or time.time() - (getattr(st, "dark_at", 0) or 0) < 5
        # the leader walked in since this room was shown (a party member's arrival asks for no look - party sim 12-12)
        mv = (getattr(st, "member_moves", None) or {}).get(fl.split()[0].lower())
        came = bool(mv and mv[1] == "in" and mv[0] >= (st.view.t or 0))
        # …and walked out since (hunt 12-20 party_sim_stock: we couldn't follow a step — held, blocked — and stood
        #  where we were; the room's list from before still had the leader on it, so we never said 'left behind')
        went = bool(mv and mv[1] == "out" and mv[0] >= (st.view.t or 0))
        if dark or came or (not went and (fl.lower() in here or any(fl.lower() in p for p in here))):
            self._behind_since = 0
            if self._left_behind:
                self.b.log(f"Back with {fl}")
                if getattr(self, "_behind_waited", None) == fl and not self._sent_wait and \
                        not self.__dict__.get("_hold_reasons") and (cfg.party_resume_msg or "").strip():
                    # the left-behind '@wait' below has its @ok too (party sim 2026-12-01: the leader came and got us,
                    # then stood with us 45 s - "they look ready but never sent @ok"; party 11-28 09:41, 11-30 20:51)
                    self.send(f"/{fl} {cfg.party_resume_msg.strip()}")
                    self.b.log(f"Told {fl} @ok — ready to go")
            self._left_behind = None
            self._behind_waited = None
            return
        now = time.time()
        if not getattr(self, "_behind_since", 0):
            self._behind_since = now
        if self._left_behind and now - self._behind_since >= 2 * self.BEHIND_SECS and st.room and \
                not cfg.hands_off and now - getattr(self, "_behind_cb_at", 0) >= 120 and \
                fl.lower() not in {n.lower() for n in (st.party or {})}:
            # still left behind a minute on: the @wait is a hold, not a 'come and get me' — ask (12-14: stuck at a
            # toll gate with no money, it sent @wait every few minutes for 20 minutes and nobody came)
            self._behind_cb_at = now
            self.send(f"/{fl} @comeback {st.room[0]}/{st.room[1]}")
            self.b.log(f"Still no {fl} — asked them to come back for me at {st.room[0]}/{st.room[1]}")
        if now - self._behind_since >= self.BEHIND_SECS and not self._left_behind:
            self._left_behind = f"{fl} isn't here — left behind"
            self.b.log(f"Following {fl} but they haven't been in this room for {self.BEHIND_SECS} s — waiting here")
            self.b.s.notify.send("leader", f"Left behind: {fl} hasn't been in the room for {self.BEHIND_SECS} s")
            if cfg.leader_gone_wait_cmd:
                self.send(cfg.leader_gone_wait_cmd.replace("{name}", fl))
                self._behind_waited = fl if "@wait" in cfg.leader_gone_wait_cmd.lower() else None

    NO_GANG_SECS = 600

    def say_party(self, msg):
        # (01-02 report: every run from the gigantic black ooze sent 'bg @panic' to a travel party that isn't a gang:
        #  "You are not in a gang at the present!" each time, three wasted commands while the ooze hit. After that
        #  answer, gangpath messages are skipped for 10 minutes, then tried again)
        now = time.time()
        if now < getattr(self, "_no_gang_until", 0):
            if self.b.ready("no_gang_note", 120):
                self.b.log(f"Not in a gang: not sending gangpath '{msg}'")
            return
        self._bg_sent_at = now
        self.send(f"bg {msg}")

    # ------------------------------------------------------------ lines
    def note_line(self, text: str):
        t = text.strip()
        low = t.lower()
        st, cfg = self.st, self.cfg
        now = time.time()
        if low.startswith("you are not in a gang") and now - getattr(self, "_bg_sent_at", 0) < 10:
            self._no_gang_until = now + self.NO_GANG_SECS
        if getattr(self, "_pvp_pending", None):
            self._pvp_line(low)
        # an item spell that needs the item in hand: equip it, use it, put the weapon back — and remember
        if re.search(r"must (?:be )?(?:have|hold|wield|equip|wear)\w*.*(?:to (?:use|cast)|equipped)|"
                     r"not (?:equipped|wielding|holding) (?:that|it)", low):
            self._fix_item_bless()
        # Paradigm's 'stat' lists what's up and for how long: "You feel armoured! (111s)"
        # ...and past ~5 minutes only whole minutes: "A halo appears over your head! (7m)"
        mt = re.match(r"^(.+?[!.])\s*\((?:(\d+)s|(\d+):(\d\d)|(\d+)m\s*(\d+)s|(\d+)m)\)$", t)
        if mt:
            secs = int(mt.group(2)) if mt.group(2) else (int(mt.group(3)) * 60 + int(mt.group(4))) if mt.group(3) \
                else int(mt.group(5)) * 60 + int(mt.group(6)) if mt.group(5) else int(mt.group(7)) * 60
            self._sync_bless(mt.group(1).strip().lower(), secs)
            if getattr(self, "_stat_block", None):
                self._stat_block["seen"].add(mt.group(1).strip().lower().rstrip("!. "))
        sb_ = getattr(self, "_stat_block", None)
        if sb_ is not None and now - sb_["t"] < 3:
            if low.startswith("willpower:") or " willpower:" in low:
                sb_["effects"] = True                # what follows is the list of what's on you now
            elif sb_.get("effects") and t and not t.startswith("["):
                sb_.setdefault("lines", []).append(low)
        if "lives/cp" in low and low.startswith("name:"):
            # the 'st' listing starts: whatever bless isn't in its effects list is down (pMUD) — catches a
            # dispel or a wear-off line we missed
            self._stat_block = {"t": now, "seen": set()}
        # whose party is it? (the leader can't change rank — don't keep trying)
        if low.startswith("you may not leave your current rank in your own party"):
            self._own_party, self._rank_tries = True, 99
        elif re.match(r"^you have invited \w+ to follow you|^\w+ started to follow you", low):
            self._own_party = True
            if not low.startswith("you have invited"):
                # someone follows us: we lead now, whoever we followed before (bug hunt 11-29: after following
                # Revolution's loop, Miserable led a Go to with Revolution in tow, but its 30-min memory still named
                # Revolution leader — "Not inviting Revolution — they lead" from both sides, split ~50 min)
                self._followed, self._followed_t = None, 0
        if re.match(r"^you are no longer in a party|^you have left the party|^you leave the party|"
                    r"^your party has been disbanded|^\w+ is no longer following you|^you are no longer following", low):
            self._party_broke_at = time.time()
            ld = getattr(self, "_following", None)
            if ld and not self.leading():
                # following, and the party broke: if the leader just stepped through a portal, go after them
                self._portal_watch = {"leader": ld, "t": time.time(), "room": st.room,
                                      "word": getattr(self, "_leader_went", None)}
        ml = re.match(r"^([A-Z][a-z]+) (?:just )?left (?:to the \w+|(?:up|down)wards)", t)
        if ml and getattr(self, "_following", None) and ml.group(1).lower() == self._following.lower():
            # the leader walked out a plain exit and we didn't go with them (held, resting): not a portal — Omni
            # 12-28 00:47, Tank held by silvery manacles saw Miserable walk ne out of Dhelvanen's room, took the room's
            # only command ('ask Dhelvanen ready') for the way they went and teleported back to the dark plane alone
            self._leader_walked = time.time()
        mw = re.match(r"^([A-Z][a-z]+) (?:steps|walks|jumps|dives|climbs|disappears|vanishes|leaps) (?:in|into|through) "
                      r"(?:the |a |an )?(.+?)[.!]?$", t)
        if mw and getattr(self, "_following", None) and mw.group(1).lower() == self._following.lower():
            self._leader_went = (mw.group(2).lower(), time.time())
            pw = getattr(self, "_portal_watch", None)
            if pw and pw["leader"].lower() == mw.group(1).lower():
                pw["word"] = self._leader_went
        if re.match(r"^you are now following|^you are no longer in a party|^you are not in a party|"
                      r"^you have left the party|^you leave the party|^your party has been disbanded|"
                      r"^you are no longer following", low):
            self._own_party = False
            mf = re.match(r"^you are now following (\w+)", low)
            self._following = mf.group(1).capitalize() if mf else None
            if mf:
                self._followed, self._leader_gone_since, self._left_behind = self._following, 0, None
                self._followed_t = time.time()
                # joining means they invited us from this room: they're here, whether or not a look has shown them
                # (report 01-02: on a board where Enter doesn't redraw the room, 30 s after joining Mayhem in the same
                #  room it said "haven't been in this room" and sent '@comeback' to the leader standing next to it)
                mm = dict(getattr(self.st, "member_moves", None) or {})
                mm[self._following.lower()] = (time.time(), "in")
                self.st.member_moves = mm
                if self.b.walking:
                    # joined someone's party: they lead now — our own Go to / loop stops (Buddy ran off on a
                    # Go to after joining Revolution's party), and Rego has nothing of ours to pick back up
                    self.b.stop(f"Joined {self._following}'s party — stopping my own walk to follow them")
                    self.b.resume = None
            if not mf:
                if self._sent_wait:
                    # the @ok is still owed (hunt 12-06 rbox_live: Revolution's '@wait (confused)', then the fear split
                    # the party - 'You are not in a party' wiped it, no @ok ever went, Miserable sat to the 2-min lapse)
                    self._ok_owed = (getattr(self, "_wait_to", None) or self.leader(), time.time())
                self._sent_wait = False
        self._leader_lines(t, now)
        md = re.match(r"^([A-Z][a-z]+) drops to the ground!", t)
        if md and md.group(1).lower() != self.me() and any(n.lower() == md.group(1).lower() for n in st.party):
            self.b.member_downed(md.group(1))
        if md and cfg.aid_party and md.group(1).lower() != self.me() and \
                any(n.lower() == md.group(1).lower() for n in st.party) and \
                now - getattr(self, "_aided", {}).get(md.group(1).lower(), 0) > 20:
            # bleeding out: 'aid' stops the bleeding — the heal can come after
            self._aided = {**getattr(self, "_aided", {}), md.group(1).lower(): now}
            self.b.log(f"{md.group(1)} dropped — aiding")
            self.send(f"aid {md.group(1)}")
        talk = bool(CHAT_LINE_RE.match(t))     # "Bob gossips: you are poisoned lol" isn't your poison
        mc = CURE_ON_RE.match(t)
        if mc and mc.group(1).lower() not in ("you", "yourself", self.me()):
            # (hunt 12-20 messages_cures: "You cast cure poison on Hog!" matched poison's 'cured' line and cleared OUR
            #  poison — a cure on someone else says nothing about us)
            talk = True
        for name, (on, off) in (() if talk else STATUS_RES.items()):
            if off.search(t):
                if self.ailments.pop(name, None):
                    self.care.report_mine(name, False)
            elif on.search(t):
                if name == "stunned":
                    self.ailments[name] = now        # stunned again: the clock starts over
                    # (01-01, Dan: 'You are stunned by electrical shock!' in the shard creatures — nobody was told, the
                    #  leader walked off, the party broke; @comeback, re-invite, stunned again, left again)
                    self.care.report_mine(name, True)
                else:
                    # (once a bout: report_mine remembers. Not 'if new here' — a Messages rule on the same line runs
                    #  first and marks it, so the shipped 'blind' rule kept '@blind' from ever going out. Hunt 12-06)
                    self.care.report_mine(name, True)
                    self.ailments.setdefault(name, now)
        self.care.feed_line(t)
        # bless start / wear-off messages: the line right after "You cast ..." is the start
        # message candidate; it's only kept once two casts in a row agree on it.
        lc = self._last_cast_buff
        if lc and now - lc[1] < 3:
            if re.match(r"^you cast\b", low):
                self._last_cast_buff = (lc[0], now, True)
            elif len(lc) > 2 and t and not CAST_NOISE_RE.search(t) and not OTHER_OUTPUT_RE.search(t) and len(t) < 120:
                b = next((x for x in cfg.buffs or [] if x.get("cast") == lc[0]), None)
                theirs = any((x.get("on_msg") or "").strip() == t for x in cfg.buffs or [] if x.get("cast") != lc[0])
                room = (getattr(st.view, "name", "") or "").strip().lower() if st.view else ""
                plausible = re.search(r"\byou", low) and low.strip() != room and not NOT_BLESS_RE.search(t)
                if b is not None and not (b.get("on_msg") or "").strip() and not theirs and plausible:
                    if b.get("_on_candidate") == t:
                        b["on_msg"] = t
                        b["on_msg_learned"] = True
                        b.pop("_on_candidate", None)
                        self.b.log(f"Learned how '{b.get('name') or lc[0]}' starts: \"{t}\"")
                    else:
                        b["_on_candidate"] = t
                self._last_cast_buff = None
        for b in cfg.buffs or []:
            key = b.get("cast", "")
            on = (b.get("on_msg") or "").strip().lower()
            off = (b.get("off_msg") or "").strip().lower()
            if on and on in low:
                self._bless_active[key] = now
                self.b._buff_off.pop(key, None)
            if off and off in low:
                self._bless_active.pop(key, None)
        if WEAR_OFF_RE.search(t) and not CAST_NOISE_RE.search(t) and not DAMAGE_RE.search(t) and \
                not NOT_BLESS_RE.search(t) and not talk:
            self._learn_off(t)
        gx = getattr(self, "_off_guess", None)
        if gx and now - gx[2] < 3 and re.match(r"^You gain [\d,]+ experience", t):
            # (hunt 12-20 messages_cures: Tommy 12-11 learned "The spirit gasps loudly, sighs, and disappears." as way
            #  of the tiger's wear-off — a monster's death line, the kill's experience right after it)
            b_, line_ = gx[0], gx[1]
            if b_.get("off_msg") == line_ and b_.get("off_msg_learned"):
                b_["off_msg"] = ""
                b_.pop("off_msg_learned", None)
                self.b.log(f"'{b_.get('name') or b_.get('cast')}': \"{line_}\" was a death line, not its wear-off — forgotten")
            self._off_guess = None
        mo = re.match(r"^(\w+) picks up (?:an? |the |some )?(.+?)\.?$", t)
        if mo and mo.group(1) in (st.party or {}) and not coin_kind_(mo.group(2)):
            # 0.8.200 (Dan): a member picked up what was too heavy for us — an Auto-stash item goes in our stash
            want = {k[1] for k in getattr(self.b, "_grab_asked", {})}
            got = mo.group(2).strip().lower()
            if got in want and any(w in got for w in self.stash_flagged_names()):
                d = self.held_for_me.setdefault(mo.group(1), {})
                d[mo.group(2).strip().lower()] = d.get(mo.group(2).strip().lower(), 0) + 1
        mp_ = re.match(r"^You (?:picked up|took) (?:an? |the |some |\d+ )?(.+?)\.?$", t, re.I)
        if mp_ and not coin_kind_(mp_.group(1)):
            self.looted.add(mp_.group(1).strip().lower())
        rs = getattr(self.b, "_restash", None)
        mr_ = PICKUP_RE.match(t) if rs else None
        if mr_ and time.time() - rs["t"] < 20 and mr_.group(2).strip().lower() == rs["name"]:
            # the stash room's loose coins (automation: 'lying in plain sight'): hide just what came up
            self.b._restash = None
            if int(mr_.group(1)) > 0:
                self.send(cfg.stash_hide_cmd.format(qty=mr_.group(1), item=mr_.group(2).strip()))
                if int(mr_.group(1)) < rs.get("qty", 0):
                    self.b._cool.pop(f"restash_{rs['room']}_{coin_kind_(rs['name'])}", None)   # the rest: next look
            return
        if PICKUP_RE.match(t) and cfg.share_cash and st.party:
            m = PICKUP_RE.match(t)
            # ('You picked up 0 gold crown' — too heavy — isn't a pickup: no 'share 0 gold crown'. Hunt 12-20 loot)
            if int(m.group(1)) > 0 and any(c in m.group(2).lower()
                                           for c in ("copper", "silver", "gold", "platinum", "runic")):
                self.send(cfg.share_cmd.replace("{qty}", m.group(1)).replace("{item}", m.group(2)))
        m = BASH_RE.match(t)
        if m and cfg.help_bash and st.party and m.group(1) in st.party and m.group(1).lower() != self.me():
            d = norm_dir(m.group(2)) or {"above": "U", "below": "D"}.get(m.group(2).lower())
            if d and self.b.ready("helpbash", 2):
                self.send(cfg.bash_cmd.replace("{dir}", DIR_WORDS[d]))
        # Sneak by (Dan, 2026-12-04): "You notice Miserable sneak into the room" — a party member's sneak broke here,
        # so the monsters may have seen them too: the party clears the room (unless it's too stacked). Sneaking IN
        # only — "You notice Miserable sneaking out to the southwest" is just a member leaving (2026-12-04 trace)
        mn = re.match(r"^You notice (\w+) (?:sneak|sneaks|sneaking) in(?:to)?\b", t) or \
            re.match(r"^(\w+) sneaks into the room\b", t)
        if mn and st.party and mn.group(1).lower() != self.me() and \
                any(n.lower() == mn.group(1).lower() for n in st.party):
            self.b._sneak_broke = (st.room, mn.group(1), now)
        # attack what the leader attacks
        ld = self.leader()
        if ld and t.startswith(ld + " ") and st.view:
            # (longest name first: "small gibbering horror" contains "gibbering horror" — 12-20)
            for shown, _rec in sorted(st.view.monsters, key=lambda mr: -len(mr[0] or "")):
                if shown.lower() in low:
                    self._leader_target = (shown, now)
                    break
        # someone attacks a party member / you
        m = PVP_ON_RE.match(t)
        if m and re.match(r"^\w+\s+casts\b", t) and not DAMAGE_RE.search(t):
            m = None                         # a heal / bless on them (Buddy, 2026-10-31: went for Revolution over a heal)
        if m and st.view:
            att, vic = m.group(1), m.group(2)
            players = {p.split()[0].strip(".,") for p in st.view.players}
            if att in players and att not in st.party:
                if vic.lower() == "you" or "you" in low.split():
                    if cfg.pvp_auto_fight and not cfg.hangup_on_pvp:
                        self.start_pvp(att, "attacked you")
                elif vic in st.party and (cfg.defend_party_pvp or not cfg.hangup_on_pvp):
                    self.start_pvp(att, f"attacked {vic}")
        m = DEAD_RE.match(t)
        if m and self.pvp_target and m.group(1).lower() == self.pvp_target.lower():
            self.b.log(f"PvP: {self.pvp_target} is down")
            self.stop_pvp()
        if re.match(r"^you cast .+ (?:at|on) |^you attempt to cast ", low.strip()):
            # (Paradigm says "You cast turn undead ON fierce zombie" — 'at' alone held melee the whole wait)
            if self._cast_unresolved:
                self._cast_unresolved = 0.0      # the cast's round went off (hit or fizzle): melee may take over now
                self._cast_round_at = now
            elif st.in_combat and now - getattr(self, "_cast_round_at", 0) > 2.5 and self._repeating(low):
                # the game cast our attack spell again by itself, a new round: that's a cast too. 'Max casts 2' =
                # two rounds of it, then melee (Grimor, 2026-12-03) — not two times we typed it, which only a
                # re-send could reach (turn undead casts twice a round: one count a round, not a line)
                self._casts_this_fight += 1
                self._cast_round_at = now
        if "*combat off*" in low:
            ac = getattr(self.b, "_attack_cmd", None)
            sent_at = ac[1] if isinstance(ac, tuple) and len(ac) > 1 else 0
            # any command of ours that stops combat counts, not only the attack: a mid-fight bless / prev / heal
            # (Grimor 12-03: 'turn skeleton', 'bles', *Combat Off* → the count started over and turn went out
            # again after Max casts) or one you typed
            sent_at = max(sent_at, float(getattr(self.b, "_last_spell_at", 0) or 0),
                          float(getattr(self.b.s, "_user_sent_at", 0) or 0))
            if not (self._casts_this_fight and now - sent_at < 2.5 and getattr(self.b, "_kill_at", 0) < sent_at):
                # (not the *Combat Off* our own switch to melee / new cast just caused — the fight goes on, and
                #  'Max casts' with it: Grimor 12-02, Max casts 1 cast again every time it switched to melee)
                self._casts_this_fight = 0
            self._cast_unresolved = 0.0
            if cfg.par_after_round and st.party:
                self.b._cool["par"] = 0

    def _learn_off(self, line):
        """A wear-off line arrives: tie it to the one active bless that has no wear-off text yet
        and has been up for at least half its duration."""
        from .spells import spell_duration
        now = time.time()
        low = line.lower()

        def names(b):
            sp = self.b.spell_for_cast(b.get("cast", "")) if b.get("cast") else None
            out = {(b.get("name") or "").strip().lower()}
            if isinstance(sp, dict):
                out.add((sp.get("Name") or sp.get("name") or "").strip().lower())
            return {n for n in out if len(n) > 3}
        if any((b.get("off_msg") or "").strip().lower() == low.strip() for b in self.cfg.buffs or []):
            return                          # already another bless's wear-off ("The effects of magic armour…")
        owner = self._msg_rule_for_end(low)
        if owner is not None:
            # the Messages file says whose line this is: that bless's, if it's one of yours (blur's "Your image is
            # no longer blurred"); a line of something else (poison, confusion…) never goes on a bless
            on_ = self._norm_msg(owner.get("start"))
            mine = [b for b in self.cfg.buffs or [] if self._norm_msg(owner.get("name")) in
                    {self._norm_msg(n) for n in names(b)} or (on_ and self._norm_msg(b.get("on_msg")) == on_)]
            if len(mine) != 1:
                return
            named = mine
        else:
            # "The mana flux dissipates rapidly." belongs to Mana flux, never to whichever other bless is up
            named = [b for b in self.cfg.buffs or [] if any(n in low for n in names(b))]
        cands = []
        for b in named or self.cfg.buffs or []:
            if (b.get("off_msg") or "").strip():
                continue
            if named:
                cands.append(b)
                continue
            key = b.get("cast", "")
            cast_at = self.b._buff_cast.get(key, 0)
            sp = self.b.bless_spell(key) if key else None
            dur = spell_duration(sp, self.b.bless_level()) or 0
            if cast_at and dur and now - cast_at >= dur * 0.5:
                cands.append(b)
        if len(cands) == 1:
            b = cands[0]
            if not named:
                v = self.st.view
                nouns = {(n or "").split()[-1].lower() for n, _r in (getattr(v, "monsters", None) or []) if (n or "").split()}
                nouns |= {(getattr(self.b, "_cast_target", None) or "").split()[-1:][0].lower()} \
                    if (getattr(self.b, "_cast_target", None) or "").split() else set()
                if any(len(w) > 2 and re.search(rf"\b{re.escape(w)}\b", low) for w in nouns):
                    return                          # a monster in the room is doing it ("The spirit … disappears.")
            b["off_msg"] = line
            b["off_msg_learned"] = True
            self._off_guess = (b, line, now) if not named else None
            self.b._buff_off[b.get("cast", "")] = True
            self._bless_active.pop(b.get("cast", ""), None)
            self.b.log(f"Learned how '{b.get('name') or b.get('cast')}' wears off: \"{line}\"")

    def _fix_item_bless(self):
        lc = self._last_cast_buff
        if not lc or time.time() - lc[1] > 5:
            return
        b = next((x for x in self.cfg.buffs or [] if x.get("cast") == lc[0]), None)
        cast = (b or {}).get("cast", "")
        if not b or not cast.lower().startswith("use ") or (b.get("equip_cmd") or "").strip():
            return
        word = cast.split(None, 1)[1].lower()
        from .gamestate import parse_item_list, wielded
        item = next((re.sub(r"\s*\([^)]*\)\s*$", "", n).strip() for _q, n in parse_item_list(self.st.carrying or "")
                     if word in n.lower()), None)
        if not item:
            return
        was = wielded(self.st.carrying or "")
        b["equip_cmd"] = f"eq {item}"
        self.cfg.save()
        self.b.log(f"'{cast}' needs the {item} in hand — equipping it for that bless from now on")
        self.send(f"eq {item}")
        self.send(cast)
        if was:
            self.send(f"eq {was}")

    @staticmethod
    def _norm_msg(x) -> str:
        return re.sub(r"[!.\s]+$", "", (x or "").strip().lower())

    def _msg_rules(self):
        return [r for r in (getattr(getattr(self.b.s, "msgrules", None), "rules", None) or [])
                if r.get("end") and "{" not in (r.get("start") or "")]

    def _msg_rule_for_end(self, line):
        n = self._norm_msg(line)
        return next((r for r in self._msg_rules() if self._norm_msg(r["end"]) == n), None)

    def _drop_bad_learned(self) -> int:
        """Start / wear-off lines MudPilot learned itself that are party or movement lines ("You are no longer following
        Evolution.") are forgotten so the real ones get learned. Lines you typed yourself are never touched."""
        n = 0
        for b in self.cfg.buffs or []:
            for k in ("on_msg", "off_msg"):
                if b.get(k + "_learned") and NOT_BLESS_RE.search(b.get(k) or ""):
                    what = "start" if k == "on_msg" else "wear-off"
                    self.b.log(f"'{b.get('name') or b.get('cast')}': forgetting the {what} line \"{b[k]}\""
                               " - that's not a bless line")
                    b[k] = ""
                    b.pop(k + "_learned", None)
                    n += 1
            if NOT_BLESS_RE.search(b.get("_on_candidate") or ""):
                b.pop("_on_candidate", None)
        return n

    def fix_bless_messages(self) -> int:
        """Each bless's 'it ended' line from the Messages file (MegaMUD's — bundled): mageshield's is "Your
        mageshield shimmers and fades", not "The effects of the poison wear off" a guess picked up (Dan,
        2026-10-28: so a bless that drops is noticed at once, and poison ending doesn't recast mageshield).
        Lines you typed yourself are kept. Returns how many it fixed."""
        fixed = self._drop_bad_learned()
        rules = self._msg_rules()
        if not rules:
            return fixed
        for b in self.cfg.buffs or []:
            sp = self.b.spell_for_cast(b.get("cast", "")) if b.get("cast") else None
            names = {self._norm_msg(b.get("name")), self._norm_msg((sp or {}).get("Name") if isinstance(sp, dict) else "")}
            names.discard("")
            on = self._norm_msg(b.get("on_msg"))
            # the spell's own entry first; its start line only when no other spell shares it ("You feel
            # protected" is mageshield's and ethereal shield's)
            r = next((r for r in rules if self._norm_msg(r["name"]) in names), None)
            if r is None and on:
                same = [x for x in rules if self._norm_msg(x["start"]) == on]
                r = same[0] if len({self._norm_msg(x["end"]) for x in same}) == 1 else None
            if not r:
                continue
            start = (r.get("start") or "").strip()
            if start and "{" not in start and on and b.get("on_msg_learned") and on != self._norm_msg(start) \
                    and self._norm_msg(r["name"]) in names:
                # the start line too: a learned guess can be wrong (Revolution, 2026-10-30: nity's was "Dark
                # Corridor" — the effects list never showed it, so it recast every 15 s)
                self.b.log(f"'{b.get('name') or b.get('cast')}' starts with \"{start}\" (Messages file)"
                           + (f" — was \"{b.get('on_msg')}\"" if on else ""))
                b["on_msg"], b["on_msg_learned"] = start, True
                b.pop("_on_candidate", None)
                fixed += 1
            end = r["end"].strip()
            cur = (b.get("off_msg") or "").strip()
            if cur and not b.get("off_msg_learned"):
                continue                                # yours: leave it
            if self._norm_msg(cur) != self._norm_msg(end):
                b["off_msg"], b["off_msg_learned"] = end, True
                fixed += 1
                self.b.log(f"'{b.get('name') or b.get('cast')}' ends with \"{end}\" (Messages file)"
                           + (f" — was \"{cur}\"" if cur else ""))
        if fixed:
            self.cfg.save_quietly(self.b.log)
        return fixed

    def stat_block_tick(self):
        """A second after the 'st' listing ends, mark blesses it didn't list as worn off."""
        sb = getattr(self, "_stat_block", None)
        if not sb or time.time() - sb["t"] < 1.5:
            return
        self._stat_block = None
        if sb.get("lines") or sb["seen"]:
            self._stat_lists_effects = True          # this board's 'st' does list what's on you
        if sb.get("effects") and getattr(self, "_stat_lists_effects", False):
            # pMUD: the effects list is the truth — a blind / held / stunned / confused we picked up from a
            # message but that isn't listed any more is over (we missed the 'wears off' line)
            text = " ".join(sb.get("lines") or [])
            mr = getattr(self.b.s, "msgrules", None)
            # 0.8.227.2 (Dan: PvP Miserable stopped walking): 'st' lists a weakness as "You feel weak and
            # powerless! (33s)", never the word 'held' — that cleared the hold, and the walk counted each "too
            # heavy to move" against the exit, went round it and stopped. A rule whose own start line is listed stays.
            listed = {cond for cond, c in (getattr(mr, "conditions", {}) or {}).items()
                      if c.get("start") and c["start"] in text.lower()}
            for name in ("blind", "held", "stunned", "confused"):
                if name in listed:
                    continue
                since = self.ailments.get(name)
                if since and sb["t"] - since > 3 and not STATUS_RES[name][0].search(text) and name not in text:
                    self.ailments.pop(name, None)
                    self.care.report_mine(name, False)
                    self.b.log(f"Not {name} any more (your stat effects don't list it)")
            for cond in list(getattr(mr, "conditions", {}) or {}):
                c = mr.conditions[cond]
                word = cond.replace("_", " ")
                if cond in listed:
                    continue
                if sb["t"] - c.get("since", sb["t"]) > 3 and cond in ("blind", "held", "confused") and word not in text:
                    mr._clear(cond, "not in your stat effects")
        if not sb["seen"] and not self._bless_active:
            return                                   # a board whose 'st' doesn't list effects at all
        if not sb["seen"] and not getattr(self, "_stat_lists_effects", False):
            # stock MajorMUD's 'st' never lists effects: an empty list there says nothing about blesses — going
            # by it recast every bless after every 'st', every ~15 s (0.8.201, bug hunt: stock bless recast loop)
            return
        for b in self.cfg.buffs or []:
            on = (b.get("on_msg") or "").strip().lower().rstrip("!. ")
            key = b.get("cast", "")
            if on and key in self._bless_active and on not in sb["seen"] and not str(b.get("ability") or "").strip():
                if self._bless_active[key] >= sb["t"]:
                    # (pve_live hunt, 2026-12-06: Miserable PVE ~13 a day) it went up after this 'st' was read —
                    # "You are blurred!" came between the listing and this check: not missing, just newer
                    continue
                self._bless_active.pop(key, None)
                self.b._buff_off[key] = True
                self.b.log(f"'{b.get('name') or key}' isn't in your effects list — recasting")

    def _sync_bless(self, msg, left):
        """A bless is up with `left` seconds to go: recast it when it's down to the margin, not before."""
        from .spells import spell_duration
        cfg, now = self.cfg, time.time()
        for b in cfg.buffs or []:
            on = (b.get("on_msg") or "").strip().lower()
            if not on or on.rstrip("!. ") != msg.rstrip("!. "):
                continue
            margin = self.b.bless_margin(b)               # (AC / DR blesses: 5% of their duration, at least)
            key = b.get("cast", "")
            if getattr(self.b, "_st_stale", None) and self.b._st_stale(key):
                continue                                  # cast after this 'st' went out: it's the old one's time left
            every = int(b.get("every") or 0)
            if every:
                last = now - every + max(0, left - margin)
            else:
                sp = self.b.bless_spell(key)
                dur = self.b.learned_duration(b) or spell_duration(sp, self.b.bless_level())
                last = now - (dur - left) if dur else now - 300 + max(0, left - margin)
            self.b._buff_cast[key] = last
            self.b._buff_off.pop(key, None)
            self._bless_active[key] = now - max(0, (spell_duration(self.b.bless_spell(key),
                                                                    self.b.bless_level()) or left) - left)

    def note_cast_buff(self, key):
        self._last_cast_buff = (key, time.time())
        self._bless_active.pop(key, None)

    def bless_state(self, b) -> str:
        """'active 3m left', 'wore off' or ''."""
        from .spells import spell_duration
        key = b.get("cast", "")
        if self.b._buff_off.get(key):
            return "wore off"
        since = self._bless_active.get(key) or self.b._buff_cast.get(key, 0)
        if not since:
            return ""
        sp = self.b.bless_spell(key) if key else None
        dur = self.b.learned_duration(b) or spell_duration(sp, self.b.bless_level())
        if not dur:
            return "active" if key in self._bless_active else ""
        left = int(dur - (time.time() - since))
        if left <= 0:
            return "should have worn off"
        return f"active, {left // 60}m {left % 60:02d}s left" if left >= 60 else f"active, {left}s left"

    # ------------------------------------------------------------ cures / spells-tab extras
    def _is_spell(self, cmd) -> bool:
        w = (cmd or "").split()
        if not w:
            return False
        first = w[1] if w[0].lower() in ("cast", "c") and len(w) > 1 else w[0]
        return bool(self.b.s.spellbook.find(first))

    def cure_tick(self) -> bool:
        cfg, st = self.cfg, self.st
        if not self.ailments:
            return self.care.tick()
        order = (("held", cfg.freedom_cmd, False), ("poison", cfg.cure_poison_cmd, cfg.ignore_poison),
                 ("blind", cfg.cure_blind_cmd, cfg.ignore_blindness), ("disease", cfg.cure_disease_cmd, False))
        for name, cmd, ignore in order:
            if name == "held" and name in self.ailments and self.st.party and self.care.healing_first():
                continue                        # (yourself too: the party heals / rests first, freedom after)
            if name in self.ailments and cmd and not ignore and self._is_spell(cmd) and not self.b.slot_free():
                return False                    # this round's spell is gone — cure next round
            if name in self.ailments and cmd and not ignore and self.b.ready("cure_" + name, 4):
                # three tries per bout, then take it as gone (a missed 'cured' line cast the cure every 4 s for
                # good; party cures already stop at 3) — another sting starts a new bout (0.8.201, bug hunt)
                tries = self.__dict__.setdefault("_cure_tries", {})
                since = self.ailments[name]
                bout, n = tries.get(name, (None, 0))
                n = n if bout == since else 0
                if n >= 3:
                    self.ailments.pop(name, None)
                    tries.pop(name, None)
                    self._cure_gave_up = {**getattr(self, "_cure_gave_up", {}), name: time.time()}   # (care: 'par' P)
                    self.care.report_mine(name, False)
                    self.b.log(f"Cured {name}? No 'cured' line after 3 tries — going on as if it's gone")
                    continue
                tries[name] = (since, n + 1)
                self.b.status = f"Curing {name}"
                self.b.log(self.b.status)
                self.send(cmd)
                return True
        return self.care.tick()

    def stunned(self) -> bool:
        """Stunned: nothing you type does anything until it wears off (30 s at most, in case we miss the
        'no longer stunned' line)."""
        t = self.ailments.get("stunned")
        if t and time.time() - t > 30:
            self.ailments.pop("stunned", None)
            self.care.report_mine("stunned", False)
            return False
        return bool(t)

    def blocked_by_ailment(self) -> bool:
        """Blind or confused (and not ignoring it): don't start fights or walk blind."""
        cfg = self.cfg
        if "blind" in self.ailments and not cfg.ignore_blindness and cfg.cure_blind_cmd:
            return True
        if "confused" in self.ailments and not cfg.ignore_confusion:
            return time.time() - self.ailments["confused"] < 60
        return False

    def before_rest(self, low_hp, medi):
        cfg = self.cfg
        if low_hp and cfg.hp_regen_cmd and not getattr(cfg, "smart_rest", False):   # smart resting casts it itself
            self.send(cfg.hp_regen_cmd)
        if (medi or not low_hp) and cfg.ma_regen_cmd:
            self.send(cfg.ma_regen_cmd)
        self.need_hold("meditating" if medi else "resting")

    def holding_rest(self) -> bool:
        """A rest/meditate hold is out (need_hold'd and not released yet)."""
        return bool({"resting", "meditating"} & self.__dict__.get("_hold_reasons", set()))

    def after_rest(self):
        self.release_hold("meditating")
        self.release_hold("resting")

    # MegaMUD party protocol: a follower telepaths the leader "@wait" when it needs the party to stop,
    # and "@ok" once nothing is holding it any more (rest/meditate, blind, held…).
    WAIT_AGAIN = 60          # still holding: say @wait again this often (the leader lets a silent one go)

    def need_hold(self, why, label=None):
        """'@wait (confused)': always with the reason — parked by a bare @wait, nobody knows why or for how long
        (Dan, 2026-11-02). Still needed a minute on, it's said again, so a leader that let it go (or was told
        @ok by hand) stops again; a stuck one just lapses."""
        cfg, st = self.cfg, self.st
        reasons = self.__dict__.setdefault("_hold_reasons", set())
        reasons.add(why)
        labels = self.__dict__.setdefault("_hold_labels", {})
        labels[why] = label or why
        again = self._sent_wait and time.time() - getattr(self, "_wait_sent_at", 0) > self.WAIT_AGAIN
        if st.party and not self.leading() and (not self._sent_wait or again) and \
                (cfg.party_wait_msg or "").strip() and not self.b.waiting_off():
            ld = self.leader()
            if ld:
                why_txt = ", ".join(labels.get(r, r) for r in sorted(reasons))
                self.send(f"/{ld} {cfg.party_wait_msg.strip()} ({why_txt})")
                self._sent_wait = True
                self._wait_sent_at = time.time()
                self._wait_to = ld
                self._ok_owed = None
                self.b.log(f"Told {ld} to wait ({why_txt})" + (" — still" if again else ""))

    def release_hold(self, why):
        reasons = self.__dict__.setdefault("_hold_reasons", set())
        reasons.discard(why)
        self.__dict__.setdefault("_hold_labels", {}).pop(why, None)
        now_ = time.time()
        if (self._sent_wait or self._owed_ok()) and not reasons and any(now_ - float((self.ailments or {}).get(k) or 0) < 60
                                                   for k in ("held", "knocked")):
            # (0.8.224.2, review: the live condition, a minute at most — the reported set outlived a reconnect or a
            #  death and no @ok ever went out again)
            return                               # (0.8.224, real logs — 83 times: still flat on our back, the leader
                                                 #  walked off on our @ok and the party broke; the next tick tries again)
        owed = self._owed_ok()
        if (self._sent_wait or owed) and not reasons:
            # whoever we told @wait hears the @ok — even with the party broken for the moment (a telepath gets there
            # anyway): Revolution's confusion wore off while the fear had split the party, nothing was said, and
            # Miserable sat 2 min on the @wait (Dan, 2026-11-10: "that shoulda came before I even scooped him back up")
            ld = getattr(self, "_wait_to", None) or owed or self.leader()
            if ld and (self.cfg.party_resume_msg or "").strip():
                self.send(f"/{ld} {self.cfg.party_resume_msg}")
                self.b.log(f"Told {ld} @ok — ready to go")
            self._sent_wait = False
            # out of the party, a MudPilot leader turns a non-member's @ok away: say it again once we're back in
            self._ok_owed = None if self.st.party else ((ld, time.time()) if ld else None)

    OK_OWED_SECS = 300

    def _owed_ok(self):
        """Whom we still owe an @ok after the party broke on a '@wait' (5 min at most), else None."""
        o = getattr(self, "_ok_owed", None)
        if not o or time.time() - o[1] > self.OK_OWED_SECS:
            self._ok_owed = None
            return None
        return o[0]

    def full_tick(self) -> bool:
        cfg, st = self.cfg, self.st
        # told the leader @wait but we're up and not resting any more (rest switched off, moved…)?
        # send @ok so a MegaMUD leader isn't left waiting forever
        if self._sent_wait and not st.resting and not st.in_combat and \
                time.time() - getattr(self, "_wait_sent_at", 0) > 20 and not getattr(self.b, "_rest_begun", False):
            self.after_rest()
        # told the leader @wait, and we're back where we wanted to be — but still sitting, because the leader sat down
        # too (party sync: resting together). Say @ok now: the leader was resting because of our @wait and we were
        # resting because of theirs — both at ~100% for most of a minute until a timeout broke it (Dan, 2026-10-28)
        if self._sent_wait and st.resting and not st.in_combat and \
                time.time() - getattr(self, "_wait_sent_at", 0) > self.WAIT_AGAIN:
            for r in [r for r in ("meditating", "resting") if r in self.__dict__.get("_hold_reasons", ())][:1]:
                self.need_hold(r, self.__dict__.get("_hold_labels", {}).get(r))
        if self._sent_wait and st.resting and not st.in_combat and st.max_hp and \
                st.hp_pct() >= int(cfg.rest_until_hp or 100) - 2 and \
                (not st.max_ma or st.ma_pct() >= int(cfg.rest_until_ma or 100) - 2):
            self.release_hold("resting")
            self.release_hold("meditating")
        # blind / confused: we can't keep up — hold the party until it clears; cleared → @ok straight away, in a party
        # right now or not (the fear that confuses you often splits the party too)
        if st.party and not self.leading() and self.blocked_by_ailment():
            self.need_hold("ailment", "blind" if "blind" in self.ailments and not self.cfg.ignore_blindness
                           else "confused")
        elif "ailment" in self.__dict__.get("_hold_reasons", ()) and not self.blocked_by_ailment():
            self.release_hold("ailment")
        elif st.party and not self._sent_wait and not self.__dict__.get("_hold_reasons") and self._owed_ok():
            self.release_hold("ailment")         # back in the party: the @ok it turned away while we were out
        if not st.max_hp or st.in_combat:
            return False
        full_hp = st.hp >= st.max_hp
        full_ma = bool(st.max_ma) and st.ma >= st.max_ma
        sent = False
        if full_hp and not self._was_full_hp and cfg.hp_full_cmd:
            self.send(cfg.hp_full_cmd)
            sent = True
        if full_ma and not self._was_full_ma and cfg.ma_full_cmd:
            self.send(cfg.ma_full_cmd)
            sent = True
        self._was_full_hp, self._was_full_ma = full_hp, full_ma
        return sent

    def may_cast_attack(self) -> bool:
        n = int(self.cfg.max_off_casts or 0)
        return not n or self._casts_this_fight < n

    def _repeating(self, low: str) -> bool:
        """This cast line is the attack spell we last sent (the game repeating it), not a bless / heal of ours."""
        ac = getattr(self.b, "_attack_cmd", None)
        if not ac or not ac[0]:
            return False
        try:
            sp = self.b._cmd_spell(ac[0], ac[0].split())
        except Exception:
            sp = None
        name = ((sp or {}).get("Name") or "").strip().lower()
        return bool(name) and re.match(rf"^you (?:cast|attempt to cast) {re.escape(name)}\b", low.strip()) is not None

    def counted_cast(self):
        self._casts_this_fight += 1
        self._cast_unresolved = time.time()

    def last_cast_pending(self, secs: float) -> bool:
        """The last cast 'Max casts' allows has gone out but its round hasn't shown yet (no "You cast … at" /
        "You attempt to cast" line), for at most `secs`. Sending the attack now replaces the spell before it fires —
        Grimor (12-02, Max casts 1): 'harm kobold thief', then 'a kobold thief' straight after, never a cast."""
        n = int(self.cfg.max_off_casts or 0)
        t = self._cast_unresolved
        return bool(n and t and self._casts_this_fight >= n and time.time() - t < secs)

    # ------------------------------------------------------------ party
    def party_bless_tick(self) -> bool:
        from .spells import default_recast
        cfg, st = self.cfg, self.st
        if not cfg.party_blesses or not st.party or st.in_combat:
            return False
        now = time.time()
        # (report 12-13: a mana floor for party blesses — blank/0 = the same as your own blesses')
        floor = int(getattr(cfg, "party_bless_min_mana_pct", 0) or getattr(cfg, "bless_min_mana_pct", 25) or 0)
        held = None
        for pb in cfg.party_blesses:
            cast = (pb.get("cast") or "").strip()
            if not cast or not pb.get("enabled", True):
                continue
            own = pb.get("min_mana_pct")                 # (this slot's own Min MA % wins — Dan, 12-15)
            fl_ = int(own or 0) if own is not None else floor
            if st.max_ma and fl_ and st.ma_pct() < fl_:
                held = fl_ if held is None else min(held, fl_)
                continue
            secs = int(pb.get("secs") or 0)
            if not secs:
                sp = self.b.bless_spell(cast)
                secs = (default_recast(sp, self.b.bless_level(), cfg.bless_margin_secs) or 300)
            if "{name}" not in cast and not cast.lower().startswith(("use ", "#", "@", "/", ".")):
                # a spell cast on 'you or a player' with no target only ever blessed yourself — Grimor's party
                # bless 'dfav' never reached the leader (report 12-13). Party-wide spells ('gpro') cast once.
                sp = self.b.spell_for_cast(cast)
                if sp and int(sp.get("Targets") or 0) in (2, 3):
                    cast = cast + " {name}"
            targets = [n for n in st.party if n.lower() != self.me()] if "{name}" in cast else [None]
            for who in targets:
                k = (cast, who)
                if now - self._pblessed.get(k, 0) >= secs and self.b.slot_free() and self.b.ready("pbless", 3):
                    self._pblessed[k] = now
                    cmd = cast.replace("{name}", who) if who else cast
                    self.b.status = f"Party bless: {cmd}"
                    self.send(cmd)
                    return True
        if held is not None:
            self.b.status = f"Party bless: holding — mana below {held}%"
        return False

    def wait_for_party(self) -> bool:
        """Leading: hold the walk while a member is below the wait %, for at most party_wait_mins."""
        cfg, st = self.cfg, self.st
        if not st.party or not self.leading() or not cfg.party_wait_pct or self.b.waiting_off():
            self._wait_since = 0.0
            self.waiting_on = []
            return False
        now = time.time()
        fresh = max(20.0, 4 * float(cfg.party_check_secs or 5))
        members = {n: i for n, i in st.party.items() if n.lower() != self.me()}
        stale = [n for n, i in members.items() if now - i.get("t", 0) > fresh or i.get("guess")]
        if stale and float(cfg.party_check_secs or 0) > 0:
            # don't walk on an old 'par' (it can lapse on a long walk): ask, and hold a few seconds for it
            if not getattr(self, "_stale_since", 0):
                self._stale_since = now
                self.b._cool["par"] = 0
            if now - self._stale_since < 6:
                self.b.status = "Checking the party before moving on"
                return True
        else:
            self._stale_since = 0
        was = set(getattr(self, "waiting_on", []) or [])
        hp_until = max(int(cfg.party_wait_pct or 0), int(cfg.party_wait_until_pct or 0))
        ma_at, ma_until = int(cfg.party_wait_ma_pct or 0), int(cfg.party_wait_ma_until or 0)
        try:
            sync = {k.lower(): v for k, v in self.b.s.partysync.info().items()}
        except Exception:
            sync = {}
        low = []
        for n, i in members.items():
            if now - i.get("t", 0) >= 60:
                continue
            hp, ma = i.get("hp", 100), i.get("ma", 100)
            # start waiting below the line; once waiting, keep at it until they're well back up
            if hp < cfg.party_wait_pct or (n in was and hp < hp_until):
                low.append(n)
            elif ma_at and (ma < ma_at or (n in was and ma < max(ma_at, ma_until))) and \
                    (sync.get(n.lower()) or {}).get("rma", 1) != 0:
                # (a member whose own 'Rest below MA' is 0 — Buddy, a melee Paladin — doesn't need mana to walk:
                #  their MudPilot rests it if it wants to. 0.8.208, Dan)
                low.append(n)
        # already waited the full time for these: leave them out until they're back over the line, then a new wait
        # can start (0.8.201, bug hunt: after a timeout it logged "Waiting for …" every tick and never waited again)
        out = getattr(self, "_waited_out", set()) & set(low)
        self._waited_out = out
        low = [n for n in low if n not in out]
        self.waiting_on = low
        if not low:
            self._wait_since = 0.0
            return False
        if not self._wait_since:
            self._wait_since = now
        if set(low) - was:
            # say so (Dan, 2026-10-30: Revolution sat ~3 min on a Go to for Buddy's mana — "logs show nothing")
            why = ", ".join(f"{n} (HP {members[n].get('hp', 100)}%, MA {members[n].get('ma', 100)}%)" for n in low)
            self.b.log(f"Waiting for {why} to rest up — up to {cfg.party_wait_mins:g} min "
                       f"(Settings → Party: wait below {cfg.party_wait_pct}% HP / {ma_at}% mana)")
        if now - self._wait_since > float(cfg.party_wait_mins or 0) * 60:
            if low and self.b.ready("party_wait_done", 60):
                self.b.log(f"Done waiting for {', '.join(low)} ({cfg.party_wait_mins:g} min) — walking on")
            self._waited_out = out | set(low)
            self._wait_since = 0.0
            self.waiting_on = []
            return False
        self.b.status = f"Waiting for {', '.join(low)} to rest up"
        return True

    def leader_target(self, mobs):
        """Reorder mobs: the leader's target first (if seen recently), reverse order if asked."""
        cfg = self.cfg
        if cfg.attack_reverse and self.st.party:
            mobs = list(reversed(mobs))
        if getattr(cfg, "target_biggest", True) and len(mobs) > 1:
            # the biggest threat first (Dan, 2026-10-30: in the prismatic dragon's arena MudPilot killed every
            # serpent before the dragon) — by MME exp, the room's order between equals
            mobs = sorted(mobs, key=lambda m: -float((m[1] or {}).get("exp") or 0))
        rk = self.target_rank
        if len(mobs) > 1:
            mobs = sorted(mobs, key=rk)
        # pMUD's target priority: two bots can split a room (one takes the first monster, one the second)
        pr = (getattr(cfg, "target_priority", "first") or "first").lower()
        if len(mobs) > 1 and pr != "first":
            i = {"second": 1, "third": 2}.get(pr, len(mobs) - 1 if pr == "last" else 0)
            i = min(i, len(mobs) - 1)
            mobs = [mobs[i]] + mobs[:i] + mobs[i + 1:]
        lt = self._leader_target
        if cfg.attack_leaders_target and lt and time.time() - lt[1] < 20:
            first = [m for m in mobs if m[0] == lt[0]]
            # (Dan, 12-20: the leader went for a gibbering horror a moment before the small ones crawled out; its
            #  target then beat 'small ones first' for 20 s and the room filled up. The leader's target only picks
            #  between monsters of the same standing — never over one that goes first / spawns no more)
            # (a leader on a 'Last' monster — the storm giant king — is still followed: focus fire)
            if first and (rk(first[0]) <= rk(mobs[0]) or not (rk(mobs[0])[0] == 0 or rk(first[0])[0] == 1.5)):
                mobs = first + [m for m in mobs if m[0] != lt[0]]
        return mobs

    def target_rank(self, m):
        """Sort key for who to hit first: your per-monster order (Game Data → Monsters) — non-hostile bosses like
        the storm giant king last, so the small ones are cleared first (Dan, 2026-11-24) — then monsters that split
        into more when killed after the ones that don't (stitched zombies → torso and waist → legs, arms, head: a
        player's report, 12-13), and among those the smallest first (Dan, 12-20: small gibbering horror, then
        gibbering horror, then the large one — each one killed adds two)."""
        from .gamerules import eff
        from .splitters import is_splitter
        cfg = self.cfg
        rec = m[1] if isinstance(m, tuple) and len(m) > 1 else None
        nm = ((rec or {}).get("name") or (m[0] if isinstance(m, tuple) and isinstance(m[0], str) else
                                          (m if isinstance(m, str) else "")) or "").lower()
        o = (eff(cfg, "monster_order") or {}).get(nm)
        if o in ("first", "last"):
            return ({"first": 0, "last": 2}[o], 0.0)
        if is_splitter(cfg, nm):
            if rec is None:
                try:
                    rec = self.b.s.world.identify_monster(nm)
                except Exception:
                    rec = None
            return (1.5, float((rec or {}).get("exp") or 0))
        return (1, 0.0)

    def party_limits(self, mobs) -> list:
        cfg, st = self.cfg, self.st
        if not st.party:
            return mobs
        if cfg.party_max_mob_exp:
            mobs = [m for m in mobs if not m[1] or m[1].get("exp", 0) <= cfg.party_max_mob_exp]
        return mobs

    def max_mobs(self) -> int:
        cfg = self.cfg
        return cfg.party_max_mobs if (self.st.party and cfg.party_max_mobs) else cfg.max_mobs

    def rank_tick(self) -> bool:
        """Keep your party rank where the Party tab says (Front / Mid / Back)."""
        cfg, st = self.cfg, self.st
        want = (cfg.party_rank or "").lower()
        if not want or not st.party or st.in_combat or self.leading():
            return False                  # the party leader can't change rank
        me = next((info for n, info in st.party.items() if n.lower() == self.me()), None)
        if not me:
            return False
        have = (me.get("rank") or "").lower()
        if have.startswith(want):
            self._rank_tries = 0
            return False
        if getattr(self, "_rank_tries", 0) >= 3:
            return False                  # the game won't let us (3 tries) — don't spam it
        if not self.b.ready("rank", 30):
            return False
        self._rank_tries = getattr(self, "_rank_tries", 0) + 1
        self.b.log(f"Party rank: {have or '?'} → {want}")
        self.send(cfg.rank_cmd.replace("{rank}", want))
        self.b._cool["par"] = time.time() - float(cfg.party_check_secs or 5) + 2
        return True

    def on_flee(self):
        if self.cfg.say_panic and self.st.party and self.leading():
            self.say_party("@panic")

    # ------------------------------------------------------------ cash + stash
    COIN_ORDER = ["copper farthing", "silver noble", "gold crown", "platinum piece", "runic coin"]

    def want_coin(self, kind, level) -> bool:
        r = (self.cfg.cash_rules or {}).get(kind, {})
        if not r.get("get", True):
            return False
        skip = int(r.get("skip_at") or 0)
        return not (skip and level >= skip)

    def make_room_for(self, kind, qty=None, gone=None, keep_too=()) -> list:
        """Heavy and about to pick up a better coin? Drop the cheaper ones you carry first.
        0.8.201, bug hunt: only as many as the pile needs (coins all weigh the same), cheapest first, never a stash
        coin, and only when what's dropped is worth less than what's picked up — it dropped all 300 gold crowns
        (30,000 copper) for 1 platinum piece (10,000).
        gone: {coin: count} already dropped this look (hunt 12-20 loot) — not counted as carried again, and what this
        call drops is added to it. keep_too: coins never dropped this time (ones lying here that the look picks up)."""
        from .gamestate import COIN_VALUE
        cfg, st = self.cfg, self.st
        if not cfg.drop_small_coins or not st.enc or st.enc[3] < cfg.drop_coins_enc:
            return []
        gone_ = gone if gone is not None else {}
        have = lambda k: max(0, int(st.coins.get(k, 0) or 0) - int(gone_.get(k, 0) or 0))
        rank = self.COIN_ORDER.index(kind) if kind in self.COIN_ORDER else 0
        need = int(qty) if qty else sum(have(k) for k in self.COIN_ORDER[:rank])
        keep = set(cfg.stash_coins or []) | set(keep_too or ())
        out, dropped, lost, took = [], 0, 0, {}
        for lower in self.COIN_ORDER[:rank]:
            if lower in keep or dropped >= need:
                continue
            n = min(have(lower), need - dropped)
            if n > 0:
                out.append(cfg.drop_cmd.format(qty=n, item=self._coin_word(lower, n)))
                dropped += n
                lost += n * COIN_VALUE.get(lower, 0)
                took[lower] = n
        if qty and lost >= int(qty) * COIN_VALUE.get(kind, 0):
            return []
        if gone is not None:
            for k, n in took.items():
                gone[k] = gone.get(k, 0) + n
        return out

    @staticmethod
    def _coin_word(kind, n):
        return kind + ("s" if n != 1 else "")

    def drop_unwanted(self) -> bool:
        cfg, st = self.cfg, self.st
        from .gamerules import eff
        if (eff(cfg, "item_rules") or getattr(cfg, "drop_default_junk", False)) and not st.in_combat:
            # Item rules: 'drop' items go as soon as they're in your pack (never anything worn)
            # (perf, 2026-11-29: the pack was re-parsed on every tick out of combat — kept until it changes)
            pk = (st.carrying, self.b.s.world)
            memo = getattr(self, "_pack_memo", None)
            if memo is None or memo[0] != pk:
                from .gamestate import parse_item_list, worn_list
                items = []
                for q, n in parse_item_list(st.carrying or ""):
                    nm = re.sub(r"\s*\([^)]*\)\s*$", "", n)
                    items.append((q, nm, nm.lower(), self.b.s.world.not_droppable(nm)))
                memo = self._pack_memo = (pk, {n.lower() for n, _s in worn_list(st.carrying)}, items)
            worn = memo[1]
            self.b._seen_worn = (getattr(self.b, "_seen_worn", None) or set()) | worn   # (junk never drops these)
            try:
                errand = self.b.errands.wanted()     # (an errand picks it up: dropping it again loops — economy hunt)
            except Exception:
                errand = set()
            tries_ = getattr(self, "_drop_tries", None)
            if tries_:
                here_ = {x[2] for x in memo[2]}
                for k_ in [k_ for k_ in tries_ if k_ not in here_]:
                    tries_.pop(k_, None)            # it went: the next one starts counting from scratch
            for q, nm, low, not_droppable in memo[2]:
                rule = self.b.item_rule(nm)
                if rule.get("drop") and low not in worn and low not in errand \
                        and not not_droppable \
                        and self.b.ready("dropitem_" + nm, 30):
                    keep = int(rule.get("keep") or 0)
                    if q > keep:
                        # (log review 12-12: 'dropping silver bracelet' 81 times, every 30 s for 42 min — the drop
                        #  didn't take and the pack was never read again. Re-read it on the 2nd try; after the 3rd,
                        #  leave that item alone for 30 minutes and say why)
                        tries = self.__dict__.setdefault("_drop_tries", {})
                        n_, t0 = tries.get(low, (0, time.time()))
                        if n_ >= 3:
                            if time.time() - t0 < 1800:
                                continue
                            n_, t0 = 0, time.time()
                        tries[low] = (n_ + 1, t0)
                        if n_ + 1 == 3:
                            self.b.log(f"Item rules: {nm} still in the pack after 3 drops — leaving it for 30 min "
                                       f"(can't be dropped here?)")
                        else:
                            self.b.log(f"Item rules: dropping {nm}")
                        self.send(cfg.drop_cmd.format(qty=q - keep, item=nm))
                        if n_ + 1 >= 2:
                            self.send("i")             # see whether it went
                        return True
        if not cfg.drop_unwanted_coins:
            return False
        lvl = st.level or cfg.char_level or 0
        if 0 < time.time() - float(getattr(self.b, "_coin_cmd_at", 0) or 0) < 8 \
                and float(getattr(self.b, "_coin_cmd_at", 0) or 0) > float(getattr(st, "coins_at", 0) or 0):
            # (Grimor, 12-10: "tried to drop more silver coins than holding" — 'drop 3 silver nobles' was still on its
            #  way when this read the 7 just picked up and sent 'drop 7'. A coin get/drop not answered yet: wait for it)
            return False
        for k, n in list(st.coins.items()):
            if n > 0 and not self.want_coin(k, lvl) and self.b.ready("dropcoin_" + k, 20):
                self.send(cfg.drop_cmd.format(qty=n, item=self._coin_word(k, n)))
                return True
        return False

    @staticmethod
    def loop_key(mp) -> str:
        import os
        return (os.path.basename(mp.filename) if getattr(mp, "filename", None) else mp.title).lower()

    def stash_room(self, loop=None):
        """The stash for this loop (set per loop in the Paths tab), else the Loot tab's default one."""
        loop = loop or getattr(self.b, "_lap_path", None)
        txt = ""
        if loop is not None:
            txt = (self.cfg.loop_stash or {}).get(self.loop_key(loop), "")
        if loop is None:
            ll = self.leader_stash()
            if ll:
                return ll                          # following: the leader's stash room (it told us, partysync)
        room = room_text(txt or self.cfg.stash_room or "")
        if room is None:
            room = self.loop_start_stash(loop)
        return room

    def leader_stash(self):
        """Following a MudPilot leader that told us its loop's stash room ('@mpsync loop'): that room."""
        if not getattr(self.cfg, "use_leader_stash", True):
            return None
        ll = getattr(getattr(self.b.s, "partysync", None), "leader_loop", None)
        lead = self.leader()
        if not ll or not lead or ll.get("by", "").lower() != lead.lower():
            return None
        return ll.get("stash")

    def loop_start_stash(self, loop=None):
        """(12-07 report) no stash room anywhere: the loop's first room is its stash, if you tick it (Loot tab).
        Coins only there (Dan: 'only stash coins selected to be stashed when in use')."""
        loop = loop or getattr(self.b, "_lap_path", None)
        if loop is None or not getattr(self.cfg, "stash_loop_start", False) or not getattr(loop, "is_loop", False):
            return None
        if room_text((self.cfg.loop_stash or {}).get(self.loop_key(loop), "") or self.cfg.stash_room or ""):
            return None
        first = next((stp.room for stp in (getattr(loop, "steps", None) or []) if stp.room), None)
        return tuple(first) if first else None

    def stash_rooms(self) -> set:
        """Every stash room set: this loop's, the default, every loop's, and the party stash a member told us."""
        cfg = self.cfg
        out = {self.stash_room(), room_text(cfg.stash_room or ""), room_text(cfg.party_stash_room or "")}
        out |= {room_text(t) for t in (cfg.loop_stash or {}).values()}
        out.discard(None)
        return out

    def party_stash_here(self, room) -> bool:
        """The party stash a member told us, and not one of ours too: what lies there is theirs."""
        cfg = self.cfg
        ours = {self.stash_room(), room_text(cfg.stash_room or "")} | \
            {room_text(t) for t in (cfg.loop_stash or {}).values()}
        return bool(room) and room == room_text(cfg.party_stash_room or "") and room not in ours

    def in_any_stash(self, room) -> bool:
        """0.8.201, bug hunt: loot's 'never pick the stash back up' only knew this loop's stash room — after a loop
        rotation the other loop's stash, and the party stash a member hides its things in, were searched and looted
        (then stashed again, over and over)."""
        return bool(room) and room in self.stash_rooms()

    def stash_flagged_names(self) -> list:
        """Items ticked Auto-stash in Game Data → Items ('runed stone cudgel: get, stash' in the item rules)."""
        from .gamerules import eff
        out = []
        for ln in eff(self.cfg, "item_rules"):
            if ":" in ln:
                k, spec = ln.split(":", 1)
                if "stash" in [x.strip().lower() for x in re.split(r"[,;]", spec)] and k.strip():
                    out.append(k.strip().lower())
        return out

    def collect_names(self) -> list:
        """Items set to Auto-get in Game Data → Items."""
        from .gamerules import eff
        out = []
        for ln in eff(self.cfg, "item_rules"):
            if ":" in ln:
                k, spec = ln.split(":", 1)
                if "get" in [x.strip().lower() for x in re.split(r"[,;]", spec)] and k.strip():
                    out.append(k.strip().lower())
        return out

    def item_by_name(self, text):
        """(item name, "") for '@collect cudgel' — MME's item list, exact first, then a unique part of a name. (None,
        why) when several match. Not in MME at all: taken as typed (a board's own item)."""
        low = re.sub(r"\s+", " ", (text or "").strip().lower())
        if not low:
            return None, "which item?"
        names = sorted({(g.get("name") or "").strip() for g in (getattr(self.b.s.world, "gear", {}) or {}).values()}
                       - {""})
        exact = [n for n in names if n.lower() == low]
        if exact:
            return exact[0], ""
        part = [n for n in names if low in n.lower()]
        if len(part) == 1:
            return part[0], ""
        if part:
            return None, f"which one? {', '.join(part[:5])}" + (f" +{len(part) - 5} more" if len(part) > 5 else "")
        return text.strip(), ""

    def set_item_flag(self, name, stash, on=True):
        """The same item rule Game Data → Items' Auto-get / Auto-stash buttons write. stash=False: auto-get on/off;
        stash=True: auto-get + stash on, or just the stash off (it's still picked up)."""
        cfg = self.cfg
        low = name.lower()
        parts = []
        for ln in cfg.item_rules or []:
            if ":" in ln and ln.split(":", 1)[0].strip().lower() == low:
                parts = [p.strip() for p in re.split(r"[,;]", ln.split(":", 1)[1]) if p.strip()]
        drop = {"stash", "never"} if stash or on else {"get", "stash", "never"}
        ps = [p for p in parts if p.lower() not in drop and not (not stash and not on and p.lower().startswith("max"))]
        if on:
            if not any(p.lower() == "get" for p in ps):
                ps.insert(0, "get")
            if stash:
                ps.append("stash")
            cfg.auto_loot = True
        cfg.item_rules = [ln for ln in (cfg.item_rules or []) if not (":" in ln and ln.split(":", 1)[0].strip().lower()
                                                                       == low)] + ([f"{name}: {', '.join(ps)}"] if ps else [])
        cfg.save()

    def to_stash(self, flagged_only=False, coins_only=False, member=False) -> list:
        """[(qty, name)] you carry that belong in the stash. flagged_only: just the Auto-stash items (a member's
        stash room, set with '@stash': no ears — Dan, 2026-11-15; coins of the kinds ticked to stash since 12-25, member=True)."""
        cfg, st = self.cfg, self.st
        out = []
        # (Dan 12-25: a member at the leader's stash room hides its coins too — only the kinds ticked to stash. A member
        #  never stashed coins and walked round at 100% weight with 10,924 gold crowns)
        for k in ([] if flagged_only and not member else cfg.stash_coins or []):
            n = st.coins.get(k, 0)
            if n > 0:
                out.append((n, self._coin_word(k, n)))
        # Dan, 2026-11-15: auto-get and auto-stash are two different things. Only items ticked Auto-stash (and the
        # Loot tab's "Stash these items") are stashed — the sellables, so we don't walk round heavy. Everything else
        # you auto-get (rares) stays in the pack for good. ("Also stash everything the Get button picks up" is gone.)
        if coins_only:
            return out                            # the loop's start as a stash: just the coins ticked to stash
        wanted = self.stash_flagged_names()
        if not flagged_only:
            wanted += [w.lower() for w in (cfg.stash_items or []) if w.strip()]
        if wanted:
            got = {}
            for qty, name in parse_carry(st.carrying):
                if "(" in name or coin_kind_(name):
                    continue                      # worn/wielded gear and coins are handled elsewhere
                if any(w in name.lower() for w in wanted):
                    got[name] = got.get(name, 0) + qty      # the pack can list the same item many times over
            out += [(q, n) for n, q in got.items()]
        return out

    def is_stash_item(self, name) -> bool:
        """Something that belongs in the stash: never picked back up off the stash room's floor."""
        low = (name or "").lower()
        return any(w in low for w in self.stash_flagged_names() + [w.lower() for w in (self.cfg.stash_items or [])
                                                                    if w.strip()])

    def stash_value(self) -> int:
        from .gamestate import COIN_VALUE
        return sum(self.st.coins.get(k, 0) * COIN_VALUE.get(k, 0) for k in self.cfg.stash_coins or [])

    def stash_tick(self) -> bool:
        """Standing in the stash room with things to stash: drop (and hide) them."""
        st, cfg = self.st, self.cfg
        cl = getattr(self.b, "cleanup", None)
        if cl is not None and (cl.busy() or cl.holding()):
            return False                         # moving the stash to the gang house / cleanup's close: carry it
        room = self.stash_room()
        mine = bool(room) and st.room == room
        if not mine and st.room and getattr(self.b, "_lap_path", None) is None and self.leader() is not None:
            # following: no lap of our own, so no loop's stash — but walking through one of our loops' stash rooms
            # behind the leader stashes too (0.8.208, Dan 2026-11-19: Miserable following Revolution round Stonecaps
            # never stashed in 14/6534 once Revolution led)
            mine = st.room in {room_text(t) for t in (cfg.loop_stash or {}).values()} - {None}
        member = not mine and bool(st.room) and st.room == room_text(cfg.party_stash_room)
        if not (mine or member):
            self._stashed_visit = False          # left the room: the next visit may stash again
            return False
        if getattr(self, "_stashed_visit", False):
            # once a visit (Dan, 2026-11-18: following Revolution, he searched the stash room, picked up the 10,800
            # gold to use his coin bag on it — and it was hidden again behind him, six bag uses in)
            return False
        if time.time() - getattr(self.b.s, "_user_sent_at", 0) < 60:
            return False                         # you're doing something here by hand
        if (mine or member) and not self.b.walking and self.leader() is None:   # (a follower moves with its leader)
            # only while looping / walking (Dan, 2026-11-16: he walked to the stash room to collect the cash and
            # use his coin bag on it — 3 a day — and it hid the cash again first, wasting a use). Standing here by
            # hand also holds it for 3 minutes after, so a quick Rego doesn't hide it straight back either.
            self._stash_manual_at = time.time()
            return False
        if time.time() - getattr(self, "_stash_manual_at", 0) < 180:
            return False
        if not (mine or member) or st.in_combat or not self.b.ready("stash", 6):
            return False
        if mine and self._party_stash():
            return True
        items = self.to_stash(flagged_only=member, member=member, coins_only=mine and bool(self.loop_start_stash())
                              and st.room == self.loop_start_stash())
        if not items:
            if self.looted and not member and self.b.ready("stash_inv", 30):
                self.send("i")                   # picked things up since the last 'i' — recount first
                return True
            return False
        self.b.status = "Stashing"
        for qty, name in items:
            # MajorMUD hides straight from your pack ("hide 56 gold crowns"); dropping first leaves
            # nothing to hide ("You don't have gold crowns to hide!")
            hide = cfg.stash_hide and (cfg.stash_hide_cmd or "").strip()
            cmd = cfg.stash_hide_cmd if hide else cfg.stash_cmd
            if coin_kind_(name):
                self.send(cmd.format(qty=qty, item=name))
                continue
            for _ in range(min(qty, 30)):            # items one at a time, as before (14 cudgels = 14 hides)
                self.send(cmd.replace("{qty} ", "").format(qty=1, item=name))
        self.b.log("Stashed " + ", ".join(f"{q} {n}" for q, n in items))
        if mine:
            try:
                self.b.cleanup.note_hidden(tuple(st.room), items)   # the tally the cleanup run picks up from
            except Exception:
                pass
        self._stashed_visit = True
        for _q, n in items:
            self.looted.discard(n.lower())
        self.send("i")                       # recount what you carry
        return True

    def _party_stash(self) -> bool:
        """In the stash room: members standing here hide what they picked up for us ('/Revolution @do hide runed
        stone cudgel'). Dan, 2026-11-15: a mage's cudgels went to the druid and never reached the stash."""
        here = {p.split()[0].strip(".,").lower() for p in ((self.st.view.players if self.st.view else []) or [])
                if p.split()}
        for who, items in list(self.held_for_me.items()):
            if who.lower() not in here or not items:
                continue
            cmds = [f"hide {name}" for name, n in items.items() for _ in range(min(n, 10))]
            self.send(f"/{who} @do " + "^M".join(cmds))
            self.b.log(f"Asked {who} to hide what they picked up for me: "
                       + ", ".join(f"{n} {name}" for name, n in items.items()))
            del self.held_for_me[who]
            return True
        return False

    def stash_at_lap_end(self, loop) -> bool:
        """End of a lap: if the loop doesn't pass the stash room and you're carrying enough, go stash."""
        cfg = self.cfg
        cl = getattr(self.b, "cleanup", None)
        if cl is not None and (cl.busy() or cl.holding()):
            return False
        room = self.stash_room(loop)
        if not cfg.stash_each_lap or not room or not self.to_stash():
            return False
        if any(s.room == room for s in loop.steps):
            return False                     # the loop goes there anyway; stash_tick handles it
        here = self.st.room
        far = int(cfg.stash_max_steps or 0)
        if here and far:
            rt = self.b.s.world.route(here, room, level=self.st.level or None)
            if rt is None or len(rt) > far:
                if getattr(self, "_stash_far_said", None) != (self.loop_key(loop), room):
                    self._stash_far_said = (self.loop_key(loop), room)
                    self.b.log(f"Stash room {room[0]}/{room[1]} is {'out of reach' if rt is None else f'{len(rt)} steps'} "
                               f"from this loop (limit {far}) — not stashing. Set one for this loop: Paths → More.")
                return False
        has_items = any(not coin_kind_(n) for _q, n in self.to_stash())
        if self.stash_value() < int(cfg.stash_min_copper or 0) and not has_items:
            return False
        if self.b.goto(room, then=loop):
            self.b.log(f"Lap done — taking the stash to {room[0]}/{room[1]}")
            return True
        return False

    # ------------------------------------------------------------ PvP
    def is_friend(self, name) -> bool:
        """Someone we never fight: in the party (now, or in the last half hour — parties reshuffle when someone
        reconnects), our leader, a MudPilot partner, on the PvP friends list or allowed to remote-control us."""
        low = (name or "").lower()
        cfg, st = self.cfg, self.st
        seen = self.__dict__.setdefault("_party_seen", {})
        now = time.time()
        for n in (st.party or {}):
            seen[n.lower()] = now
        if now - seen.get(low, 0) < 1800:
            return True
        if low == (self.leader() or "").lower() or low == (getattr(self, "_following", "") or "").lower():
            return True
        try:
            if low in {p.lower() for p in self.b.s.partysync.peers}:
                return True
        except Exception:
            pass
        from . import remoteperms
        friends = {str(x).lower() for x in (cfg.pvp_friends or [])} | {str(x).lower() for x, v in remoteperms.eff(cfg).items() if v}
        try:
            if self.b.s.players.relationship(name) == "Friend":
                return True                  # marked Friend in Game Data → Players: whatever they were before
        except Exception:
            pass
        return low in friends

    PVP_SLOT = "pvp"                     # (old: PvP was a config profile of its own; cleared at start-up)
    PVP_FORCED = {"hangup_on_pvp": False, "pvp_auto_fight": True, "defend_party_pvp": True}

    def set_pvp_mode(self, on, why=""):
        """(Dan, 12-10: "a PvP toggle that turns pvp on, settings should be totally separate as far as combat, curse,
        heals, etc" — then: "the default if pvp settings aren't changed, they should just mirror regular settings")
        PvP keeps only what you changed with PvP on (pvp_overrides); everything else is your usual settings, as they
        are now. On: your usual values kept aside (pvp_base), PvP's own laid over them (fight back, defend the party,
        no PvP hang-up, unless you changed those). Off: whatever you changed becomes PvP's own, your usual values
        come back. Off again at start-up."""
        import copy
        cfg = self.cfg
        on = bool(on)
        if on == bool(cfg.pvp_base):
            cfg.pvp_mode = on
            return
        if on:
            base = cfg._config_values()
            ov = dict(self.PVP_FORCED)
            ov.update(cfg.pvp_overrides or {})
            cfg.pvp_base = base
            for k, v in ov.items():
                if k in base:
                    setattr(cfg, k, copy.deepcopy(v))
            cfg.pvp_mode = True
            own = [k for k in (cfg.pvp_overrides or {}) if k not in self.PVP_FORCED]
            self.b.log(f"PvP on{f' ({why})' if why else ''} — fights back, defends the party, no PvP hang-up"
                       + (f"; PvP's own settings: {', '.join(sorted(own))}" if own else
                          "; every other setting is your usual one (change one in Settings now and it's PvP's own)"))
        else:
            self._pvp_restore()
            self.stop_pvp()
            self.b.log(f"PvP off{f' ({why})' if why else ''} — your usual settings back")
        try:
            cfg.save()
        except Exception:
            pass
        try:
            self.b.s.on_settings_changed()
        except Exception:
            pass

    def _pvp_restore(self):
        """PvP going off: note what's different from your usual settings as PvP's own, put the usual ones back."""
        import copy
        cfg = self.cfg
        base = cfg.pvp_base or {}
        cur = cfg._config_values()
        ov = {}
        for k, v in cur.items():
            if k in base and v != base[k]:
                ov[k] = v
        cfg.pvp_overrides = {k: v for k, v in ov.items() if self.PVP_FORCED.get(k, object()) != v}
        for k, v in base.items():
            setattr(cfg, k, copy.deepcopy(v))
        cfg.pvp_base = {}
        cfg.pvp_mode = False

    def engage_player(self, name):
        """You typed an attack / spell at a player here: PvP goes on by itself, and that's who we fight."""
        st = self.st
        if not name or self.is_friend(name) or any(n.lower() == name.lower() for n in (st.party or {})):
            return
        if not self.cfg.pvp_mode:
            self.set_pvp_mode(True, f"you attacked {name}")
        self.start_pvp(name, "you attacked them")

    def start_pvp(self, name, why=""):
        if self.is_friend(name):
            if self.b.ready(f"pvp_friend_{name.lower()}", 60):
                self.b.log(f"PvP: not fighting {name} — a friend (party / MudPilot partner / remote list)"
                           + (f"; it looked like they {why}" if why else ""))
            return
        if self.pvp_target != name:
            self.b.log(f"PvP: fighting {name}{f' ({why})' if why else ''}")
        self.pvp_target = name
        self.pvp_seen = time.time()
        self._pvp_cast = {}

    def stop_pvp(self):
        self.pvp_target = None
        self._pvp_cast = {}
        self._pvp_curse = {}
        self._pvp_pending = None

    PVP_FAIL_RE = re.compile(r"you attempt to cast [^,!]*,? (?:but|and) fail|you fail to cast|spell fizzles|"
                             r"your spell fails", re.I)

    def _pvp_line(self, low):
        """Did the curse we just cast at the player land? A fizzle, or them resisting, means not."""
        p = getattr(self, "_pvp_pending", None)
        if not p or time.time() - p["t"] > 4:
            return
        if "already cast a spell this round" in low:
            c = self._pvp_curse.get(p["cast"])
            if c:
                c["tries"] = max(0, c["tries"] - 1)       # never went out: not a try
            self._pvp_pending = None
            self.b._cool["pvp_round"] = 0
            return
        if self.PVP_FAIL_RE.search(low) or ((self.pvp_target or "").lower() in low
                                             and re.search(r"\bresists?\b|\bunaffected\b|no effect|shrugs off", low)):
            p["failed"] = True

    def _pvp_curse_secs(self, cast, rounds, rnd) -> float:
        if rounds:
            return rounds * rnd
        try:
            from .spells import spell_duration
            sp = self.b.s.spellbook.find(cast.split()[0])
            d = spell_duration(sp, self.b.bless_level()) if sp else None
        except Exception:
            d = None
        return float(d) if d else 60.0

    def pvp_tick(self) -> bool:
        cfg, st = self.cfg, self.st
        name = self.pvp_target
        if not name:
            return False
        if self.is_friend(name):
            self.b.log(f"PvP: {name} is a friend — not fighting them")
            self.stop_pvp()
            return False
        now = time.time()
        here = st.view and any(p.split()[0].strip(".,").lower() == name.lower() for p in st.view.players)
        if here:
            self.pvp_seen = now
        elif now - self.pvp_seen > 15:
            self.b.log(f"PvP: {name} is gone")
            self.stop_pvp()
            return False
        else:
            return False
        rnd = float(cfg.spell_round_secs or 5)
        if not self.b.ready("pvp_round", rnd):
            # (0.8.201, bug hunt: True here held the heals and cures behind it for the whole fight — a priest never
            # healed itself or the party between PvP rounds. tick() lets those go out, then holds everything else)
            self.pvp_hold = now
            return False
        # ranked curses (Dan, 12-10: "If entangle is #1 and it fails it should fire again the following round, then
        # proceed to #2"): the first one not on them goes out; a fizzle / resist = the same one next round (its
        # tries, 3 by default, then it's skipped for a minute); landed = on for its MME duration (or 'rounds')
        curses = self.__dict__.setdefault("_pvp_curse", {})
        p = getattr(self, "_pvp_pending", None)
        if p and now - p["t"] >= 1.2:
            c = curses.setdefault(p["cast"], {"up": 0.0, "tries": 0, "last": 0.0})
            if p.get("failed"):
                self.b.log(f"PvP: {p['cast']} didn't take on {name} — again")
            else:
                c["up"], c["tries"] = p["t"], 0
                self.b.log(f"PvP: {p['cast']} is on {name}")
            self._pvp_pending = None
        for ps in cfg.pvp_spells or []:
            cast = (ps.get("cast") or "").strip()
            if not cast or not ps.get("enabled", True):
                continue
            c = curses.setdefault(cast, {"up": 0.0, "tries": 0, "last": 0.0})
            if c["up"] and now - c["up"] < self._pvp_curse_secs(cast, float(ps.get("rounds") or 0), rnd):
                continue                                   # on them
            if c["tries"] >= int(ps.get("tries") or 3):
                if now - c["last"] < 60:
                    continue                               # resisted every try: the next one for now
                c["tries"] = 0
            c["up"], c["tries"], c["last"] = 0.0, c["tries"] + 1, now
            self._pvp_pending = {"cast": cast, "t": now}
            self._pvp_cast[cast] = now
            cmd = cfg.pvp_target_cmd.replace("{cast}", cast).replace("{name}", name) if "{name}" not in cast \
                else cast.replace("{name}", name)
            self.b.status = f"PvP: {cmd}" + (f" (try {c['tries']})" if c["tries"] > 1 else "")
            self.send(cmd)
            return True
        # curses up: the PvP settings' attack spell, else melee
        sb = self.b.s.spellbook
        for short in cfg.attack_spells or []:
            sp = sb.find(short) if short else None
            if sp and (not st.max_ma or st.ma >= int(sp.get("ManaCost") or 0)):
                cmd = cfg.cast_cmd.format(short=short, target=name).strip()
                self.b.status = f"PvP: {cmd}"
                self.send(cmd)
                return True
        self.b.status = f"PvP: attacking {name}"
        self.send(cfg.attack_cmd.format(target=name))
        return True

    # ------------------------------------------------------------ auto-roam
    def start_roam(self):
        self.roaming = True
        self.b.log("Auto-roaming")

    def stop_roam(self):
        self.roaming = False

    def roam_tick(self) -> bool:
        cfg, st = self.cfg, self.st
        if not self.roaming or st.in_combat or st.pending or not st.view or st.resting:
            return False
        if not self.b.ready("roam", 1.2):
            return True
        here = st.room
        # special room commands
        if here and here != self._roam_cmd_room:
            self._roam_cmd_room = here
            for sr in cfg.roam_rooms or []:
                m = re.match(r"^\s*(\d+)\s*/\s*(\d+)", sr.get("room") or "")
                if m and (int(m.group(1)), int(m.group(2))) == here and (sr.get("cmd") or "").strip():
                    self.b.send_macro(sr["cmd"])
                    return True
        allowed = {d.upper() for d in cfg.roam_dirs or []}
        exits = [d for d in st.view.exits if d in allowed]
        room = self.b.s.world.room(here) if here else None
        if room:
            opens = {d.upper() for d in cfg.roam_open_dirs or []}
            exits += [d for d, e in room.exits.items() if e.door and d in opens and d not in exits and e.visible]
        if not exits:
            self.b.status = "Auto-roam: no allowed exit here"
            return True
        back = None
        if room and self._roam_from:
            back = next((d for d, e in room.exits.items() if e.to == self._roam_from), None)
        choices = [d for d in exits if d != back] or exits
        d = random.choice(choices)
        self._roam_from = here
        if room and d in room.exits and room.exits[d].door:
            self.send(f"open {DIR_WORDS[d]}")
        self.b.status = f"Auto-roam: {DIR_WORDS[d]}"
        self.send(d.lower())
        return True
