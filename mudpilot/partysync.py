"""Party sync between MudPilots: rest together instead of taking turns.

MegaMUD parties coordinate with @wait/@ok (and MudPilot still does that, so mixed parties work).
Between two MudPilots it goes further: each tells the other — quietly, by telepath — whether it's
resting and how its HP and mana stand. When one sits down, the other uses the time to top up too,
so the next rest isn't needed a minute later. Nothing is sent to anyone who isn't a MudPilot:
each party member gets one "@mpsync hi" per session, and only MudPilots answer it.

Wire format (party members only, hidden by the Conversations '@ / bot' filter):
    @mpsync hi                      → {mpsync ok <version>}
    @mpsync st r=1 h=62 m=40        resting?, HP %, mana % — sent when you sit down / get up, nothing between
    @mpsync lv … / sk …             spells tuned together (see spelltune.py)
    @mpsync lvl 47                  my level — on hi/ok and whenever it changes, so the leader routes on the
                                    party's lowest level (Negative Power Plane is level 40)
    @mpsync me lvl=47 hp=847 ma=408 ac=66 dr=15 dmg=520 cls=Druid   (once per teammate a session)
    @mpsync q 134=13 133=9          quest flags (ability id = value): all of them once per teammate a session, then
                                    each one that changes - their MudPilot logs and alerts "Revolution's quest flag:
                                    DaoLordQuest 12 -> 13" (Dan, 2026-11-09)
    @mpsync toll 500                I couldn't pay a toll (copper): the leader gives me gold when we're together
                                    (0.8.227.6, Dan: PVE Evolution had no cash at the Silvermere gate)
    @mpsync sell runed stone cudgel;broadsword   at the shop on a 'sell when the party's full' trip: sell these,
                                    down to your own 'keep' (0.8.227.7) …
    @mpsync sold                    … done (the leader walks back once everyone's said it)
    @mpsync gate 1/72 <line>        a gate in that room turned me back following you (level, class, alignment,
                                    quest, item): come back for me, take the party round it (cohesion_gates 12-20)
    @mpsync leaving                 a follower sent '@reloop' is leaving the party on purpose: its leader dismisses it
                                    (no fetching it back), as if uninvited (review 2026-11-29)
    @mpsync uninvited               the leader's player uninvited this member on purpose (report 12-21): no
                                    @comeback for that break
    @mpsync disband                 the leader's player disbanded on purpose (0.8.227.7): no @comeback, and no
                                    automatic regrouping for the same 5 minutes the leader holds off for
    @mpsync qwatch 600              the leader did something that may finish a quest step (say / ask / give...):
                                    read 'abil' every 30 s in quiet moments for that long, and tell any change
                                    about me — level, max HP/mana, AC/DR, my best attack spell's damage a round,
                                    class: the leader judges danger by the weakest member and the party's
                                    combined damage (Dan, 2026-10-28)
"""
from __future__ import annotations

import re
import time

from . import __version__

ST_RE = re.compile(r"r=(\d)\s+h=(\d+)\s+m=(\d+)")
LVL_RE = re.compile(r"\blvl[= ](\d+)")
FRESH = 900          # a rest is told when it starts and when it ends — no heartbeat (Dan: too many telepaths)
QWATCH_SECS = 600    # a quest watch: the party checks its flags for 10 minutes after the leader's quest-style command
GIVE_COINS = (("gold crown", "gold", 100), ("platinum piece", "platinum", 10000), ("runic coin", "runic", 1000000))


