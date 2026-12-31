"""PvP safety and awareness.

* Hang up the moment a player attacks you (MegaMUD's "hang up on PvP").
* Optionally hang up when any player shows up (except friends / your party).
* Look toward movement you hear, once per direction per few seconds, so a pile of
  monsters chasing you doesn't send five looks in a row.
"""
from __future__ import annotations

import re
import time

from .worlddb import norm_dir, DIR_WORDS

DIR_WORDS_RE = r"(north(?:east|west)?|south(?:east|west)?|east|west|up|down|above|below|upwards|downwards)"
HEAR_RE = re.compile(r"you hear (?:[\w' -]{0,30}?)(?:to|from|coming from|in) (?:the )?" + DIR_WORDS_RE, re.I)
HEAR_ABOVE_RE = re.compile(r"you hear (?:[\w' -]{0,30}?)(above|below) you", re.I)
NOT_NAMES = {"The", "A", "An", "You", "Your", "It", "Its", "Some", "Someone", "Something", "Also", "Obvious",
             "There", "This", "That", "Broadcast", "Server",
             # a monster's follow-up line: "He bites into Skittles, drinking their blood!" (the vampire magus — hung
             # Revolution PVE up as 'PvP: He attacked Skittles', 2026-11-06)
             "He", "She", "They", "His", "Her", "Hers", "Their", "Them", "We", "Our", "One", "Another"}
ATTACK_VERBS = (r"(?:swings?|attacks?|hits?|slashes|smashes|stabs|bashes|punches|kicks|bites|claws|strikes?|lunges?|"
                r"casts?|fires?|shoots?|backstabs?|crushes|cuts|pierces|whips|clubs|jumpkicks?|sneaks? up)")
PVP_RE = re.compile(rf"^([A-Z][a-z]+)\s+{ATTACK_VERBS}\b.*\byou\b")
PVP_ANY_RE = re.compile(rf"^([A-Z][a-z]+)\s+{ATTACK_VERBS}\b(.*)$")
# a player's hit with a verb the list above doesn't have: 'Vendor whaps basilisk for 110 damage!' (a real player,
# party Miserable's traces 11-30), 'Bob critically slashes you…', 'Bob surprise stabs you…'. Name, one -s verb, then
# you / a name, for N damage — the same hit on you went by with no hang-up (bug hunt 12-01, pvp_safety)
HIT_YOU_RE = re.compile(r"^([A-Z][a-z]+) (?:critically |surprise )?[a-z]+s (?:at )?you(?: with [^!]*?)? for \d+ damage!")
HIT_ANY_RE = re.compile(r"^([A-Z][a-z]+) (?:critically |surprise )?[a-z]+s (?:at )?([A-Z][a-z]+)(?: with [^!]*?)? "
                        r"for \d+ damage!")
# a trap going off: "Spikes shoot out and stab Revolution viciously!" (the trap below the docks, 9/150 — Evolution
# hung up on 'Spikes', 2026-10-30). A plural verb plus out/up/down/from is never a player's attack line
TRAP_RE = re.compile(r"^[A-Z][a-z]+\s+(?:shoot|jut|spring|burst|fly|swing|drop|slam|fall|rain)\s+(?:out|up|down|from|in)\b")
PDEAD_RE = re.compile(r"^([A-Z][a-z]+) (?:collapses|falls to the ground|is dead|dies|has been slain|has been killed|"
                      r"is killed)", re.I)
SERVER_PVP_RE = re.compile(r"^Server PvP Message:.*\byou\b", re.I)
# the game's first warning, before any damage: "Bob moves to attack you!" / "…attack everyone in the room!"
# Paradigm: a player readying a room attack ("Painful is poised to assault the room!", 12-27, Dan: count it as PvP)
POISED_RE = re.compile(r"^([A-Z][a-z]+) is poised to assault the room\b")
MOVE_ATTACK_RE = re.compile(r"^([A-Z][a-z]+) (?:moves|turns|charges) to attack (you|everyone in the room)\b")
ARRIVE_RE = re.compile(r"^([A-Z][a-z]+)\s+(?:just\s+)?(?:walks|runs|sneaks|wanders|arrives|enters|appears|stumbles|flies|"
                       r"limps|crawls|steps|comes)\b.*(?:into the room|from|out of)")


HIDDEN_REVEAL_RE = re.compile(r"^you see ([A-Z][A-Za-z'-]+)\*?(?: [A-Z][a-z]+)? hiding in the shadows[.!]?$", re.I)


def as_dir(word: str) -> str | None:
    w = word.lower()
    return {"above": "U", "upwards": "U", "below": "D", "downwards": "D"}.get(w) or norm_dir(w)