def give_coins(state, copper: int, name: str) -> tuple:
    """(commands, copper handed over) to give `name` at least `copper` from the coins we carry. Hunt 12-20 (live_pve):
    'give 19961 gold Buddy' got "Syntax: GIVE {amount} {currency} TO {someone}" (the 'to' is needed), and Miserable
    PVE carries 69 gold crowns — the rest of his money is platinum and runics — so the gold never came and Buddy was
    left at the Blackwater ship three times (~8 min at sea each). The smallest coin we carry enough of; else the
    biggest ones first, topped up with the next one up. Coins not read yet: gold, as before."""
    copper = max(int(copper or 0), 1)
    have = {ck: int(n or 0) for ck, n in (getattr(state, "coins", None) or {}).items()}
    if not have:
        g = -(-copper // 100)
        return [f"give {g} gold to {name}"], g * 100
    for ck, word, val in GIVE_COINS:
        n = -(-copper // val)
        if have.get(ck, 0) >= n:
            return [f"give {n} {word} to {name}"], n * val
    take, left = {}, copper
    for ck, word, val in reversed(GIVE_COINS):
        n = min(have.get(ck, 0), left // val)
        if n:
            take[ck], left = n, left - n * val
    for ck, word, val in GIVE_COINS:
        if left > 0 and have.get(ck, 0) - take.get(ck, 0) >= -(-left // val):
            take[ck] = take.get(ck, 0) + -(-left // val)
            left = 0
    if left > 0:
        return [], 0                                  # not enough coins on us (the bank has the rest)
    out = [(f"give {take[ck]} {word} to {name}", take[ck] * val) for ck, word, val in reversed(GIVE_COINS)
           if take.get(ck)]
    return [c for c, _v in out], sum(v for _c, v in out)


def gave_coins(state, cmds):
    """What give_coins' commands take out of our purse (the next 'i' says it for sure)."""
    coins = getattr(state, "coins", None)
    if not isinstance(coins, dict):
        return
    for c in cmds:
        m = re.match(r"^give (\d+) (\w+) to ", c)
        ck = next((k for k, w, _v in GIVE_COINS if m and w == m.group(2)), None)
        if ck and ck in coins:
            coins[ck] = max(0, coins[ck] - int(m.group(1)))




class PartySync:
    def __init__(self, session):
        self.s = session
        self.peers: dict = {}          # name -> {"rest", "hp", "ma", "t"}
        self.asked: set = set()
        self._last_push = 0.0
        self._last_rest = None
        self._told_lvl = None
        for n, rec in (getattr(session.settings, "mpsync_peers", None) or {}).items():
            # their last stats, kept till they send newer: a restarted Buddy judged every lair as if alone — the
            # others had told the old Buddy and never again (Dan, 2026-11-03: 338 rooms round the Dirt Path)
            if isinstance(rec, dict) and (rec.get("me") or rec.get("lvl")):
                p = self.peers.setdefault(rec.get("name") or n, {"rest": 0, "hp": 100, "ma": 100, "t": 0})
                if rec.get("me"):
                    p["me"] = dict(rec["me"])
                if rec.get("lvl"):
                    p["lvl"] = int(rec["lvl"])

    def _my_lvl(self) -> str:
        lv = self.s.state.level
        if lv:
            self._told_lvl = lv
        return f" lvl={lv}" if lv else ""

    def _note_lvl(self, sender, text):
        m = LVL_RE.search(text or "")
        if m:
            p = self.peers.setdefault(sender, {"rest": 0, "hp": 100, "ma": 100, "t": time.time()})
            if p.get("lvl") != int(m.group(1)):
                p["lvl"] = int(m.group(1))
                self.s.log(f"Party sync: {sender} is level {p['lvl']}")
                self._keep(sender, p)
        return bool(m)

    ME_RE = re.compile(r"\b(lvl|hp|ma|ac|dr|dmg|str|pick|traps|rma|cash|free)=(-?\d+)|\b(cls|race)=([A-Za-z-]+)")
    POCKET = 5000        # copper (50 gold): what a follower is topped up to for tolls (Dan, 2026-11-25)

    def _note_me(self, sender, text):
        p = self.peers.setdefault(sender, {"rest": 0, "hp": 100, "ma": 100, "t": time.time()})
        me = {}
        for k, v, wk, word in self.ME_RE.findall(text or ""):
            if wk:
                me[wk] = word
            elif k:
                me[k] = int(v)
        for k_ in ("uid", "rk"):                     # BBS user ID + realm, for '@bringback' (pageback.py)
            mu = re.search(r"\b" + k_ + r"=(\S+)", text or "")
            if mu:
                me[k_] = mu.group(1)[:40]
        km = re.search(r"\bkit=([\d.]*)", text or "")
        if km:
            # the items each walker needs their own of that they carry (the golden idol): routing a party (0.8.190)
            me["kit"] = [int(x) for x in km.group(1).split(".") if x.isdigit()]
        if me:
            if (p.get("me") or {}).get("kit") != me.get("kit") or "kit_t" not in p:
                p["kit_t"] = time.time()             # (0.8.227.6: newer than an '@have' answer → the kit wins)
            if me.get("lvl") and p.get("lvl") != me["lvl"]:
                p["lvl"] = me["lvl"]
            if p.get("me") != me:
                self.s.log(f"Party sync: {sender} — " + ", ".join(f"{k} {v}" for k, v in me.items()))
                p["me"] = me
                self._keep(sender, p)
            p["me"] = me

    def _keep(self, sender, p):
        """Remember a teammate's stats in the profile, so a restart still knows them."""
        d = getattr(self.s.settings, "mpsync_peers", None)
        if not isinstance(d, dict):
            d = {}
        d = {**d, sender.lower(): {"name": sender, "me": p.get("me") or {}, "lvl": p.get("lvl"), "t": time.time()}}
        self.s.settings.mpsync_peers = d
        self._save()

    def my_info(self) -> str:
        """'lvl=47 hp=847 ma=408 ac=66 dr=15 dmg=520 cls=Druid' — what the party leader needs to judge a fight."""
        s, st, cfg = self.s, self.s.state, self.s.settings
        dmg = 0
        try:
            best = 0
            mons = [m for m in (s.world.monster_names or {}).values() if m.get("hp")][:1]
            rows = s.spellbook.evaluate(list(s.spell_candidates()), mons[0], st.level or cfg.char_level or 1,
                                        s.bot.spellcasting(), cfg.spell_dmg_bonus) if mons else []
            for _sp, rated, _eff, _ratio, _c, _src in rows:
                best = max(best, int(rated or 0))
            dmg = best
        except Exception:
            dmg = 0
        cls = (st.char_class or cfg.char_class or "").replace(" ", "-")
        race = (getattr(st, "race", "") or getattr(cfg, "char_race", "") or "").replace(" ", "-")
        bits = [f"lvl={st.level}" if st.level else "", f"hp={st.max_hp}" if st.max_hp else "",
                f"ma={st.max_ma}" if st.max_ma else "", f"ac={st.ac}" if st.ac else "", f"dr={st.dr}" if st.dr else "",
                f"dmg={dmg}" if dmg else "", f"cls={cls}" if cls else "",
                # (12-23: the leader skips Sneak by when a member's race and class both can't sneak — it needs the race)
                f"race={race}" if race else "",
                f"str={st.strength}" if st.strength else "", f"pick={st.picklocks}" if st.picklocks else "",
                f"traps={st.traps}" if getattr(st, "traps", 0) else "",
                # my own 'Rest below MA' line: 0 = mana's a bonus (a melee Paladin) — the leader doesn't wait on it
                # (0.8.208, Dan: the walk sat waiting on Buddy's mana)
                f"rma={int(getattr(cfg, 'rest_below_ma', 0) or 0)}" if st.max_ma else "",
                # cash on me (0.8.227.6, Dan: PVE Evolution had none and couldn't follow through the Silvermere gate's
                # toll — the leader tops a broke follower up before a walk that pays one)
                f"cash={int(st.wealth)}" if getattr(st, "wealth", None) is not None else "",
                # room left in my pack (encumbrance): the leader's 'sell when the party's full' waits till nobody has
                # room for another (0.8.227.7)
                f"free={max(0, int(st.enc[1]) - int(st.enc[0]))}" if getattr(st, "enc", None) else ""]
        try:
            held = s.bot.held_items()
            if held is not None:
                # 'kit=1281': of the items every walker needs their own of (the golden idol), the ones we carry —
                # the leader only takes the idol teleport when every follower has one (0.8.190, Dan); and the items
                # that stop a room spell (a phoenix feather in the lava), so the leader's rooms-that-hurt count
                # knows the whole party is covered (HUNT_1123 #4)
                ks = getattr(s.world, "kit_item_set", None)
                kit = ks() if ks else s.world.carry_item_set()
                bits.append("kit=" + ".".join(str(n) for n in sorted(set(held) & set(kit))))
        except Exception:
            pass
        try:
            bits += s.pageback.my_bits()             # BBS user ID + realm, for '@bringback' (pageback.py)
        except Exception:
            pass
        return " ".join(b for b in bits if b)

    sneakby_from = None                    # the leader that told us it's sneaking by (follower side)
    quest_from = None                      # the leader's quest run, for the tracker panel (follower side)
    _told_sb: dict = {}

    def _loop_line(self) -> str | None:
        """'<stash map/room or -> <loop title>' while we lead a loop, else None."""
        s = self.s
        try:
            if not s.bot.x.leading():
                return None
            lp = getattr(s.bot, "_lap_path", None)
            if lp is None or not getattr(lp, "is_loop", False):
                return None
            room = s.bot.x.stash_room(lp)
        except Exception:
            return None
        where = f"{room[0]}/{room[1]}" if room else "-"
        return f"{where} {(getattr(lp, 'title', '') or '').strip()[:60]}"

    def _tell_loop(self, peers):
        """(Dan, 12-10: "tell the party what loop it's running, and which room is the stash room so everybody uses the
        stash room") the leader's loop and stash room to each MudPilot in the party, once, and again when it changes."""
        line = self._loop_line()
        told = self.__dict__.setdefault("_told_loop", {})
        if not line:
            return
        for n in peers:
            if told.get(n.lower()) != line:
                told[n.lower()] = line
                self.s.send(f"/{n} @mpsync loop {line}", from_bot=True)

    def tell_prep(self, secs: int):
        """Outside a boss's room: the MudPilots in the party top up their blesses too (12-10)."""
        for n in list(self.peers or {}):
            self.s.send(f"/{n} @mpsync prep {int(secs)}", from_bot=True)

    def _note_prep(self, sender, a):
        try:
            lead = self.s.bot.x.leader()
        except Exception:
            lead = None
        if not lead or lead.lower() != sender.lower():
            return
        try:
            secs = max(10, min(300, int(a.split()[1])))
        except (IndexError, ValueError):
            secs = 90
        self.s.bot._prep_bless_until = time.time() + secs
        self.s.log(f"Party: {sender} is getting ready outside a boss's room — topping up blesses")

    def _note_loop(self, sender, a):
        """A leader's '@mpsync loop 13/519 Rugged Shore' — only from the one we follow."""
        from .extras import room_text
        s = self.s
        try:
            lead = s.bot.x.leader()
        except Exception:
            lead = None
        if not lead or lead.lower() != sender.lower():
            return
        parts = a.split(None, 2)
        stash = room_text(parts[1]) if len(parts) > 1 and parts[1] != "-" else None
        title = parts[2].strip() if len(parts) > 2 else ""
        was = getattr(self, "leader_loop", None)
        self.leader_loop = {"by": sender, "title": title, "stash": stash, "t": time.time()}
        if not was or (was.get("title"), was.get("stash")) != (title, stash):
            s.log(f"Party: {sender} is running the loop '{title or '?'}'" +
                  (f" — stashing in {stash[0]}/{stash[1]} with them" if stash else " (no stash room set)"))

    SNEAKBY_SETTLE_SECS = 1.5

    def _tell_sneakby(self, peers):
        """Leading in Sneak by (Dan, 2026-12-04): tell the MudPilot followers, so they don't attack what we're
        sneaking past — only when a sneak breaks ('You notice X sneak…'), they're hit, or the leader fights. Sent
        when it changes, and again to one that restarts. A follower isn't told 'on' (and is told 'off')."""
        s = self.s
        if "_told_sb" not in self.__dict__:
            self._told_sb = {}
        try:
            leading = s.comeback.leading()
        except Exception:
            leading = False
        on = bool(leading and s.settings.sneak_by and s.settings.auto_combat)
        # (Dan, 12-22: cycling the Combat button Fight → Sneak by → Combat off told every follower 'sneakby on' then
        #  'off' in 0.1 s — six tells on top of a fight, and the board said "slow down". Tell once it's held 1.5 s)
        now = time.time()
        want = getattr(self, "_sb_want", None)
        if not want or want[0] != on:
            self._sb_want = want = (on, now)
        if now - want[1] < self.SNEAKBY_SETTLE_SECS:
            return
        for n in peers:
            if self._told_sb.get(n.lower(), False) != on:
                if on or n.lower() in self._told_sb:
                    s.send(f"/{n} @mpsync sneakby {'on' if on else 'off'}", from_bot=True)
                self._told_sb[n.lower()] = on

    def sneakby_leader(self):
        """Following a MudPilot leader that's sneaking by: its name, else None."""
        n = self.sneakby_from
        if not n:
            return None
        x = getattr(self.s.bot, "x", None)
        fl = getattr(x, "_following", None) or (x.leader() if x else None)
        if not fl or fl.lower() != n.lower() or n.lower() not in {m.lower() for m in self.members()}:
            return None
        return n

    def info(self) -> dict:
        """{member: {lvl, hp, ma, ac, dr, dmg, cls}} from party members' MudPilots."""
        party = {n.lower() for n in self.members()}
        return {n: p["me"] for n, p in self.peers.items() if p.get("me") and n.lower() in party}

    def ask_for_cash(self, copper: int, why: str = "tolls") -> bool:
        """I need money (tolls, a training fee…) and party members' MudPilots have it: ask the richest one here to give
        it (Dan 12-25: "toll money should go both ways… this goes for training, for whatever"). True = asked."""
        s = self.s
        if not getattr(s.settings, "party_sync", True) or copper <= 0:
            return False
        if time.time() - getattr(self, "_cash_asked", 0) < 60:
            return False                                 # (asked a minute ago and it didn't come: not again yet)
        here = {n.lower() for n in (getattr(getattr(s.state, "view", None), "players", None) or [])}
        party = {n.lower() for n in self.members()}
        rich = sorted(((int((p.get("me") or {}).get("cash") or 0), n) for n, p in self.peers.items()
                       if n.lower() in party and (not here or n.lower() in here)), reverse=True)
        if not rich or rich[0][0] < copper + self.POCKET // 5:
            return False
        n = rich[0][1]
        self._cash_asked = time.time()
        s.log(f"Party sync: {copper:,} copper short for {why} — asking {n} for gold")
        s.send(f"/{n} @mpsync toll {int(copper)} {'fee' if 'train' in why else 'lead'}", from_bot=True)
        return True

    def tell_toll(self, copper: int):
        """I couldn't pay a toll following the leader: tell their MudPilot (once a minute at most)."""
        x = getattr(self.s.bot, "x", None)
        leader = getattr(x, "_following", None) or getattr(x, "_followed", None)
        if not leader:
            # leading (or on my own in a party): the richest member gives it — Dan 12-25, "both ways"
            self.ask_for_cash(copper, "a toll")
            return
        if leader.lower() not in {n.lower() for n in self.peers}:
            return
        if not self.s.bot.ready("mpsync_toll", 60):
            return
        self.s.log(f"Can't pay the {copper:,}-copper toll — asking {leader} for gold")
        self.s.send(f"/{leader} @mpsync toll {int(copper)}", from_bot=True)

    def tell_gate(self, line: str):
        """Following, a gate the leader went through turned me back (level, class, alignment, quest flag, item, a
        spell — not a toll: tell_toll). The game tells the leader nothing; tell its MudPilot where I am, so it comes
        back for me and takes the party another way (cohesion_gates 12-20). Once a minute at most."""
        x = getattr(self.s.bot, "x", None)
        leader = getattr(x, "_following", None) or getattr(x, "_followed", None)
        room = self.s.state.room
        if not leader or not room or leader.lower() not in {n.lower() for n in self.peers}:
            return
        if not self.s.bot.ready("mpsync_gate", 60):
            return
        why = re.sub(r"[^\w ,.'!-]", "", line or "").strip()[:80]
        self.s.log(f"Turned back following {leader}: '{why}' — telling them")
        self.s.send(f"/{leader} @mpsync gate {room[0]}/{room[1]} {why}", from_bot=True)

    def _note_gate(self, sender, a):
        """'@mpsync gate 1/72 <the game's line>': a member was turned back at a gate in that room. Find which exit we
        took out of it, make it a wall for the party's routing for an hour, note it for the walk (a loop through it
        stops — Bot._party_gate_ahead) and go back for them (cohesion_gates 12-20)."""
        m = re.match(r"(\d+)/(\d+)\s*(.*)$", (a or "").strip())
        b, w, st = self.s.bot, self.s.world, self.s.state
        if not m or not b.x.leading():
            return
        cb = self.s.comeback
        if not (any(n.lower() == sender.lower() for n in (st.party or {})) or cb.was_member(sender)):
            return                                   # (only our own party's members move our walls)
        room, why = (int(m.group(1)), int(m.group(2))), m.group(3).strip()[:80]
        r = w.room(room)
        d = None
        steps = list(getattr(b.path, "steps", None) or [])
        took = [i for i, stp in enumerate(steps) if stp.dir and tuple(stp.room or ()) == room]
        if took:
            d = steps[([i for i in took if i < (b.idx or 0)] or took)[-1]].dir
        if d is None and r is not None:
            hist = list(getattr(st, "history", None) or [])
            nxt = next((hist[i + 1] for i in range(len(hist) - 2, -1, -1) if hist[i] == room), None)
            d = next((dd for dd, e in r.exits.items() if nxt is not None and tuple(e.to) == tuple(nxt)), None)
        ex = r.exits.get(d) if (r is not None and d) else None
        from .worlddb import DIR_WORDS
        where = f"the {DIR_WORDS.get(d, d).lower()} exit of {r.name if r else '?'} ({room[0]}/{room[1]})" if d else f"{room[0]}/{room[1]}"
        if d:
            b.__dict__.setdefault("_party_gates", {})[(room, d)] = {"who": sender, "why": why, "t": time.time()}
        if ex is not None:
            w.refuse_door(ex, mins=60)
        self.s.log(f"Party sync: {sender} was turned back at {where} ('{why}') — the party goes round it")
        try:
            cb.left_behind(sender, f"was turned back at {where}", in_party=True)
        except Exception:
            pass

    def pay_tolls(self, need: int = 0) -> list:
        """Leading: give gold to each MudPilot follower here who's short — one that said it couldn't pay a toll,
        or (need = the tolls on the walk ahead, copper) whose cash is under it. Tops them up to 50 gold or the
        need, whichever is more. Dan, 2026-11-25: PVE Evolution had no money and Miserable walked back and forth
        through the Silvermere gate (paying each way) instead of giving him 50 gold. Returns who got some."""
        s, st = self.s, self.s.state
        if not getattr(s.settings, "party_sync", True):
            return []
        here = {n.lower() for n in (getattr(getattr(st, "view", None), "players", None) or [])}
        party = {n.lower() for n in self.members()}
        mine = st.wealth
        paid = []
        for n, p in self.peers.items():
            if n.lower() not in party or n.lower() not in here:
                continue
            cash = (p.get("me") or {}).get("cash")
            if cash is None and need and p.get("me") is not None:
                # (12-20: a follower that died has no 'Wealth:' read till its next 'i', so its party sync sends no cash
                #  — and it was walked to the Silvermere toll with none. Unknown cash before a toll walk = top it up)
                cash = 0
            asked = p.get("toll_need") is not None and time.time() - p.get("toll_t", 0) < 1800
            want = max(need, int(p.get("toll_need") or 0) if asked else 0)
            if cash is None or not (asked or (want and cash < want)):
                continue
            have = 0 if asked else cash
            gold = -(-(max(self.POCKET, want) - have) // 100)
            if mine is None or mine - gold * 100 < need:
                if s.bot.ready(f"toll_poor_{n.lower()}", 120):
                    s.log(f"Party sync: {n} needs {gold} gold for tolls — not enough cash on me to give it")
                continue
            cmds, given = give_coins(st, gold * 100, n)
            if not cmds:
                if s.bot.ready(f"toll_poor_{n.lower()}", 120):
                    s.log(f"Party sync: {n} needs {gold} gold for tolls — not enough coins on me to give it")
                continue
            for c in cmds:
                s.send(c, from_bot=True)
            gave_coins(st, cmds)
            s.log(f"Party sync: gave {n} {gold} gold for tolls")
            mine -= given
            st.wealth = mine
            p["me"]["cash"] = have + given
            p.pop("toll_need", None)
            paid.append(n)
        return paid

    def free_room(self) -> dict:
        """{member: room left in their pack} from party members' MudPilots (None = not told: an older MudPilot)."""
        party = {n.lower() for n in self.members()}
        return {n: (p.get("me") or {}).get("free") for n, p in self.peers.items() if n.lower() in party}

    def tell_disband(self):
        """Leading, and you typed 'disband': tell the MudPilot followers first that it's meant. Dan, 2026-11-26:
        every time he disbanded Miserable's party to let Revolution lead, Revolution saw "Your party has been
        disbanded", took it for the party breaking and sent @comeback. Sent ahead of the disband, so it lands first.
        A party broken by a portal, a room spell or a trap sends nothing: those still get @comeback."""
        s = self.s
        if not getattr(s.settings, "party_sync", True):
            return
        # (Dan, 12-23 Omni: "if i sys out to go do something solo it wants to bring everybody, even if i disband then
        #  sys out" — the sys goto had already broken the party, so this told nobody and Tommy asked '@comeback' every
        #  minute.) Everyone who was with us lately counts, in the party now or not; never while following someone
        if s.state.party and not s.comeback.leading():
            return
        if (s.my_leader() or "").lower() not in ("", (s.settings.my_name or "").lower()):
            return
        names = s.comeback.recent_members()
        for n in [n for n in self.peers if n.lower() in names]:
            s.send(f"/{n} @mpsync disband", from_bot=True)

    def tell_uninvited(self, frag):
        """Leading, and you uninvited someone ('uninvite grim', or the Party pane's Drop): tell that member's
        MudPilot first that it's meant, so "You are no longer following X" isn't taken for a broken party and
        answered with @comeback (report 12-21). Sent ahead of the uninvite, so it lands first."""
        s, frag = self.s, (frag or "").lower()
        if not frag or not getattr(s.settings, "party_sync", True) or not s.state.party:
            return
        try:
            if not s.comeback.leading():
                return
        except Exception:
            return
        party = {n.lower() for n in self.members()}
        for n in [n for n in self.peers if n.lower() in party and n.lower().startswith(frag)][:1]:
            s.send(f"/{n} @mpsync uninvited", from_bot=True)

    def tell_leaving(self, leader):
        """A follower leaving its leader's party on purpose ('@reloop'): tell the leader's MudPilot first, so it
        doesn't take "X is no longer following you" for a straggler and go fetch it (review 2026-11-29, the
        0.8.227.12 Phrixas problem). Sent ahead of the 'leave'. A MegaMUD leader isn't sent anything."""
        s = self.s
        if not leader or not getattr(s.settings, "party_sync", True):
            return
        n = next((n for n in self.peers if n.lower() == leader.lower()), None)
        if n:
            s.send(f"/{n} @mpsync leaving", from_bot=True)

    def kit_times(self) -> dict:
        """{member: when their 'kit=' last changed} (0.8.227.6)."""
        return {n: p.get("kit_t", 0) for n, p in self.peers.items()}

    def levels(self) -> dict:
        """{member: level} for party members whose MudPilot told us its level."""
        party = {n.lower() for n in self.members()}
        return {n: p["lvl"] for n, p in self.peers.items() if p.get("lvl") and n.lower() in party}

    # ------------------------------------------------------------ inbound
    def command(self, sender, args) -> str | None:
        a = (args or "").strip()
        if a.startswith("hi"):
            if self._not_mudpilot().pop(sender.lower(), None):
                self._save()
            p = self.peers.setdefault(sender, {"rest": 0, "hp": 100, "ma": 100, "t": time.time()})
            p["t"] = time.time()
            if "tune" in a:
                p["tune"] = True
            self._note_lvl(sender, a)
            # they've (re)started: a new MudPilot knows nothing about us — tell them again on the next tick
            self._told_me = {k: v for k, v in getattr(self, "_told_me", {}).items() if k != sender.lower()}
            self.__dict__.setdefault("_told_sb", {}).pop(sender.lower(), None)
            if (self.sneakby_from or "").lower() == sender.lower():
                # (sneak_by2 hunt 2026-12-06: a restarted leader only says 'sneakby on' again — never 'off' for a word
                #  it doesn't know it sent. One that came back in Fight, or whose loop turned Sneak by off before we
                #  answered its hi, left us holding fire the whole loop)
                self.sneakby_from = None
            self._me_checked = 0
            return f"mpsync ok {__version__} tune doorhelp{self._my_lvl()}"
        if a.startswith("lvl"):
            self._note_lvl(sender, a)
            return None
        if a.startswith("sneakby"):
            on = a.split()[1:2] == ["on"]
            was = self.sneakby_from
            self.sneakby_from = sender if on else (None if (was or "").lower() == sender.lower() else was)
            if bool(was) != bool(self.sneakby_from):
                self.s.log(f"Party sync: {sender} is sneaking by — not attacking unless a sneak breaks or they fight"
                           if on else f"Party sync: {sender} stopped sneaking by — fighting as usual")
            return None
        if a.startswith("quest"):
            # the leader's quest run (Dan, 12-24: the tracker panel on every MudPilot in the party) —
            # 'quest 134 9 10' = flag 134, on the step 9 → 10; 'quest off' = over
            m = re.match(r"quest\s+(\d+)\s+(\d+)\s+(\d+)", a)
            if m:
                self.quest_from = {"by": sender, "ab": int(m.group(1)), "from": int(m.group(2)),
                                   "to": int(m.group(3)), "t": time.time()}
                ms = re.search(r"\bstop\s+(\d+)\s+(\d+)", a)      # (12-25: the leader's 'stop here' step)
                if ms:
                    self.quest_from["stop"] = (int(ms.group(1)), int(ms.group(2)))
            elif (self.quest_from or {}).get("by", "").lower() == sender.lower():
                self.quest_from = None
            return None
        if a.startswith("path "):
            return self.s.pathshare.receive(sender, a[5:])     # a path / loop sent to us (pathshare.py)
        if a.startswith("me "):
            self._note_me(sender, a)
            return None
        if a.startswith("loop "):
            self._note_loop(sender, a)
            return None
        if a.startswith("prep"):
            self._note_prep(sender, a)
            return None
        if a.startswith("q "):
            self._note_quest(sender, a[2:])
            return None
        if a.startswith("toll"):
            m = re.search(r"\d+", a)
            p = self.peers.setdefault(sender, {"rest": 0, "hp": 100, "ma": 100, "t": time.time()})
            p["toll_need"], p["toll_t"] = int(m.group(0)) if m else 0, time.time()
            p.setdefault("me", {})["cash"] = 0
            self.s.log(f"Party sync: {sender} is short of their training fee — giving them gold" if " fee" in a else
                       f"Party sync: {sender} is leading and short of toll money — giving them gold" if " lead" in a else
                       f"Party sync: {sender} can't pay a toll — giving them gold when we're together")
            self.pay_tolls()
            if " fee" not in a and " lead" not in a:
                try:
                    self.s.comeback.left_behind(sender, "couldn't pay a toll and didn't come through", in_party=True)
                except Exception:
                    pass
            return None
        if a.startswith("gate "):
            self._note_gate(sender, a[5:])
            return None
        if a.startswith("leaving"):
            try:
                self.s.comeback.dismiss(sender, why="left the party on purpose (@reloop)")
            except Exception:
                pass
            return None
        if a.startswith("uninvited"):
            try:
                self.s.comeback._uninvited = (sender.lower(), time.time())
            except Exception:
                pass
            self.s.log(f"Party sync: {sender} is taking me out of the party on purpose — no @comeback")
            return None
        if a.startswith("brb"):
            # (Dan 12-25: "he will have to leave the party at Jorah to go talk to the Grey Lord … then go back to Jorah
            #  to pick up the rest of the party … a MudPilot to MudPilot message saying brb that lets the other
            #  MudPilots know to just sit tight and wait") 'brb 15' = sit tight up to 15 min: no @comeback, no chasing,
            #  no automatic regrouping with them; 'brb off' = they're back — their invite is joined as usual
            from .session import PARTY_HOLD_SECS
            s, now = self.s, time.time()
            m = re.match(r"brb\s+(off|\d+)", a)
            if m and m.group(1) == "off":
                if (getattr(s, "_party_hold_who", None) or "").lower() == sender.lower():
                    s._party_hold_until = 0
                try:
                    s.comeback._self_left = min(s.comeback._self_left, now - 11)
                    s.comeback.undismiss(sender)
                except Exception:
                    pass
                s.log(f"Party sync: {sender} is back — joining up again")
                return None
            mins = max(1, min(60, int(m.group(1)) if m else 15))
            s._party_hold_until = now + mins * 60
            s._party_hold_from = now
            s._party_hold_who = sender
            try:
                s.comeback._self_left = max(s.comeback._self_left, s._party_hold_until - 10)
                s.comeback.dismiss(sender, "will be right back (quest errand)")
            except Exception:
                pass
            rj = getattr(s, "_rejoin", None)
            if rj and (rj.get("leader") or "").lower() == sender.lower():
                s._rejoin = None
            x = getattr(s.bot, "x", None)
            if x is not None:
                x._left_behind, x._behind_since, x._behind_waited = None, 0, None
            s.log(f"Party sync: {sender} will be right back (a quest step only they can do) — sitting tight here, "
                  f"no @comeback, up to {mins} min")
            return None
        if a.startswith("disband"):
            # the leader's player disbanded on purpose: not a party that broke — no @comeback, and no automatic
            # invite / join for the leader's own pause (an @invite / @join they send still goes straight through)
            from .session import PARTY_HOLD_SECS
            s, now = self.s, time.time()
            s._party_hold_until = now + PARTY_HOLD_SECS
            s._party_hold_from = now
            s._party_hold_who = sender                 # (only regrouping with them is held: 0.8.227.10)
            try:
                s.comeback._self_left = max(s.comeback._self_left, s._party_hold_until - 10)
            except Exception:
                pass
            # (Dan, 12-23) and stop everything aimed at them: the rejoin ask, a walk to them, "left behind"
            rj = getattr(s, "_rejoin", None)
            if rj and (rj.get("leader") or "").lower() == sender.lower():
                s._rejoin = None
            try:
                s.comeback.dismiss(sender, "disbanded the party on purpose")
            except Exception:
                pass
            x = getattr(s.bot, "x", None)
            if x is not None:
                x._left_behind, x._behind_since, x._behind_waited = None, 0, None
            s.log(f"Party sync: {sender} disbanded on purpose — no @comeback, and no automatic regrouping for "
                  f"{PARTY_HOLD_SECS // 60} minutes")
            return None
        if a.startswith("sold"):
            p = self.peers.setdefault(sender, {"rest": 0, "hp": 100, "ma": 100, "t": time.time()})
            p["sold_t"] = time.time()
            return None
        if a.startswith("sell"):
            items = [i.strip() for i in a[4:].split(";") if i.strip()]
            self.s.trips.sell_here(items, sender)
            return None
        if a.startswith("update"):
            # a party member's MudPilot updated (updatesync.py): count down and follow — only ever GitHub's own newest
            # release, and 'Not now' on the pop-up stops it
            if sender.lower() in {m.lower() for m in self.members()}:
                self.s.updatesync.offer(a[6:].strip().split()[0] if a[6:].strip() else "", sender, "party")
            return None
        if a.startswith("qkill"):
            # the leader's quest run needs this monster dead (the Kai Master on 3rd neutral): fight it whatever MME says
            # about it — not hostile, 0 exp — until 'qkill off' (Dan, 12-25: "everybody should attack it")
            b, w = self.s.bot, self.s.world
            m = re.match(r"qkill\s+(\d+)", a)
            mine = getattr(self, "_qkill", None)
            if m and sender.lower() in {x.lower() for x in self.members()}:
                rec = (w.monsters or {}).get(int(m.group(1)))
                if rec and (b.hunt_target is None or b.hunt_target is mine):
                    b.hunt_target = self._qkill = rec
                    self.s.log(f"Party sync: {sender}'s quest needs the {rec.get('name')} dead — attacking it too")
            elif mine is not None:
                if b.hunt_target is mine:
                    b.hunt_target = None
                self._qkill = None
            return None
        if a.startswith("qwatch"):
            m = re.search(r"\d+", a)
            secs = min(int(m.group(0)) if m else QWATCH_SECS, 3600)
            b = self.s.bot
            first = getattr(b, "_quest_watch_until", 0) < time.time()
            b._quest_watch_until = time.time() + secs
            # (12-11: no repeated reads for a quest watch any more — one read, as an ask)
            b._flags_poke = time.time()
            if first:
                self.s.log(f"Party sync: {sender} is on a quest step - checking your quest flags every "
                           f"{b.QUEST_WATCH_EVERY} s for {secs // 60} min")
            return None
        if self.s.spelltune.on_message(sender, a):
            return None
        m = ST_RE.search(a)
        if m:
            p = self.peers.setdefault(sender, {})
            p.update({"rest": int(m.group(1)), "hp": int(m.group(2)), "ma": int(m.group(3)), "t": time.time()})
        return None

    NOT_FOR = 7 * 24 * 3600      # don't ask a non-MudPilot again for a week (they say hi first if they switch)

    # ------------------------------------------------------------ quest flags
    Q_RE = re.compile(r"\b(\d{1,4})=(-?\d+)\b")

    def _peers_now(self) -> list:
        party = {m.lower() for m in self.members()}
        return [n for n in self.peers if n.lower() in party]

    def _send_q(self, n, flags: dict):
        bits = [f"{a}={v}" for a, v in sorted(flags.items(), key=lambda kv: int(kv[0]))]
        while bits:                                  # one telepath line each (the board cuts long ones)
            line, bits = bits[:12], bits[12:]
            self.s.send(f"/{n} @mpsync q {' '.join(line)}", from_bot=True)

    def tell_quest(self, gained: dict) -> set:
        """Our quest flags changed: tell every MudPilot in the party. Returns who was told (lower case)."""
        if not getattr(self.s.settings, "party_sync", True):
            return set()
        told = set()
        for n in self._peers_now():
            self._send_q(n, gained)
            told.add(n.lower())
        return told

    def quest_read(self, granted: dict):
        """A fresh 'abil' read: a teammate we haven't told our quest flags this session gets them all, once."""
        if not getattr(self.s.settings, "party_sync", True):
            return
        b = self.s.bot
        flags = {a: v for a, v in granted.items() if b.is_quest_flag(a)}
        if not flags:
            return
        told = getattr(self, "_q_told", {})
        for n in self._peers_now():
            if n.lower() not in told:
                self._send_q(n, flags)
                told[n.lower()] = True
        self._q_told = told

    def quest_watch(self, secs=None):
        """Leading, we did something that may finish a quest step: the party's MudPilots check their flags for a
        while. Once a minute at most."""
        if not getattr(self.s.settings, "party_sync", True):
            return
        now = time.time()
        if now - getattr(self, "_qwatch_sent", 0) < 60:
            return
        peers = self._peers_now()
        if not peers:
            return
        self._qwatch_sent = now
        for n in peers:
            self.s.send(f"/{n} @mpsync qwatch {int(secs or QWATCH_SECS)}", from_bot=True)

    def _note_quest(self, sender, text):
        """A teammate's quest flags: remember them; one that went up (or changed) is said, and alerted."""
        p = self.peers.setdefault(sender, {"rest": 0, "hp": 100, "ma": 100, "t": time.time()})
        had = p.get("q")
        q = dict(had or {})
        changes = []
        b = self.s.bot
        for a, v in self.Q_RE.findall(text or ""):
            v = int(v)
            if had is not None and a in had and had[a] != v:
                changes.append(f"{b.flag_name(a)} {had[a]} \u2192 {v}")
            elif had is not None and a not in had:
                changes.append(f"{b.flag_name(a)} = {v} (new)")
            q[a] = v
        p["q"] = q
        try:
            # the router's per-member flags (partyflags.known) too — a member's '@have'-time answer said 1 and this
            # 1 → 2 came 7 s later; the east exit of the Small Pyramid stayed shut for 30 min (sunstone run, 12-24)
            pf = self.s.bot.partyflags
            kn = pf.known.setdefault(sender.lower(), {})
            for a, v in q.items():
                kn[int(a)] = (int(v), time.time())
        except Exception:
            pass
        if changes:
            msg = f"{sender}'s quest flag: " + ", ".join(changes)
            self.s.log("Party sync: " + msg)
            try:
                self.s.notify.send("quest", msg)
            except Exception:
                pass
        elif had is None and q:
            self.s.log(f"Party sync: {sender}'s quest flags: " + ", ".join(
                f"{b.flag_name(a)} {v}" for a, v in sorted(q.items(), key=lambda kv: int(kv[0]))))

    def quest_flags(self) -> dict:
        """{member: {ability id: value}} - what the party's MudPilots last told us."""
        party = {n.lower() for n in self.members()}
        return {n: dict(p["q"]) for n, p in self.peers.items() if p.get("q") and n.lower() in party}

    def _not_mudpilot(self) -> dict:
        d = getattr(self.s.settings, "mpsync_not", None)
        if not isinstance(d, dict):
            d = {}
            self.s.settings.mpsync_not = d
        return d

    def answer(self, sender, msg) -> bool:
        """'{mpsync ok …}' — they're a MudPilot. '{command invalid or not allowed}' just after asking —
        they're on MegaMUD: note it, so they don't get asked every session."""
        low = msg.strip("{} ").lower()
        asked = getattr(self, "_asked_at", {}).get(sender.lower(), 0)
        if asked and time.time() - asked < 20 and ("invalid" in low or "not allowed" in low):
            self._asked_at.pop(sender.lower(), None)
            self._not_mudpilot()[sender.lower()] = time.time()
            self._save()
            self.s.log(f"Party sync: {sender} isn't running MudPilot — won't ask again this week "
                       "(if they start, their MudPilot says hi first)")
            return True
        if low.startswith("mpsync ok") and sender.lower() not in {n.lower() for n in self.members()} and \
                not (asked and time.time() - asked < 120):
            # (0.8.201, bug hunt: any stranger's '{mpsync ok lvl=1}' went into peers and saved the profile, a fake
            #  level and a settings save per line — only a party member, or someone we just asked, answers this)
            return False
        if low.startswith("mpsync ok"):
            self._not_mudpilot().pop(sender.lower(), None)
            p = self.peers.setdefault(sender, {"rest": 0, "hp": 100, "ma": 100, "t": time.time()})
            p["tune"] = " tune" in msg.lower()      # 0.8.32+: tunes spells together with us
            p["doorhelp"] = " doorhelp" in msg.lower()   # 0.8.227.81+: bashes a door with us by itself (doorhelp.py)
            p["t"] = time.time()
            self._note_lvl(sender, msg)
            self.s.log(f"Party sync: {sender} runs MudPilot — resting together from now on")
            self._last_rest = None                  # tell the new MudPilot where we stand once
            return True
        return False

    def _save(self):
        self.s.settings.save_quietly(self.s.log)

    # ------------------------------------------------------------ state
    def members(self):
        me = (self.s.settings.my_name or "").lower()
        return [n for n in self.s.state.party if n.lower() != me]

    def peer_resting(self) -> str | None:
        """A MudPilot party member who's resting right now: 'par' marks them — "[H: 94%]R" resting, "M"
        meditating (Dan, 2026-10-28: no need to telepath it). An older MudPilot's "@mpsync st" still counts."""
        now = time.time()
        me = (self.s.settings.my_name or "").lower()
        for n, rec in (self.s.state.party or {}).items():
            if n.lower() != me and now - (rec or {}).get("t", 0) < 60 and \
                    set((rec or {}).get("flags") or "") & {"R", "M"} and n.lower() in {p.lower() for p in self.peers}:
                if (rec.get("hp", 100) or 0) >= 100 and (rec.get("ma", 100) if rec.get("ma") is not None else 100) >= 100:
                    # full and sitting: they're only resting because we are. Counting them kept everyone sat at
                    # 100% — the leader rested with them, they rested with the leader (12-13, Salamanders: three
                    # full characters 'resting' for 2+ min until Dan pressed Stop)
                    continue
                return n
        party = {n.lower() for n in self.members()}
        for n, p in self.peers.items():
            if p.get("rest") and now - p.get("t", 0) < FRESH and n.lower() in party:
                return n
        return None

    def tick(self):
        s, cfg = self.s, self.s.settings
        if not cfg.party_sync or not s.telnet.connected or not s._entered:
            return
        now = time.time()
        skip = self._not_mudpilot()
        for n in self.members():
            if n.lower() not in self.asked:
                self.asked.add(n.lower())
                if now - skip.get(n.lower(), 0) < self.NOT_FOR:
                    continue                         # on MegaMUD last time we asked
                self._asked_at = {**getattr(self, "_asked_at", {}), n.lower(): now}
                s.send(f"/{n} @mpsync hi tune{self._my_lvl()}", from_bot=True)
        peers = [n for n in self.peers if n.lower() in {m.lower() for m in self.members()}]
        if not peers:
            return
        st = s.state
        if st.level and st.level != self._told_lvl:  # levelled (or wasn't known at hi/ok): tell them
            for n in peers:
                s.send(f"/{n} @mpsync lvl {st.level}", from_bot=True)
            self._told_lvl = st.level
        if now - getattr(self, "_me_checked", 0) > 60:
            self._me_checked = now
            try:
                # 0.8.227.5 (Dan: PvP Miserable waited at Shadow Lord's door — the way round took the river, and
                # Revolution's raft wasn't known): 'kit=' only goes out once our pack's been read, and a follower that
                # just logged in might not read it for an hour. Read it, so the leader knows what we carry
                if s.bot.held_items() is None and not st.in_combat and s.bot.ready("mpsync_kit_i", 300):
                    s.send("i", from_bot=True)
            except Exception:
                pass
            info = self.my_info()
            told = getattr(self, "_told_me", {})
            def skills(i):
                # cash only counts as a change when it crosses the 50 gold line — not every coin picked up
                c = re.search(r"\bcash=(\d+)", i or "")
                f = re.search(r"\bfree=(\d+)", i or "")
                # room in the pack: in steps of 50 under 500 (a cudgel weighs 80) — not every pickup
                return re.findall(r"\b(?:str|pick|traps|rma)=\d+|\bkit=[\d.]*", i or "") + \
                    ([int(c.group(1)) < self.POCKET] if c else []) + ([min(int(f.group(1)), 500) // 50] if f else [])
            for n in peers:
                # once per teammate (Dan) — a level-up has its own 'lvl'; again only when strength / picklocks / traps
                # change (or turn up: 'st' hadn't been read the first time — the leader never knew who could bash)
                if info and (n.lower() not in told or skills(told[n.lower()]) != skills(info)):
                    s.send(f"/{n} @mpsync me {info}", from_bot=True)
                    told[n.lower()] = info
            self._told_me = told
        if any(p.get("toll_need") is not None for p in self.peers.values()) and s.bot.ready("mpsync_pay_tolls", 3):
            self.pay_tolls()                         # a follower who couldn't pay a toll: gold once we're together
        self._tell_sneakby(peers)
        self._tell_loop(peers)
        resting = bool(st.resting)
        # (no "@mpsync st" any more: who's resting, their HP and mana are all in 'par' — "[H: 94%]R")
        self._last_rest = resting