class Safety:
    def __init__(self, session):
        self.s = session
        self._heard: dict = {}       # dir -> last time we looked that way
        self.hung_up_until = 0.0
        self.last_reason = ""
        self._was_in = False
        self._hp_armed = True        # low-HP hang-up armed (off after re-entering low, until HP recovers)
        self._hp_floor = None
        self._pvp_hang = None        # {"at", "hard", "reason", "victim", "looted"}: a PvP hang-up about to happen

    @property
    def cfg(self):
        return self.s.settings

    def friends(self) -> set:
        names = {n.lower() for n in (self.cfg.pvp_friends or [])}
        names |= {n.lower() for n in self.s.state.party}
        from . import remoteperms
        names |= {n.lower() for n, v in remoteperms.eff(self.cfg).items() if v}
        names |= {k for k, p in self.s.players.data.items() if p.get("relationship") == "Friend"}
        if self.cfg.my_name:
            names.add(self.cfg.my_name.lower())
        return names

    @staticmethod
    def _benign(t: str) -> bool:
        """A heal / bless / buff on you, not an attack: "X casts greater mend on you, healing 26 damage!" (the word
        'damage' is in a heal), "X casts bless on you"."""
        if re.search(r"\bheal(?:s|ing|ed)?\b|\bcures?\b|\bmends?\b|\brestor", t, re.I):
            return True
        return bool(re.search(r"\bcasts?\b.*\b(?:on|upon) you\b", t, re.I)) and not re.search(r"\bfor \d+ damage\b", t, re.I)

    def is_player(self, name: str, sneak: bool = False) -> bool:
        if name in NOT_NAMES:
            return False
        w = self.s.world
        if w.loaded and w.identify_monster(name):
            return False                # a capitalised monster (e.g. a named boss)
        if w.loaded and name.lower() in self._spell_words():
            return False                # a room spell / trap ("Darts" in the pyramid) — not a player
        # Miserable PVE, 2026-11-05, fighting the manscorpion king: "Lightning strikes you for 2 damage!" hung him up.
        # The first word of a monster / room spell ('lightning', 'shards', 'poison') is the spell talking — unless
        # it's a player we've actually seen by that name
        v = self.s.state.view
        if not sneak and w.loaded and name.lower() in self._spell_heads() and name.lower() not in self.s.players.data \
                and not (v is not None and name in (v.players or [])):
            return False
        return True

    def spell_line(self, t: str) -> bool:
        """The line starts with the name of a room spell / trap ('Darts shoot out…', 'Poison darts…')."""
        if TRAP_RE.match(t):
            return True
        words = t.lower().split()
        sw = self._spell_words()
        return any(" ".join(words[:n]).strip(".,!") in sw for n in range(1, 5))

    def _spell_words(self) -> set:
        """Names of MME's non-player spells (room spells, traps, monster spells): 'darts', 'poison darts'…
        A line that starts with one is the room or a trap, never a player."""
        w = self.s.world
        if getattr(self, "_sw_for", None) is not w:
            out = set()
            for sp in (getattr(w, "spells", {}) or {}).values():
                nm = str(sp.get("Name") or "").strip().lower()
                if nm and len(nm) >= 3 and not nm.isdigit() and nm.title() not in NOT_NAMES \
                        and not sp.get("Learnable") and not sp.get("Short"):
                    out.add(nm)
            self._sw, self._sw_for = out, w
        return self._sw

    def _spell_heads(self) -> set:
        """First words of every non-learnable spell's name ('lightning hits' → 'lightning'), 4+ letters."""
        w = self.s.world
        if getattr(self, "_sh_for", None) is not w:
            out = set()
            for sp in (getattr(w, "spells", {}) or {}).values():
                words = str(sp.get("Name") or "").strip().lower().split()
                if words and len(words[0]) >= 4 and words[0].isalpha() and not sp.get("Learnable") \
                        and words[0].title() not in NOT_NAMES:
                    out.add(words[0])
            self._sh, self._sh_for = out, w
        return self._sh

    # ------------------------------------------------------------ lines
    def feed_line(self, text: str):
        t = text.strip()
        if not t or not self.s.telnet.connected:
            return
        cfg = self.cfg
        self._party_death(t)
        attacker, victim = None, None
        if (self.s.world.loaded and self.spell_line(t)) or TRAP_RE.match(t):
            self._trap_at = time.time()  # (its hit isn't a reason to escape in an empty room: _trap_only)
            return                      # a room spell / trap hitting you or the party isn't PvP
        mm = MOVE_ATTACK_RE.match(t)
        party = {n.lower() for n in self.s.state.party}
        me = (cfg.my_name or "").lower()
        mp_ = PVP_RE.match(t)
        # Strict on purpose — what fooled 0.8.131/0.8.132 (Miserable, Revolution, Buddy hung up on each other):
        #   "Revolution moves to attack everyone in the room."            his area spell: never hits the party
        #   "Revolution casts greater mend on you, healing 26 damage!"     a heal ('damage' is in it)
        # From a party member only "moves to attack you", or a hit on you "for N damage" that isn't a heal, counts.
        mate = (mm.group(1) if mm and mm.group(2).lower() == "you" and mm.group(1).lower() in party else None) or \
            (mp_.group(1) if mp_ and mp_.group(1).lower() in party and not self._benign(t) and
             re.search(r"\bfor \d+ damage\b", t, re.I) and not re.search(r"\beveryone\b", t, re.I) and
             not re.search(r"\byou (?:hit|attack|swing|cast)", t, re.I) else None)
        if mate and mate.lower() != me:
            # Dan, 2026-10-31: someone in your party attacking you — hang up, but they stay a friend with their @
            # permissions: friendly fire is nearly always an accident
            self.s.log(f"{mate} (in your party) attacked you — hanging up; they stay a friend, their @ commands too")
            return self.hangup(f"attacked by {mate} (party member — friendly fire?)")
        if SERVER_PVP_RE.match(t):
            attacker, victim = t[:60], "you"
        elif mm and self.is_player(mm.group(1)) and mm.group(1).lower() not in self.friends() \
                and mm.group(1).lower() not in party:
            attacker, victim = f"{mm.group(1)} moves to attack {mm.group(2)}", "you"
        elif (pz := POISED_RE.match(t)) and getattr(self.s.world, "paradigm", False) and self.is_player(pz.group(1)) \
                and pz.group(1).lower() not in self.friends() and pz.group(1).lower() not in party \
                and pz.group(1).lower() != me:
            attacker, victim = f"{pz.group(1)} is poised to assault the room", "you"
        else:
            m = PVP_RE.match(t) or HIT_YOU_RE.match(t)
            sneak = bool(re.search(r"\b(?:backstabs?|sneaks? up)\b", t, re.I))     # a hidden player: never a spell
            if m and not self._benign(t) and self.is_player(m.group(1), sneak) and m.group(1).lower() not in self.friends() \
                    and not re.search(r"\byou (?:hit|attack|swing|cast)", t, re.I):
                attacker, victim = f"attacked by {m.group(1)}", "you"
            else:
                victim = self._party_victim(t)
                if victim:
                    attacker = f"{t.split()[0]} attacked {victim}"
        if attacker:
            if cfg.hangup_on_pvp and (not cfg.pvp_realm or self._pvp_off_here()) and not SERVER_PVP_RE.match(t):
                # a PVE realm: players can't hurt each other, so a line that only looks like PvP is a monster or a
                # friend's area spell. Say so, don't drop the party in the middle of the Mausoleum. (A 'Server PvP
                # Message' still hangs up — and marks the realm PvP.)
                self.s.log(f"Looks like PvP ({attacker}), but this realm is PVE — not hanging up")
                self.s.notify.send("pvp", f"Looks like PvP on a PVE realm: {attacker} — not hanging up")
            elif cfg.hangup_on_pvp:
                return self.pvp_hangup("PvP: " + attacker, victim)
            if cfg.pvp_realm and time.time() - getattr(self, "_pvp_said", 0) > 30:
                self._pvp_said = time.time()        # (bug hunt 12-01: this went to the phone only, never the log)
                self.s.log(f"PvP: {attacker} — not hanging up (Hang up on PvP is off)")
            self.s.notify.send("pvp", f"PvP: {attacker} (not hanging up — @pvp on / PvP tab)")
        m = ARRIVE_RE.match(t) or HIDDEN_REVEAL_RE.match(t)
        if m and HIDDEN_REVEAL_RE.match(t) and self.is_player(m.group(1)):
            # pMUD: a search turned someone up — that's a player, and they were hiding in your room
            who = m.group(1)
            v = self.s.state.view
            if v is not None and who not in v.players:
                v.players.append(who)
            self.s.log(f"{who} was hiding here (found by searching)")
            self.s.notify.send("track", f"{who} was hiding in your room")
            try:
                self.s.players.get(who)
            except Exception:
                pass
        if m and self.is_player(m.group(1)) and m.group(1).lower() not in self.friends():
            if cfg.hangup_on_player:
                return self.hangup(f"player seen: {m.group(1)}")
            if cfg.hangup_on_enemy and self.s.players.relationship(m.group(1)) == "Enemy":
                return self.hangup(f"enemy seen: {m.group(1)}")
        if getattr(self, "_look_due", None) and re.search(r"--\s*following\s+(?:your\s+)?party\s+leader", t, re.I):
            self._look_due = None        # the leader walked us on: a look from the next room would be the wrong one
        if cfg.look_on_sound and not self.s.state.in_combat and \
                not any(e[0] == "move" for e in self.s.state.pending) and not self._on_the_move():
            m = HEAR_RE.search(t) or HEAR_ABOVE_RE.search(t)
            if m:
                d = as_dir(m.group(1))
                v = self.s.state.view
                if d and v is not None and v.exits is not None and d not in v.exits:
                    d = None     # no such exit here — a sound from beyond (a vortex / portal): don't 'l up'
                if d:
                    now = time.time()
                    if now - self._heard.get(d, 0) >= max(cfg.look_ignore_secs, 0):
                        self._heard[d] = now
                        if self._following_leader():
                            # (public report 12-10: a follower's 'l s' landed after the leader had walked it south —
                            #  'There are no exits to the south!') wait a moment; moved on meanwhile = no look
                            self._look_due = (d, now + self.FOLLOW_LOOK_WAIT, self.s.state.room)
                        else:
                            self.s.send(f"l {d.lower()}", from_bot=True)
                            self.s.log(f"Heard something {DIR_WORDS[d]} — looking")
                    else:
                        self._heard[d] = self._heard[d]   # still inside the ignore window

    def _pvp_off_here(self) -> bool:
        """The realm's own banner said 'PVP Disabled' on this connection (session.PVP_OFF_RE — the banner line, not
        chat). Hunt 12-20 safety_relog: omniv1 Miserable on Omniverse (banner: 'PVP Disabled'; 'This is a PvP realm'
        still ticked from before the 12-15 fix) hung up on 'Phantom moves to attack everyone in the room' mid Go to,
        12-18 09:52, and sat at the menu till Dan came back. Same as a PVE realm: say so, don't hang up."""
        seen = getattr(self.s, "pvp_off_seen", 0) or 0
        return bool(seen) and seen >= (getattr(self.s, "_connected_at", 0) or 0)

    def _on_the_move(self) -> bool:
        """Walking a path / Go to, or just ran (Dan, 12-17: "it confuses mudpilot particularly when running because
        monsters chase and it looks before it even sees the room sometimes so it hits lots of walls"): the next room
        is coming any moment, so a look toward a sound could be read as it. Only listen while standing still."""
        b = getattr(self.s, "bot", None)
        if b is None:
            return False
        try:
            now = time.time()
            if getattr(b, "walking", False) and now - (getattr(b, "_step_sent_at", 0) or 0) < 4:
                return True
            return now - (getattr(b, "_flee_at", 0) or 0) < 8
        except Exception:
            return False

    # ------------------------------------------------------------ PvP on the party
    def _party_victim(self, t):
        """'Bob backstabs Revolution for 400 damage!' — a player (not a friend) attacking someone in your party."""
        m = PVP_ANY_RE.match(t) or HIT_ANY_RE.match(t)
        if not m:
            return None
        att = m.group(1)
        if self._benign(t) or (re.search(r"\bcasts?\b", t, re.I) and not re.search(r"\bfor \d+ damage\b", t, re.I)):
            return None     # "Bob casts minor healing on Revolution!" — a stranger's heal / bless isn't an attack
        if not self.is_player(att, bool(re.search(r"\b(?:backstabs?|sneaks? up)\b", t, re.I))) or att.lower() in self.friends():
            return None
        me = (self.cfg.my_name or "").lower()
        party = {n.lower(): n for n in self.s.state.party if n.lower() != me}
        for w in re.findall(r"\b([A-Z][a-z]+)\b", m.group(2)):
            if w.lower() in party and w.lower() != att.lower():
                return party[w.lower()]
        return None

    def pvp_hangup(self, reason, victim):
        """Hang up before the next combat round. If it's a party member being hit, wait a moment to see
        whether they died — then grab what they dropped first (still before the next round)."""
        if victim == "you" or not victim:
            return self.hangup(reason)
        now = time.time()
        if self._pvp_hang:
            return
        period = getattr(self.s.clock, "period", 5.0) or 5.0
        hard = now + max(0.5, min(period - 1.2, 4.0))      # the next round never gets to go off
        self._pvp_hang = {"at": min(now + 0.6, hard), "hard": hard, "reason": reason, "victim": victim,
                          "looted": False}
        self.s.log(f"PvP on your party ({reason}) — hanging up within {hard - now:.1f}s")
        if self._dead_recently(victim):
            self._loot_dead(victim)

    def _dead_recently(self, name):
        return time.time() - getattr(self, "_deaths", {}).get(name.lower(), 0) < 3

    def _party_death(self, t):
        m = PDEAD_RE.match(t)
        if not m:
            return
        name = m.group(1)
        if name not in self.s.state.party:
            return
        self._deaths = {**getattr(self, "_deaths", {}), name.lower(): time.time()}
        ph = self._pvp_hang
        if ph and ph["victim"].lower() == name.lower():
            self._loot_dead(name)

    def _loot_dead(self, name):
        ph = self._pvp_hang
        if not ph or ph["looted"]:
            return
        ph["looted"] = True
        cmds = [c.strip() for c in (self.cfg.pvp_loot_cmds or "get all").split(";") if c.strip()]
        self.s.log(f"{name} died — grabbing what dropped before hanging up: {', '.join(cmds)}")
        for c in cmds:
            self.s.send(c, from_bot=True)
        ph["at"] = min(time.time() + 1.5, ph["hard"])     # time for the pick-ups, never past the round

    def _pvp_hang_tick(self):
        ph = self._pvp_hang
        if not ph:
            return
        if not self.s.telnet.connected:
            self._pvp_hang = None
            return
        if time.time() >= ph["at"]:
            self._pvp_hang = None
            self.hangup(ph["reason"])

    FOLLOW_LOOK_WAIT = 0.8

    def _following_leader(self) -> bool:
        st = self.s.state
        try:
            return bool(st.party) and len(st.party) > 1 and not self.s.bot.x.leading()
        except Exception:
            return False

    def _look_tick(self):
        ld = getattr(self, "_look_due", None)
        if not ld or time.time() < ld[1]:
            return
        self._look_due = None
        st = self.s.state
        if st.room != ld[2] or st.in_combat or any(e[0] == "move" for e in st.pending):
            return
        v = st.view
        if v is not None and v.exits is not None and ld[0] not in v.exits:
            return
        self.s.send(f"l {ld[0].lower()}", from_bot=True)
        self.s.log(f"Heard something {DIR_WORDS[ld[0]]} — looking")

    def tick(self):
        """Low-HP and naked hang-ups, checked every poll."""
        self._pvp_hang_tick()
        self._look_tick()
        if self._party_relog_dark():
            return
        st, cfg = self.s.state, self.cfg
        if cfg.hangup_if_naked and self.s.telnet.connected and st.inv_seq != getattr(self, "_inv_seen", st.inv_seq):
            self._inv_seen = st.inv_seq
            from .gamestate import worn_list
            worn = worn_list(st.carrying) if st.carrying else []
            if worn:
                self._ever_worn = True
            if st.carrying and not worn and not getattr(self, "_ever_worn", False):
                # (Dan, 12-10: "a naked level 1 mystic shouldn't hang because he's naked") — never seen wearing
                # anything: a new character, or one that fights bare-handed. Naked only counts once gear was lost.
                if not getattr(self, "_never_worn_said", False):
                    self._never_worn_said = True
                    self.s.log("Nothing worn or wielded, but I've never seen this character in gear — not hanging up "
                               "for being naked")
            elif st.carrying and not worn:
                bot = self.s.bot
                if getattr(bot, "dead_hold", 0) or time.time() - (getattr(bot, "_death_at", 0) or 0) < 3600:
                    # naked because we died: the gear is on the corpse, and nothing walks till you start it. Hanging up
                    # on every reconnect only got NoHang switched on — and left on (bug hunt 11-29, deaths 2: Evolution
                    # 11-26 / 11-28, party Miserable 11-29 died with it on)
                    if not getattr(self, "_naked_death_said", False):
                        self._naked_death_said = True
                        self.s.log("Naked after a death — not hanging up for it")
                else:
                    self._naked_death_said = False
                    return self.hangup("nothing worn or wielded (naked)")
        self._inv_seen = st.inv_seq
        self._low_hp_check()
        self._auto_rego_tick()

    def _low_hp_check(self):
        """Hang up once when HP falls under the line. Coming back in still under it doesn't hang up
        again straight away (you'd never get back in) — it's re-armed once HP is back over the line.
        While it's disarmed, falling another 10% (something is hitting you) still hangs up."""
        st, cfg, s = self.s.state, self.cfg, self.s
        inside = s.telnet.connected and (getattr(s, "_entered", False) or not getattr(s, "_left_at", 0))
        if not inside:
            self._was_in = False
            return
        thr = cfg.hangup_hp_pct if cfg.hangup_low_hp else 0
        if not thr or thr <= 0 or not st.max_hp or st.hp is None:
            return
        if not self._was_in and getattr(st, "last_prompt", 0) <= getattr(s, "_connected_at", 0):
            return          # no HP prompt since we connected: what we have is from before the hang-up (full HP) —
                            # judging on it armed the check and the first real prompt hung up straight away (Evolution,
                            # 2026-11-01: hung up at 38/208 in an empty room the second it came back in)
        if not self._was_in and not getattr(st, "max_hp_read", True) and \
                time.time() - max(getattr(s, "_connected_at", 0) or 0, getattr(s, "_entered_at", 0) or 0) < 15:
            # (review: from entering the realm — a 15 s+ login used up the window before the first prompt)
            return          # (0.8.225, logs — Buddy: a fresh start at 131/738 read the prompt's 131 as full HP, then
                            #  'st' showed the real max and it hung up in an empty room. Wait for 'st' first)
        pct = st.hp_pct()
        # HP going down = something's hurting us (a mend or regen only takes it up)
        last = getattr(self, "_hp_last", None)
        if last is not None and st.hp < last:
            self._hp_drop_at = time.time()
        self._hp_last = st.hp
        if not self._was_in:
            self._was_in = True
            # (Dan, 12-11: back in at -71 HP — mortally wounded counted as 'not under the line', the check stayed
            #  armed, and the mend to 1 HP hung up again. Coming back in at or under 0 is under the line too)
            if pct < thr:
                self._hp_armed, self._hp_floor = False, pct
                self._back_under_at = time.time()
                s.log(f"Back in at {pct:.0f}% HP (under the {thr}% hang-up line) — not hanging up again unless a "
                      "monster shows up; it re-arms once HP is back over the line")
                return
        esc = getattr(self, "_escape", None)
        if esc and not esc.get("done"):
            now = time.time()
            if self._escaped(esc):
                esc["done"] = True
                s.log(f"Escaped to {f'{st.room[0]}/{st.room[1]}' if st.room else st.view.name} — rest up, then Rego")
                self._escaped_tell_leader()
            elif now - esc["t"] >= self.ESCAPE_WAIT and pct < thr:
                esc["done"] = True                   # (still in the fight's room: the goto didn't take — hang up)
                self._hp_armed, self._hp_floor = False, pct
                return self.hangup(f"HP {st.hp}/{st.max_hp} below {thr}% (the sys goto didn't get us out)")
            elif now - esc["t"] >= 30:
                esc["done"] = True
        if pct >= thr:
            if self._hp_armed or self._hp_floor is None or pct >= thr + 3:
                self._hp_armed, self._hp_floor = True, None
                self._back_under_at = 0
            return          # (0.8.224, real logs: re-armed at 25.9%, then our own regen swap's 'remove platinum
                            #  ring' (+10 max HP) took it to 24.5% and hung up in an empty room — re-arm 3% over)
        if pct <= 0:
            return
        if not self._threat():
            # (Dan, 12-11: "never at all if theres no threat regardless of hps" — low HP in a quiet room, nothing
            #  fighting us and HP not dropping, is no reason to hang up)
            return
        if self._hp_armed and self._trap_only():
            # (12-20, Dan #62 — Omni party 15:56: a known 200-damage wheel trap took the leader to 38/227 in an empty
            #  room; 'HP dropping' counted as a threat, it sys-goto'd out and split the party. A trap's own hit with
            #  nothing here is treated like coming back in under the line: escape only if a monster shows up or HP
            #  keeps falling)
            self._hp_armed, self._hp_floor = False, pct
            self._back_under_at = time.time()
            s.log(f"A trap's hit took HP to {st.hp}/{st.max_hp} (under the {thr}% line) with nothing here — not "
                  "escaping for it unless a monster shows up or HP keeps falling")
            return
        bu = getattr(self, "_back_under_at", 0)
        mob_ = self._new_monster_since(bu) if bu else None
        if self._hp_armed:
            self._hp_armed, self._hp_floor = False, pct
            self.hangup(f"HP {st.hp}/{st.max_hp} below {thr}%")
        elif mob_:
            # (report 12-15, White Corridor: back in at 13% to a clear room, the party walked on a second later into
            #  a nanati sorceress, and one round took 49 HP to -7 — dead. Back in under the line, a monster showing
            #  up is the hang-up; the relog cap still stops it going round and round)
            self._back_under_at = 0
            self._hp_floor = pct
            self.hangup(f"HP {st.hp}/{st.max_hp} under {thr}% and {mob_} showed up")
        elif self._hp_floor is not None and pct < self._hp_floor - 10:
            self._hp_floor = pct
            self.hangup(f"HP {st.hp}/{st.max_hp} still falling (under {thr}%)")

    THREAT_SECS = 8

    def _new_monster_since(self, t0):
        """The first monster (not on the ignore list) in a room shown after t0, else None."""
        v = getattr(self.s.state, "view", None)
        if v is None or (v.t or 0) <= t0:
            return None
        ign = {x.strip().lower() for x in (getattr(self.cfg, "ignore_mobs", None) or []) if x.strip()}
        for sh, rec in (getattr(v, "monsters", None) or []):
            if sh.lower() not in ign and ((rec or {}).get("name") or "").lower() not in ign \
                    and not self._peaceful(rec):
                return sh
        return None

    TRAP_SECS = 6

    def _trap_only(self) -> bool:
        """HP just fell to a trap / room spell (its line in the last few seconds, or the walker just took a step
        through a known trap and we're out of the room it left), not in a fight and no monster in the room."""
        st = self.s.state
        if getattr(st, "in_combat", False):
            return False
        now = time.time()
        hit = now - getattr(self, "_trap_at", 0) < self.TRAP_SECS
        if not hit:
            ts = getattr(getattr(self.s, "bot", None), "_trap_step", None)
            hit = bool(ts and now - ts[2] < 15 and st.room and tuple(st.room) != tuple(ts[0]))
        if not hit:
            return False
        v = getattr(st, "view", None)
        ign = {x.strip().lower() for x in (getattr(self.cfg, "ignore_mobs", None) or []) if x.strip()}
        for sh, rec in (getattr(v, "monsters", None) or []):
            if sh.lower() not in ign and ((rec or {}).get("name") or "").lower() not in ign \
                    and not self._peaceful(rec):
                return False
        return True

    def _threat(self) -> bool:
        """Something that could finish us off: a fight on, a monster in the room (not one on the ignore list), or HP
        dropping in the last few seconds (a hit, poison, bleeding)."""
        st = self.s.state
        if getattr(st, "in_combat", False):
            return True
        if time.time() - getattr(self, "_hp_drop_at", 0) < self.THREAT_SECS:
            return True
        v = getattr(st, "view", None)
        ign = {x.strip().lower() for x in (getattr(self.cfg, "ignore_mobs", None) or []) if x.strip()}
        for sh, rec in (getattr(v, "monsters", None) or []):
            # (hunt 12-20 live_party: not a townsfolk NPC — Tommy, back in at 23% at the Temple Healer, followed the
            #  leader in and 'wounded messenger showed up' sent him off with a sys goto, then hung up)
            if sh.lower() not in ign and ((rec or {}).get("name") or "").lower() not in ign \
                    and not self._peaceful(rec):
                return True
        return False

    def on_room(self, state):
        """'Also here:' list after a room display."""
        if not state.view or not self.s.telnet.connected:
            return
        if getattr(self, "_party_relog", None) and self._party_relog_look(state):
            return
        fr = self.friends()
        bad = [m.lower() for m in (self.cfg.hangup_monsters or []) if m.strip()]
        if bad:
            for sh, rec in state.view.monsters:
                nm = ((rec or {}).get("name") or sh).lower()
                if nm in bad:
                    return self.hangup(f"{(rec or {}).get('name') or sh} showed up (your hang-up list)")
        for p in state.view.players:
            nm = p.split()[0].strip(".,")
            if not self.is_player(nm) or nm.lower() in fr:
                continue
            if self.cfg.hangup_on_player:
                return self.hangup(f"player seen: {nm}")
            if self.cfg.hangup_on_enemy and self.s.players.relationship(nm) == "Enemy":
                return self.hangup(f"enemy seen: {nm}")

    ESCAPE_WAIT = 4                                  # seconds for a sys goto to take us out before hanging up after all

    def _escaped_tell_leader(self):
        """Hunt 12-20 (live_pve), Omni party in the Dragon Nest 12-20 09:11: Tommy, then Dimebag, escaped by 'sys goto
        sil' and only told Miserable '@wait (resting)' / '@ok'. The game said nothing to Miserable (no "is no longer
        following you"), so it held for them, took the @ok as "ready", walked on alone into adolescent red dragons and
        died 4 min later — Tommy's @comeback only went when "You are no longer following" came. A following member
        that escaped asks the leader to come back for it straight away, as when the party breaks."""
        s, st = self.s, self.s.state
        try:
            x = s.bot.x
            if not getattr(self.cfg, "party_comeback", True) or not st.room:
                return
            # (party_sim3 12-20: not comeback.leading() — following someone is enough. The sys goto can take us out
            #  of the party ("You are no longer following Miserable.") while the list from the last 'par' still has
            #  the others, and an 'invite' we passed on for a member leaves _own_party set: either way leading()
            #  said we lead and the escaped follower never asked — live, omniv2 12-20 09:13: escaped, no @comeback
            #  until "You are no longer following Miserable." 2½ min later)
            leader = getattr(x, "_following", None)
            if not leader and getattr(x, "_own_party", False):
                return                               # (we lead: nobody to ask)
            if not leader and time.time() - (getattr(x, "_followed_t", 0) or 0) < 120:
                leader = getattr(x, "_followed", None)   # (review 12-20: just now — not a leader from hours ago: a
                #  solo escape sent '@comeback' to whoever we last followed, and its MudPilot left its loop for us)
            e_ = getattr(self, "_escape", None) or {}
            if not leader and e_.get("leader") and time.time() - e_.get("t", 0) < 120:
                # (review_f 12-20: following them when the escape went out. _followed_t is only refreshed when the
                #  tick gets to leader_watch — a long fight's heals/run come first — and the party-broke @comeback
                #  waits for this landing (comeback._escaping): a stale _followed_t sent no @comeback at all)
                leader = e_["leader"]
            if not leader or leader.lower() == (self.cfg.my_name or "").lower():
                return
            s.log(f"Comeback: escaped away from {leader} — asking them to come back for me")
            s.send(f"/{leader} @comeback {st.room[0]}/{st.room[1]}", from_bot=True)
            self.escape_told = (leader.lower(), tuple(st.room), time.time())
        except Exception:
            pass

    def _escaped(self, e) -> bool:
        """Out of the fight's room since the sys goto: the room tracker says another room — or (room not placed, e.g.
        a stock board with no 'pro') a room shown since the goto has another name (hunt 12-20 live_party)."""
        st = self.s.state
        if st.room and e.get("room") and tuple(st.room) != tuple(e["room"]):
            return True
        v = getattr(st, "view", None)
        nm = (getattr(v, "name", "") or "") if v else ""
        return bool(v and (v.t or 0) > e["t"] and nm and nm != "(dark)" and e.get("name") and nm != e["name"])

    def _sys_goto_escape(self, reason) -> bool:
        """Low HP on a realm with goto's (Settings → Moving → "This realm has goto's"): break off the fight and
        'sys goto sil' (the first of your goto's) instead of hanging up (Dan, 12-19). True = escaping, don't hang up.
        Still in the same room a few seconds later (the goto didn't take) = False: hang up after all."""
        cfg, st = self.cfg, self.s.state
        if not getattr(cfg, "sys_gotos", False) or not getattr(cfg, "sys_goto_escape", True):
            return False
        cmds = [c for c in re.split(r"[,\s]+", getattr(cfg, "sys_goto_cmds", "") or "") if c]
        if not cmds or not getattr(self.s, "_entered", True) or not self.s.telnet.connected:
            return False
        now = time.time()
        e = getattr(self, "_escape", None)
        if e and e.get("done") and "didn't get us out" in reason:
            return False
        if e and not e.get("done") and now - e["t"] < 30:
            if self._escaped(e):
                return True                          # (out already: whatever's still falling, it's not this room)
            if now - e["t"] < self.ESCAPE_WAIT:
                return True                          # (give the goto a moment to land)
            self.s.log(f"The sys goto didn't get us out — hanging up after all")
            return False
        v0 = getattr(st, "view", None)
        x_ = getattr(self.s.bot, "x", None)
        self._escape = {"t": now, "room": tuple(st.room) if st.room else None,
                        "name": (getattr(v0, "name", "") or "") if v0 else "",
                        # (review_f 12-20: who we follow as we go — the landing asks them to come back for us)
                        "leader": getattr(x_, "_following", None)}
        where = cmds[0]
        self.s.log(f"LOW HP — {reason}: breaking off the fight and 'sys goto {where}' instead of hanging up")
        if hasattr(self.s, "timeline"):
            self.s.timeline.event("escape", reason)
        self.s.on_alert(f"Escaped with sys goto {where}: {reason}")
        self.s.notify.send("hangup", f"Escaped (sys goto {where}) instead of hanging up: {reason}")
        try:
            self.s.bot.stop(f"Escaped by sys goto {where} ({reason}) — rest up, then Rego")
        except Exception:
            pass
        self._arm_auto_rego(now)
        self.s.send("break")
        self.s.send(f"sys goto {where}")
        # (hunt 12-20 live_party: a sys goto moves you without showing the new room — Tommy's took him to the temple
        #  five times in two days, but with no room on screen 4 s later it read as 'didn't get us out' and hung up,
        #  once for 4½ hours. Look, so the room we landed in shows)
        self.s.send(self.s.look_cmd())
        return True

    # ------------------------------------------------------------ carry on by itself after our own escape
    # (DECISIONS_1220 #2, Dan OK'd: omniv1 12-20 escaped by sys goto at 05:04, then sat stopped at full HP/mana for ~3 h
    #  — "rest up, then Rego", and nobody was there to Rego.) Once rested, and the party that was with us is back in
    #  (or comeback_wait_mins have gone by), it Regos by itself. Not after your Stop / a move you typed / a hang-up,
    #  nor when something else has been started since; a follower's escape is its leader's @comeback, not a trip.
    AUTO_REGO_PAR_SECS = 20          # while waiting on members: 'par' this often (the list from before the goto is stale)
    AUTO_REGO_NOT_OUT_SECS = 60      # the goto never got us out of the fight's room: nothing to carry on from

    def _arm_auto_rego(self, now):
        try:
            bot, st = self.s.bot, self.s.state
            r = getattr(bot, "resume", None)
            e = getattr(self, "_escape", None) or {}
            if not r or e.get("leader") or getattr(getattr(bot, "x", None), "_following", None):
                self._auto_rego = None
                return
            me = (self.cfg.my_name or "").split()
            me = me[0].lower() if me else ""
            members = [n for n in (st.party or {}) if n.lower() != me]
            self._auto_rego = {"t": now, "resume": r, "members": members, "out": False, "par": 0.0, "inv": {},
                               "said": False}
        except Exception:
            self._auto_rego = None

    def _auto_rego_cancel(self, why=""):
        if why:
            self.s.log(f"Escape: not carrying on by itself — {why}")
        self._auto_rego = None

    def _auto_rego_rested(self) -> bool:
        st, cfg = self.s.state, self.cfg
        if not st.max_hp or st.hp is None:
            return False
        if st.hp_pct() < min(100, max(int(cfg.rest_until_hp or 0), int(cfg.rest_below_hp or 0))):
            return False
        if st.max_ma and (cfg.rest_below_ma or 0) and \
                (st.ma is None or st.ma_pct() < min(100, int(cfg.rest_until_ma or 0))):
            return False
        return True

    def _auto_rego_tick(self):
        ar = getattr(self, "_auto_rego", None)
        if not ar:
            return
        s, st, cfg, now = self.s, self.s.state, self.cfg, time.time()
        bot = s.bot
        if not s.telnet.connected or now < (self.hung_up_until or 0):
            return self._auto_rego_cancel()          # hung up / dropped: the reconnect's own carry-on, not this
        if (getattr(bot, "_user_stop_at", 0) or 0) > ar["t"]:
            return self._auto_rego_cancel("you stopped it")
        if (getattr(bot, "_user_moved_at", 0) or 0) > ar["t"]:
            return self._auto_rego_cancel("you moved by hand")
        if bot.walking or getattr(bot, "resume", None) is not ar["resume"]:
            return self._auto_rego_cancel()          # Rego'd already, or something else started / stopped since
        e = getattr(self, "_escape", None) or {}
        if not ar["out"]:
            if e and e.get("t", 0) >= ar["t"] and self._escaped(e):
                ar["out"] = True
            elif now - ar["t"] > self.AUTO_REGO_NOT_OUT_SECS:
                return self._auto_rego_cancel("the sys goto didn't take us out of that room")
            return
        tgt = ar["resume"].get("target")
        if tgt and e.get("room") and tuple(tgt) == tuple(e["room"]):
            # the Go to ends in the very room that nearly killed us: that's your call
            return self._auto_rego_cancel("the Go to ends in the room we escaped from — Rego when you're ready")
        if getattr(cfg, "hands_off", False) or st.in_combat or getattr(bot, "_planning", False):
            return
        if not self._auto_rego_rested():
            return
        missing = []
        if ar["members"]:
            party = st.party or {}
            back = {n.lower() for n, rec in party.items() if (rec or {}).get("t", 0) > ar["t"]}
            missing = [n for n in ar["members"] if n.lower() not in back]
            lim = float(cfg.comeback_wait_mins or 5) * 60
            if missing and now - ar["t"] < lim:
                if now - ar["par"] >= self.AUTO_REGO_PAR_SECS:
                    ar["par"] = now
                    s.send("par", from_bot=True)
                cb = getattr(s, "comeback", None)
                tp_on = bool(cb and cb.teleport_active())
                v = st.view
                here = {p.split()[0].strip(".,").lower() for p in ((v.players if v else None) or []) if p.split()}
                for n in missing:
                    if not tp_on and n.lower() in here and now - ar["inv"].get(n, 0) > 15:
                        ar["inv"][n] = now
                        s.send(f"invite {n}", from_bot=True)
                if not ar["said"]:
                    ar["said"] = True
                    s.log(f"Escape: rested — waiting for {', '.join(missing)} to be back in the party before carrying "
                          f"on (up to {cfg.comeback_wait_mins:g} min)")
                return
        self._auto_rego = None
        hp = f"HP {st.hp_pct():.0f}%" + (f", mana {st.ma_pct():.0f}%" if st.max_ma else "")
        gone = f"; {', '.join(missing)} didn't come back in {cfg.comeback_wait_mins:g} min" if missing else ""
        who = "the party's back — " if ar["members"] and not missing else ""
        s.log(f"Escape: rested ({hp}){gone} — {who}carrying on by itself, as if Rego was pressed")
        try:
            bot.rego()
        except Exception as ex:
            s.log(f"Escape: Rego failed ({ex})")

    def hangup(self, reason: str, manual: bool = False):
        cfg = self.cfg
        hands = bool(getattr(cfg, "hands_off", False))
        if (getattr(cfg, "no_hang", False) or hands) and not manual:
            # pMUD's NoHang: one switch over every automatic hang-up (a boss, a quest step, a corpse run). Hands off
            # (or MegaMUD's @auto-all off) means it too — you're at the keys (Dan, 12-14: "hands off should also
            # disable hangs")
            sw = "NoHang" if getattr(cfg, "no_hang", False) else "Hands off"
            now = time.time()
            if now - getattr(self, "_nohang_said", 0) > 30:
                self._nohang_said = now
                self.s.log(f"Would hang up — {reason} — but {sw} is on")
                self.s.on_alert(f"{sw} is on — NOT hanging up: {reason}")
                self.s.notify.send("hangup", f"{sw} on — stayed in: {reason}")
            self._pvp_hang = None
            return None
        if reason.startswith("HP") and not manual and self._sys_goto_escape(reason):
            return None
        self.last_reason = reason
        self.s.log(f"HANGING UP — {reason}")
        if hasattr(self.s, "timeline"):
            self.s.timeline.event("hangup", reason)
        self.s.on_alert(f"Hung up: {reason}")
        self.s.notify.send("hangup", f"Hung up: {reason}")
        if reason.lower().startswith("pvp") and cfg.pvp_tell_party:
            # pMUD: tell the party before going — a MegaMUD partner doesn't get your phone alert
            room = self.s.state.room
            where = f" at {room[0]}/{room[1]}" if room else ""
            me = (cfg.my_name or "").lower()
            for n in list(self.s.state.party)[:6]:
                if n.lower() != me:
                    try:
                        self.s.telnet.send_line(f"/{n} *Attacked*{where} — {reason[5:60]} — hanging up!")
                    except Exception:
                        pass
        me_ = (cfg.my_name or "").lower()
        in_party = any(n.lower() != me_ for n in (self.s.state.party or {}))
        self.s.remember_party()
        self.s.bot.stop(f"Hung up ({reason})")
        self.s.end_chase("hung up")
        self.s.telnet.close()
        self.s.show_down(f"HUNG UP — {reason}")
        if self.is_pvp_reason(reason) and not manual:
            # 0.8.224 (Dan): NEVER back in by itself after a PvP hang-up — not with Relog instead of hanging, not
            # after Stay offline N minutes
            self.s.hold_realm = True
            self.s._want_connected = False
            self.hung_up_until = float("inf")
            self._party_relog = None
            return
        if reason.startswith("HP") and not manual and in_party and getattr(cfg, "page_back_first", False):
            # (Dan, 12-15) Settings > Remote "go straight to waiting": reconnect now and sit at the menu until a
            # party member pages us back in (their auto bring-back does it once the room's clear) - no looks
            try:
                if self.s.pageback.wait(reason):
                    self._party_relog = None
                    return
            except Exception:
                pass
        pr = getattr(self, "_party_relog", None)
        if pr and time.time() - pr.get("t", 0) > 600:
            pr = self._party_relog = None        # (an old one: this is a new bout)
        if reason.startswith("HP") and not manual and (in_party or pr):
            # 0.8.224 (Dan): a low-HP hang-up in a party — the party may well finish the fight (Miserable hung up
            # just as the last stonecap shattered and sat at the menu 3 h 45 min). Back in after a minute to look:
            # monsters still in the room = hang up again at once; twice at most, then offline for good
            n = (pr or {}).get("n", 0)
            if n < self.PARTY_RELOG_TRIES:
                self._party_relog = {"n": n + 1, "t": time.time(), "looked": False}
                self.s.hold_realm = False
                self.s._want_connected = True
                self.hung_up_until = time.time() + self.PARTY_RELOG_SECS
                self.s._closed_at = time.time() + self.PARTY_RELOG_SECS - cfg.reconnect_delay
                self.s._closed_at_kept_until = time.time() + 10
                self.s.log(f"Low-HP hang-up in a party — back in {self.PARTY_RELOG_SECS} s to see whether the party "
                           f"cleared the room (try {n + 1} of {self.PARTY_RELOG_TRIES}); monsters still there = "
                           "straight back out")
                return
            self._party_relog = None
            try:
                if self.s.pageback.wait(reason):
                    return                       # at the menu: a party member may page us back in (pageback.py)
            except Exception:
                pass
            self.s.hold_realm = True
            self.s._want_connected = False
            self.hung_up_until = float("inf")
            self.s.log(f"Low-HP hang-up again after {self.PARTY_RELOG_TRIES} looks — staying offline until you "
                       "come back in yourself")
            return
        if not cfg.relog_instead_of_hang and float(cfg.hangup_stay_offline or 0) <= 0:
            # next connect waits at the MajorMUD menu for you. Not with "Stay offline N minutes" set: that's you
            # saying come back in after N minutes (2026-11-18: it reconnected and sat at the menu instead, so the
            # setting did nothing — Evolution stood offline all night after a low-HP hang-up)
            self.s.hold_realm = True
        if cfg.relog_instead_of_hang and reason.startswith("HP") and getattr(cfg, "stop_on_danger", True):
            # pMUD's Stop on Danger: relogging straight back in at low HP walks back into what nearly killed you
            self.s.hold_realm = True
            self.s.log("Low-HP hang-up: not relogging by itself (Stop on danger) — go back in when it's safe")
        elif cfg.relog_instead_of_hang:
            self.hung_up_until = time.time() + 5        # straight back in
            self.s._want_connected = True
            self.s._closed_at = time.time() - cfg.reconnect_delay + 5
            # (0.8.201, bug hunt: the reader thread's "closed" lands after this and reset _closed_at to now, so the
            #  5 s relog waited a full reconnect_delay — keep the time set here)
            self.s._closed_at_kept_until = time.time() + 10
            self.s.log("Relogging in 5 s (Relog instead of hanging is on)")
            return
        mins = float(cfg.hangup_stay_offline or 0)
        self.hung_up_until = time.time() + mins * 60 if mins > 0 else float("inf")
        if mins <= 0:
            self.s._want_connected = False       # stay down until you reconnect
        else:
            self.s._closed_at = time.time() + mins * 60 - cfg.reconnect_delay
            self.s._closed_at_kept_until = time.time() + 10     # (0.8.201, bug hunt: as above)

    PARTY_RELOG_SECS = 60
    PARTY_RELOG_TRIES = 2

    @staticmethod
    def is_pvp_reason(reason) -> bool:
        r = (reason or "").lower()
        return r.startswith(("pvp", "attacked by", "player seen", "enemy seen"))

    def _party_relog_dark(self) -> bool:
        """Log review 12-13 (omni crew, 14:05, White Corridor 15/256): back in after a party low-HP hang-up to a pitch-black
        room — a dark room is never shown, so the 'monsters still here?' look below never ran, the low-HP check was
        disarmed for the relog, and the bot attacked a nanati bladesman at 11% HP and died. Can't see the room while
        that's still undecided: treat it as 'still here' and go out again (the relog cap still applies)."""
        pr = getattr(self, "_party_relog", None)
        st = self.s.state
        if not pr or pr.get("looked") or not self.s.telnet.connected or not getattr(self.s, "_entered", False):
            return False
        v = getattr(st, "view", None)
        if v is None or v.name not in ("(dark)", "(blind)"):
            return False
        if (v.t or 0) < (pr.get("t") or 0):
            return False                              # a view from before the hang-up
        pr["looked"] = True
        return bool(self.hangup("HP: back in to a room too dark to see — the monsters may still be there") or True)

    def _peaceful(self, rec) -> bool:
        """A townsfolk NPC that won't start a fight: good or neutral alignment, not one you marked Enemy (12-19, Dan:
        back in after a low-HP hang-up at the Temple Healer — 'wounded messenger, healer still here' hung up again).
        An unknown monster is never peaceful."""
        if not rec or rec.get("align") is None:
            return False
        bot = getattr(self.s, "bot", None)
        try:
            from .gamerules import eff
            if eff(self.cfg, "monster_attitude").get((rec.get("name") or "").lower()) == "enemy":
                return False
            al = int(rec.get("align") or 0)
            return bool(bot) and (al in bot.GOOD_ALIGNS or al in bot.NEUTRAL_ALIGNS)
        except Exception:
            return False

    def _party_relog_look(self, state) -> bool:
        """Back in after a party low-HP hang-up: the first room display decides — monsters still here: out again."""
        pr = getattr(self, "_party_relog", None)
        if not pr or pr.get("looked") or not state.view:
            return False
        pr["looked"] = True
        # (0.8.225, #9: not monsters on your ignore list — any other one can still hurt you)
        ign = {x.strip().lower() for x in (getattr(self.cfg, "ignore_mobs", None) or []) if x.strip()}
        mobs = [sh for sh, rec in (state.view.monsters or [])
                if sh.lower() not in ign and ((rec or {}).get("name") or "").lower() not in ign
                and not self._peaceful(rec)]
        if mobs:
            return bool(self.hangup(f"HP: {', '.join(mobs[:3])} still here after the relog") or True)
        pr["clear"] = True                       # (0.8.224.2, review: kept — a clear room isn't a new bout; only
                                                 #  10 minutes ends it, so it's twice at most, as it says)
        self.s.log("Back in after the low-HP hang-up — the room's clear")
        return False

    def may_reconnect(self) -> bool:
        return time.time() >= self.hung_up_until
