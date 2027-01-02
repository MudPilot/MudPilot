"""Party comeback: nobody gets left behind.

Like pMUD's party cohort. You lead and walk a loop:
  * A member drops ("Revolution just disconnected!!!" / "just left the Realm."): the loop pauses
    where you are and waits for them (Party tab: up to N minutes, then carries on without them).
  * They log back in ("Revolution just entered the Realm."), or a member stopped following but is
    still around ("Revolution is no longer following you."): MudPilot telepaths them @where, walks
    to the room they answer with, invites them again (they get the @join), then goes back to the loop.
You follow someone and the party breaks without you leaving it: you telepath the leader
"@comeback <your room>", and their MudPilot walks to you (MegaMUD leaders ignore it harmlessly).
"""
from __future__ import annotations

import re
import time

DISC_RE = re.compile(r"^([A-Z][a-z]+) just (?:disconnected!*|left the Realm\.?)\s*$")
BACK_RE = re.compile(r"^([A-Z][a-z]+) just entered the Realm\.?\s*$")
NOT_HERE_RE = re.compile(r"^You don't see (\w+) here[.!]?\s*$", re.I)   # (Omni says "here!")
UNFOLLOW_RE = re.compile(r"^([A-Z][a-z]+) is no longer following you\.?\s*$")
REMOVED_RE = re.compile(r"^([A-Z][a-z]+) has been removed from your followers\.?\s*$")   # you typed 'uninvite X'
JOINED_RE = re.compile(r"^([A-Z][a-z]+) (?:started to follow|is now following) you\b")
FOLLOWING_RE = re.compile(r"^You are now following ([A-Z][a-z]+)\b")
LEFT_LEADER_RE = re.compile(r"^(?:You are no longer following ([A-Z][a-z]+)|Your party has been disbanded)\.?", re.I)
ARRIVE_RE = re.compile(r"^([A-Z][a-z]+) (?:walks|strides|moves|runs|sneaks|steps|wanders|limps) into the room\b")
WHERE_RE = re.compile(r"map\s+(\d{1,3})\s+room\s+(\d{1,5})|(?<![\d/])(\d{1,3})\s*/\s*(\d{1,5})(?![\d/])", re.I)


class Comeback:
    def __init__(self, session):
        self.s = session
        self.missing: dict = {}     # name -> {"t", "why"}
        self.fetch = None           # {"name", "asked", "room", "back", "phase", "t"}
        self._self_left = 0.0
        self.away: dict = {}        # name -> when they @stop'd us (a restart): they come back here, don't go looking
        self.rego_when_back = None  # (who, when): an @rego held until everyone away for a restart is back
        self.dismissed: dict = {}   # name (lower) -> when you uninvited them: not waited for, fetched or brought through

    AWAY_SECS = 15 * 60
    SCATTER_HOLD_SECS = 30      # a scattered member's @where answer: the walk waits this long at most (0.8.222)
    STILL_HERE_SECS = 120       # @stop'd but still in the party and following after this: they never left (0.8.222)

    DISMISS_SECS = 6 * 3600

    def is_dismissed(self, name) -> bool:
        """0.8.227.12 (Dan: "i just kicked phrixas and deacon from the party and sent them back looping. Mudpilot was
        trying to wait for deacon to come back"): you uninvited them — on purpose. Until they follow you again (or
        you invite them), nothing waits for them, fetches them or answers their @comeback."""
        t = self.dismissed.get((name or "").lower())
        return bool(t) and time.time() - t < self.DISMISS_SECS

    def dismiss(self, name, why=None, quiet=False):
        key = (name or "").lower()
        if not key:
            return
        self.dismissed[key] = time.time()
        for d in (self.missing,):
            for n in [n for n in d if n.lower() == key]:
                d.pop(n, None)
        q = getattr(self, "queued", None)
        if q:
            self.queued = [n for n in q if n.lower() != key]
        b = self.s.bot
        bb = getattr(b, "_bring", None)
        if bb:
            bb["names"] = [n for n in bb.get("names", []) if n.lower() != key]
            if not bb["names"]:
                b._bring = None
        f = self.fetch
        if f and (f.get("name") or "").lower() == key:
            if b.walking and b.path and b.path.title.startswith("Go to "):
                b.stop(f"Not fetching {name} — {why or 'you uninvited them'}")
            self._finish()
        if quiet:
            return
        self.s.log(f"Comeback: {f'{name} {why}' if why else f'you uninvited {name}'} — not waiting for them or going "
                   f"to get them")

    def undismiss(self, name):
        self.dismissed.pop((name or "").lower(), None)

    def recent_members(self) -> set:
        """Lower-case names of everyone who's been with us lately: the party now, the last party seen, whoever a
        teleport / portal / break left behind and whoever we're waiting for or going after."""
        out = set(self.s.state.party or {}) | set(self._last_members or []) | set(self.missing)
        out |= set((getattr(self, "teleport", None) or {}).get("members", []) or [])
        out |= set(getattr(self, "queued", None) or [])
        if (self.fetch or {}).get("name"):
            out.add(self.fetch["name"])
        try:
            out |= set(self.s.bot.waiting_names())
        except Exception:
            pass
        me = (self.cfg.my_name or "").lower()
        return {n.lower() for n in out if n and n.lower() != me}

    def solo(self):
        """You disbanded on purpose (Dan, 12-23: "need a better way to cleanly break up the party so i can run off
        solo"): every member is let go — nobody waited for, fetched, brought through or told to come to us, and their
        @comeback is ignored — until you invite them again or they follow you."""
        names = sorted(self.recent_members())
        self.teleport = None
        b = self.s.bot
        b._bring = None
        jw = getattr(self.s, "_join_watch", None)
        if jw:
            jw.clear()
        x = getattr(b, "x", None)
        if x is not None:
            x.waiting_on, x._wait_since = [], 0.0
        if getattr(b, "_downed", None):
            b._downed.clear()
        for n in names:
            self.dismiss(n, "disbanded", quiet=True)     # (one line for the lot, below)
        self._last_members = []
        if names:
            self.s.log(f"Going solo: not waiting for, fetching or regrouping with {', '.join(names)} until you invite "
                       f"them again")

    def note_typed(self, cmd):
        """You typed 'invite X': they're wanted again (whoever 'X' turns out to be — a prefix, as the game takes)."""
        u = re.match(r"^\s*uninvite\s+(\w+)", cmd or "", re.I)
        if u:
            # (Dan, 12-10: a vortex had split the party, he typed 'uninvite rage' / 'uninvite jade' — the game says
            #  nothing for someone not in the party, so it never counted and we kept waiting for them to come through)
            frag = u.group(1).lower()
            try:
                names = list(self.s.bot.waiting_names())
            except Exception:
                names = []
            names += list(self.s.state.party or {}) + list(self.missing)
            for n in dict.fromkeys(names):
                if n.lower().startswith(frag) and not self.is_dismissed(n):
                    self.dismiss(n)
            return
        m = re.match(r"^\s*invite\s+(\w+)", cmd or "", re.I)
        if m:
            frag = m.group(1).lower()
            for n in [n for n in self.dismissed if n.startswith(frag)]:
                self.dismissed.pop(n, None)

    def offline(self, name) -> bool:
        """Their "just disconnected!!!" / "just left the Realm." came and they haven't been seen back in the party:
        nobody asks them @have, buys them a raft or waits for them to come through (live 12-20 10:35-10:39)."""
        m = next((v for k, v in self.missing.items() if k.lower() == (name or "").lower()), None)
        return bool(m) and m.get("why") == "dropped"

    def stepped_away(self, name) -> bool:
        t = self.away.get((name or "").lower())
        return bool(t) and time.time() - t < self.AWAY_SECS

    @property
    def cfg(self):
        return self.s.settings

    def reset(self, why=""):
        self.missing, self.fetch = {}, None
        self.queued = []

    def leading(self) -> bool:
        x = self.s.bot.x
        return bool(getattr(x, "_own_party", False)) or (bool(self.s.state.party) and not getattr(x, "_following", None))

    # ------------------------------------------------------------ lines
    _last_members: list = []
    MEMBER_RECENT = 15 * 60

    def was_member(self, name) -> bool:
        """In our party within the last 15 minutes (par / follow lines)."""
        t = (getattr(self, "_seen_member", None) or {}).get((name or "").lower(), 0)
        return time.time() - t < self.MEMBER_RECENT

    def left_behind(self, name, why, in_party=False) -> bool:
        """A member who was with us a minute ago and didn't make it through a party step (a toll they couldn't pay, a
        door, a teleport) says so — '@mpsync toll', an @wait from outside the party. Leading: hold the walk and go
        back for them, as for a member who stopped following. 12-14: a follower with no money stuck at the Silvermere
        toll gate; the leader said "giving them gold when we're together", dropped their three @waits as "not in the
        party any more" and walked to the loop — they sat at the gate 20 minutes."""
        b = self.s.bot
        if not name or not self.cfg.party_comeback or not self.leading() or self.is_dismissed(name) or \
                self.stepped_away(name) or self._here(name) or self._training(name):
            return False
        partied = any(n.lower() == name.lower() for n in (self.s.state.party or {}))
        # (12-20, Dan: a follower who died had no cash and couldn't pay the 5-gold Silvermere toll; it was still in the
        #  party — not following — so this said no and the party walked on 2 minutes before its @wait. A toll they
        #  couldn't pay means they're on the far side of the gate either way: in_party=True still goes back for them)
        if (partied and not in_party) or not (partied or self.was_member(name)):
            return False
        f = self.fetch
        if f and (f.get("name") or "").lower() == name.lower():
            return True                              # already going for them
        if not (b.walking or b.path or f):
            return False
        if f:
            self.missing.setdefault(name, {"t": time.time(), "why": "left behind", "in_party": partied})
            q = self.__dict__.setdefault("queued", [])
            if name not in q:
                q.append(name)
            self.s.log(f"Comeback: {name} {why} — fetching them after {f['name']}")
            return True
        self.missing[name] = {"t": time.time(), "why": "left behind"}
        self.s.log(f"Comeback: {name} {why} — holding the walk and going back for them")
        self._ask_where(name)
        if partied and self.fetch:
            self.fetch["no_invite"] = True           # still in the party: walk to them, no invite
        return True

    PARTY_MOVE_SECS = 20

    def note_sent(self, cmd):
        if re.match(r"^\s*(?:leave|disband|follow|join)\b", cmd or "", re.I):
            # we left on purpose: no @comeback — and after a disband you meant, none for the whole regroup pause
            # (0.8.224, Dan; the checks are 'more than 10 s since')
            old_ = self._self_left
            self._self_left = max(time.time(), getattr(self.s, "_party_hold_until", 0) - 10)
            if re.match(r"^\s*join\b", cmd, re.I) and getattr(self, "_party_move_left", None) == old_ and \
                    old_ > time.time() - 10 and getattr(self, "_party_move_broke", False):
                # (review_f 12-20: re-joining the leader after an '@party' crossing broke the party — still that
                #  crossing's window, so its "You are now following X." ends it; the join used to start a new one)
                self._party_move_left = self._self_left
        elif re.match(r"^\s*\.?\s*@party\s+\S", cmd or "", re.I):
            self.party_move()                        # the leader takes the party through: '@party go hole'

    def party_move(self):
        """'@party go hole': everyone goes through and the party breaks on the way — that's expected. For a while
        nobody sends @comeback and nobody walks back for anybody; they regroup on the other side (Dan, 2026-10-30:
        Revolution went hole, Buddy and Evolution @comeback'd him and he walked back down for them)."""
        self._self_left = time.time() + self.PARTY_MOVE_SECS - 10   # (checks are 'more than 10 s since')
        self._party_move_left = self._self_left    # (ended early once we follow again — see feed_line)
        self._party_move_broke = False

    def moving_together(self) -> bool:
        return time.time() - self._self_left < 10

    # ------------------------------------------------------------ our own teleport (a token / sys goto)
    # 12-12 report (a leader typed 'use silverm' — gryphon to the Pier — the party broke, the member's MudPilot sent
    # '@comeback 2/10111' and the leader walked 364 steps back for them). Dan: after MudPilot (or you) uses a token or
    # 'sys goto', @comeback from the members is ignored — the leader stays where it landed. Members in the room are
    # told '@party use <token>' first (MudPilot / MegaMUD followers do it too); anyone who doesn't make it is
    # telepathed where we are ("come to me") and walks there; each is invited back in when they turn up.
    TELEPORT_SECS = 300          # the window: @comeback ignored, members come to us
    TELEPORT_TELL_SECS = 12      # after landing: members not here yet get the "come to me" telepath
    TELEPORT_NOTE_RE = re.compile(r"\bteleported\b.*\bcome to me\b", re.I)

    def teleport_cmd(self, cmd) -> str:
        """'use silverm' → 'token of Silvermere'; 'sys goto sil' → 'sys goto sil'; '' = not a teleport."""
        c = (cmd or "").strip().lstrip(".").strip()
        m = re.match(r"^sys\s+goto\s+(\w+)\s*$", c, re.I)
        if m:
            return f"sys goto {m.group(1).lower()}"
        w = self.s.world
        try:
            name = w.limited_use_item(c, single=False)
        except Exception:
            return ""
        if not name:
            return ""
        try:
            from .tokens import token_table
            names = {v["name"].lower() for v in token_table(w).values()}
        except Exception:
            names = set()
        names |= {str(k).lower() for k in (getattr(self.cfg, "route_token_dest", None) or {})}
        return name if name.lower() in names else ""

    def before_send(self, cmd):
        """Session.send, just before a command goes out: our own teleport while leading a party."""
        what = self.teleport_cmd(cmd)
        if not what:
            return
        st = self.s.state
        me = (self.cfg.my_name or "").lower()
        others = [n for n in (st.party or {}) if n.lower() != me]
        if not others or not self.leading():
            return
        now = time.time()
        tp = getattr(self, "teleport", None)
        if tp and now - tp["t"] < 10 and tp["what"] == what:
            return                                   # (the same use again a moment later: the members were told)
        self.teleport = {"t": now, "what": what, "from": tuple(st.room) if st.room else None, "seq": st.view_seq,
                         "members": others, "gone": set(), "told": {}, "invited": {}, "said": set(), "landed": None}
        here = [n for n in others if self._here(n)]
        if here and getattr(self.cfg, "party_teleport_bring", True):
            self.s.send(f"@party {what if what.startswith('sys ') else 'use ' + what.lower()}", from_bot=True)
        self.s.log(f"Teleporting ({what}) with the party — not walking back for anyone; "
                   + (f"{', '.join(here)} told to use it too, " if here and getattr(self.cfg, "party_teleport_bring",
                                                                                     True) else "")
                   + "anyone who doesn't make it comes to us and is invited back")

    def teleport_active(self) -> bool:
        tp = getattr(self, "teleport", None)
        if not tp:
            return False
        if time.time() - tp["t"] > self.TELEPORT_SECS:
            self.teleport = None
            return False
        return True

    def _teleport_member(self, name):
        tp = getattr(self, "teleport", None)
        return next((n for n in (tp or {}).get("members", []) if n.lower() == (name or "").lower()), None)

    def teleport_left(self, name, why="left the party") -> bool:
        """A member broke off because of our teleport: no fetching — they come to us."""
        if not self.teleport_active():
            return False
        n = self._teleport_member(name)
        if not n:
            return False
        tp = self.teleport
        tp["gone"].add(n)
        if n not in tp["said"]:
            tp["said"].add(n)
            self.s.log(f"Comeback: {n} {why} — we teleported ({tp['what']}) on purpose, so not walking back for "
                       f"them; they come to us and get invited back")
        return True

    def after_teleport(self, name) -> bool:
        """remote.c_comeback: their @comeback right after our own teleport — ignored; told where we are instead."""
        if not self.teleport_left(name, "sent @comeback"):
            return False
        n = self._teleport_member(name)
        self.teleport["told"].pop(n, None)          # (tell them where we are — as soon as we've landed)
        self.teleport.setdefault("asked", set()).add(n)
        return True

    def _teleport_tick(self):
        if not self.teleport_active():
            return
        tp, st, now = self.teleport, self.s.state, time.time()
        if tp["landed"] is None and st.room and tuple(st.room) != tp["from"] and st.view_seq != tp["seq"]:
            tp["landed"] = now
        since = tp["landed"] if tp["landed"] is not None else tp["t"] + 20     # (didn't go: tell them where we are)
        party = st.party or {}
        for n in sorted(tp["gone"]):
            if any(p.lower() == n.lower() and (rec or {}).get("t", 0) > tp["t"] for p, rec in party.items()):
                tp["gone"].discard(n)
                self.s.log(f"Comeback: {n} is back in the party after the teleport")
                continue
            if tp["landed"] is not None and self._here(n):
                if now - tp["invited"].get(n, 0) > 15:
                    tp["invited"][n] = now
                    self.s.send(f"invite {n}", from_bot=True)
                continue
            room = st.room
            wait = 0 if n in tp.get("asked", ()) and tp["landed"] is not None else self.TELEPORT_TELL_SECS
            if room and now >= since + wait and n not in tp["told"]:      # (once; again after another @comeback)
                tp["told"][n] = now
                r = self.s.world.room(tuple(room))
                self.s.send(f"/{n} {{teleported - come to me: {r.name if r else 'here'} - map {room[0]} room "
                            f"{room[1]}}}", from_bot=True)
        if tp["landed"] is not None and not tp["gone"] and now - tp["landed"] > 30:
            self.teleport = None                     # everyone's back (or nobody left): window over

    def teleport_note(self, sender, msg) -> bool:
        """Following: our (just broken-off) leader telepathed '{teleported - come to me: … map 1 room 1813}' — walk
        there, then ask to be invited back (session._rejoin)."""
        if not self.TELEPORT_NOTE_RE.search(msg or ""):
            return False
        now = time.time()
        rj = getattr(self.s, "_rejoin", None) or {}
        ll = getattr(self, "_left_leader", None)
        if self.leading():
            # (live 12-20 15:56: the leader's note comes ~0.5 s after the break, before the next 'par' empties our
            #  party list — with nobody followed that looked like leading and both members stayed in the trap room
            #  asking a leader who never comes back after its own teleport. Only our own party counts as leading then)
            just_left = ll and now - ll[1] < 60 and (ll[0] or "").lower() == (sender or "").lower()
            if not just_left or getattr(self.s.bot.x, "_own_party", False):
                return False
        known = {(rj.get("leader") or "").lower(), (getattr(self.s.bot.x, "_followed", None) or "").lower(),
                 (getattr(self.s.bot.x, "_following", None) or "").lower()}
        if ll and now - ll[1] < 600:
            known.add((ll[0] or "").lower())
        if sender.lower() not in known - {""}:
            return False                             # only the leader we were just following
        m = WHERE_RE.search(msg)
        room = (int(m.group(1) or m.group(3)), int(m.group(2) or m.group(4))) if m else None
        if not room or not self.s.world.room(room):
            return False
        if (rj.get("leader") or "").lower() != sender.lower():
            self.s._rejoin = {"leader": sender, "t": now, "asked": now - 15, "tries": 0, "joined": False,
                              "ask_first": True, "no_rego": True, "went": now}
        else:
            rj["went"] = now
        here = tuple(self.s.state.room or ())
        if here == room or (not here and self._here(sender)):
            # already there: the rejoin asks for the invite. (Only by the room list when we don't know our room: they
            # just told us where they landed, and the room we last looked at still lists them from before they
            # teleported out — live 12-20 15:56, the leader still in the trap room's 'Also here:')
            return True
        self.s.log(f"Comeback: {sender} teleported to {room[0]}/{room[1]} — walking there to rejoin")
        self._ask_where(sender, ask=False)
        self.fetch["no_invite"] = True
        self.fetch["summoned"] = True                # (they asked us to come: the one time a follower goes to them)
        self.answer(sender, msg)
        return True

    def _training(self, name=None) -> bool:
        """0.8.200 auto-train: training is a realm excursion ("X just left the Realm." … "just entered the Realm."),
        drops a follower from the party and disbands the leader's. On a training trip that's expected: the trip
        re-invites everyone itself, so comeback leaves it alone."""
        tr = getattr(self.s, "training", None)
        if tr is None:
            return False
        if name is None:
            return tr.leader_trip_on() or tr.holding_comeback()
        return tr.expects(name)

    def feed_line(self, text: str):
        t = text.strip()
        mu0 = UNFOLLOW_RE.match(t) or DISC_RE.match(t) or REMOVED_RE.match(t)
        if mu0:
            # (a line said why they're gone: not a silent drop — _silent_drop_check)
            self.__dict__.setdefault("_unfollow_seen", {})[mu0.group(1).lower()] = time.time()
        mr = REMOVED_RE.match(t)
        if mr:
            self.dismiss(mr.group(1))
            return
        mj_ = JOINED_RE.match(t)
        if mj_:
            self.undismiss(mj_.group(1))              # following again: back to normal
            self._home_member_back(mj_.group(1))
        if LEFT_LEADER_RE.match(t):
            self._party_move_broke = True             # (the crossing broke the party: a 'now following' after it ends it)
        mf = FOLLOWING_RE.match(t)
        if mf:
            self.undismiss(mf.group(1))               # (a follower let its leader go on a disband: following again)
            self._note_joined(mf.group(1))
            if getattr(self, "_party_move_left", None) == self._self_left and self._self_left > time.time() - 10 \
                    and getattr(self, "_party_move_broke", False):
                # (party_sim3 12-20: through with the party and following again — that crossing's regroup is over.
                #  Left open, a member dropped from the party a few seconds into the next loop lap read it as the
                #  crossing's: no @comeback, never fetched, for good)
                self._self_left = time.time() - 11
        mj = re.match(r"^(\w+) (?:started to follow|is now following) you\b", t)
        if mj:
            # (ahead of the party_comeback check — 0.8.221, bug hunt: c_rego holds an @rego here whatever that switch
            # says, and with it off nothing ever let it go, so the leader stood there for good)
            self.away.pop(mj.group(1).lower(), None)   # back with us: the restart's over
            rw = self.rego_when_back
            if not any(self.stepped_away(n) for n in list(self.away)):
                self.restart_names = None
            if rw and not any(self.stepped_away(n) for n in list(self.away)):
                self.rego_when_back = None
                if time.time() - rw[1] < self.AWAY_SECS and not self.s.bot.walking:
                    self.s.log(f"Everyone's back — carrying on ({rw[0]}'s @rego)")
                    self.s.bot.rego()
        ml_ = LEFT_LEADER_RE.match(t)
        if ml_ and not self.leading():
            # (who we were following: their "teleported - come to me" telepath is believed — teleport_note)
            self._left_leader = (ml_.group(1) or getattr(self.s.bot.x, "_followed", None), time.time())
        if self.teleport_active():
            # our own token / sys goto broke the party: nobody's fetched, they come to us (12-12 report)
            mu_ = UNFOLLOW_RE.match(t)
            if mu_ and self.teleport_left(mu_.group(1), "stopped following"):
                return
            if re.match(r"^your party has been disbanded", t, re.I):
                for n in list(self.teleport["members"]):
                    self.teleport_left(n, "left the party")
                return
        if not self.cfg.party_comeback:
            return
        me = (self.cfg.my_name or "").lower()
        ma = ARRIVE_RE.match(t)
        if ma and self.s.state.room and any(ma.group(1).lower() == n.lower() for n in (self.s.state.party or {})):
            # "Revolution walks into the room from the south." — with us (the room display came before they did)
            self.__dict__.setdefault("last_seen", {})[ma.group(1).lower()] = (self.s.state.room, time.time())
        m = NOT_HERE_RE.match(t)
        if m:
            # the invite on getting back in found nobody: they're not in yet (Evolution, 2026-11-03, back from an
            # update before Buddy — invited him, then walked off; "Buddy just entered the Realm" meant nothing to
            # him). Wait for them like a member who dropped, and go and get them when they're in
            rec = (getattr(self.s, "_reinvited", None) or {}).get(m.group(1).lower())
            if rec and time.time() - rec[1] < 10 and rec[0] not in self.missing:
                self.missing[rec[0]] = {"t": time.time(), "why": "dropped"}
                pl = ((getattr(getattr(self.s, "players", None), "data", None) or {}).get(rec[0].lower()) or {})
                if time.time() - float(pl.get("last_who") or 0) < 30:
                    # already in, just somewhere else: the 'who' we read on getting back in lists them (Omni party,
                    # 2026-12-17: the server was down 3 h and all three came back in different Lava Tube rooms —
                    # their "just entered the Realm" came before ours, so we waited for one that never came, and
                    # each fought on alone until they hung up). Ask where they are and go and get them
                    self.s.log(f"Comeback: {rec[0]} is in but not here — asking where they are")
                    self._ask_where(rec[0])
                    return
                self.s.log(f"Comeback: {rec[0]} isn't back in yet — waiting here for them "
                           f"(up to {self.cfg.comeback_wait_mins} min)")
            return
        m = DISC_RE.match(t)
        if m and self._training(m.group(1)):
            return                                   # gone to train (auto-train's trip invites them back)
        if m and m.group(1) in self.missing:
            self.missing[m.group(1)].pop("quiet", None)   # (gone again: no more @where until they're back in)
        f = self.fetch
        if m and f and f.get("name", "").lower() == m.group(1).lower() and f.get("phase") in ("asked", "going") \
                and m.group(1).lower() != me:
            # out looking for them and they've dropped (party regroup hunt 2026-12-06, party 12-05 20:45: "Revolution
            # is no longer following you." then "…just disconnected!!!" — the break comes first, so the party was
            # already gone and this wasn't 'leading'. We searched 5 rooms back into the Negative Power Plane for
            # someone who was logged off, ignored his "just entered the Realm", and set off on a 155-step Go to).
            # Wait for them like any dropped member instead. (Ahead of the 'leading' check below — live 12-20 10:35,
            # omniv1: the 'par' list still had Tommy, that check noted him and returned, and the 175-room walk back
            # to him went on with him logged off)
            name = f["name"]
            if f["phase"] == "going" and f.get("room"):
                self.s.bot.call_off_goto(f["room"], f"{name} dropped — waiting for them to come back in")
            self._finish()                           # (back on the loop / the Go to — held while they're 'dropped')
            self.missing[name] = {"t": time.time(), "why": "dropped"}
            self.s.log(f"Comeback: {name} dropped — waiting here for them (up to {self.cfg.comeback_wait_mins} min)")
            return
        pu_ = (getattr(self, "_portal_unfollow", None) or {}).get((m.group(1) if m else "").lower(), 0)
        if m and (self.leading() and m.group(1) in self.s.state.party or time.time() - pu_ < 15) and \
                m.group(1).lower() != me:
            # (hunt 12-20 party_sim_paradigm: Buddy's line dropped a second after 'go hole'. His "is no longer
            #  following you" was taken for the portal's, so he wasn't in the party by his "just disconnected!!!" —
            #  never noted, never invited back when he came in; he asked @comeback for 4 minutes one room away)
            self.missing[m.group(1)] = {"t": time.time(), "why": "dropped"}
            self.s.log(f"Comeback: {m.group(1)} dropped — waiting here for them "
                       f"(up to {self.cfg.comeback_wait_mins} min)")
            return
        m = BACK_RE.match(t)
        if m and self._training(m.group(1)):
            return
        if m and self.teleport_left(m.group(1), "came back in"):
            # (live 12-20 10:35, omniv1: the party died in 3/632, Tommy dropped, our sys goto escape took us to the
            #  temple. His "just entered the Realm" asked @where, he didn't answer from the menu, and we set off 175
            #  rooms back to the room that had just killed us. After our own teleport they come to us, as for
            #  @comeback)
            return
        if m and m.group(1) in self.missing and self.missing[m.group(1)].get("why") == "lost" and \
                time.time() - self.missing[m.group(1)]["t"] > self.AWAY_SECS:
            del self.missing[m.group(1)]             # (lost too long ago: we've moved on)
        if m and m.group(1) in self.missing and (self.leading() or (self.missing[m.group(1)].get("why") in
                                                                   ("lost", "dropped")   # (12-06: party already gone)
                                                                   and not getattr(self.s.bot.x, "_following", None))):
            # (a lost one: our party may have broken up when they dropped — the last member gone)
            self._ask_where(m.group(1))
            self.fetch["back_in"] = True             # (no answer: not walked to where they dropped — tick)
            return
        m = UNFOLLOW_RE.match(t)
        if m and self.is_dismissed(m.group(1)):
            return                                   # you uninvited them
        if m and (self.missing.get(m.group(1)) or {}).get("why") == "dropped" and \
                time.time() - self.missing[m.group(1)]["t"] < 5:
            return                                   # (their line dropped a moment ago: waiting for them, not searching)
        if m and self.s.bot.portal_cmd_just_sent():
            # through a portal: the bot is getting them through (@do). Noted, so a "just disconnected!!!" right after
            # still counts as a member dropping (hunt 12-20 party_sim_paradigm, below)
            self.__dict__.setdefault("_portal_unfollow", {})[m.group(1).lower()] = time.time()
            return                                   # through a portal: the bot is getting them through (@do)
        if m and self._training(m.group(1)):
            return                                   # training dropped them from the party: the trip re-invites
        if m and self.stepped_away(m.group(1)):
            # they @stop'd us and logged off for a restart: they come back to this room and ask to be invited.
            # Going after them walked the leader off, and Buddy came back alone through the dark elves and hung up
            # (2026-10-30). Stay put.
            self.s.log(f"Comeback: {m.group(1)} stopped us for a restart — staying here for them")
            return
        if m and self.fetch and time.time() - self._self_left > 10 and \
                time.time() - getattr(self.s.bot, "_user_stop_at", 0) > 60 and \
                m.group(1).lower() != (self.fetch.get("name") or "").lower() and self.leading():
            # (0.8.201, party hunt: a second member stopped following while the first was being fetched — it was
            #  ignored, and once the first rejoined the loop went on without them) — fetch them next
            name = m.group(1)
            self.missing.setdefault(name, {"t": time.time(), "why": "left behind"})
            q = self.__dict__.setdefault("queued", [])
            if name not in q:
                q.append(name)
            self.s.log(f"Comeback: {name} stopped following too — fetching them after {self.fetch['name']}")
            return
        if m and time.time() - self._self_left > 10 and not self.fetch and \
                time.time() - getattr(self.s.bot, "_user_stop_at", 0) > 60 and \
                (self.leading() or self.s.bot.walking):
            # stopped following (got left behind, wandered off, a portal took them back): hold the walk, find
            # out where they are, go get them. Even if they're still in the room this second — they're
            # often just leaving it.
            name = m.group(1)
            self.missing[name] = {"t": time.time(), "why": "left behind"}
            self.s.log(f"Comeback: {name} stopped following — holding the walk and finding them")
            self._ask_where(name)
            return
        if re.match(r"^your party has been disbanded", t, re.I) and time.time() - self._self_left > 10 \
                and self.s.bot.walking and not self.fetch and not self.s.bot.portal_cmd_just_sent() \
                and not self._training():
            # 'Your party has been disbanded' while we walk = someone got left (a room spell flung us, a trap,
            # a portal): find whoever isn't here, and hold the walk till they're back
            me = (self.cfg.my_name or "").lower()
            for name in [n for n in (self._last_members or []) if n.lower() != me]:
                if name in self.missing or self.stepped_away(name) or self.is_dismissed(name):
                    continue
                self.missing[name] = {"t": time.time(), "why": "left behind"}
                if self.fetch:
                    # (12-20 hunt: a three-character party flung apart — only the first was ever looked for; the
                    #  second was forgotten once the first was back, unless its own MudPilot sent @comeback)
                    q = self.__dict__.setdefault("queued", [])
                    if name not in q:
                        q.append(name)
                    self.s.log(f"Comeback: {name} isn't with us either — finding them after {self.fetch['name']}")
                    continue
                self.s.log(f"Comeback: the party broke — {name} isn't with us; holding the walk and finding them")
                if self._here(name):
                    self.s.send(f"invite {name}", from_bot=True)
                    self.fetch = {"name": name, "phase": "invited", "room": self.s.state.room, "back": None,
                                  "t": time.time()}
                else:
                    self._ask_where(name)
            return
        m = LEFT_LEADER_RE.match(t)
        own_loop = bool(self.s.bot.walking and self.s.bot.loop)      # (looping on our own: nobody to come back for)
        if m and self._training():
            # the leader's training trip (or our own train on its order): no @comeback — it invites us back (0.8.200)
            return
        if m and not own_loop and not self.moving_together() and \
                self._back_home(m.group(1) or getattr(self.s.bot.x, "_followed", None)):
            return
        if m and not own_loop and not self.leading() and time.time() - self._self_left > 10 and not self.moving_together():
            leader = m.group(1) or getattr(self.s.bot.x, "_followed", None)
            room = self.s.state.room
            if leader and room and self._escaping():
                pass                                 # (party_sim3 12-20: our sys goto escape broke it and hasn't landed —
                #  '@comeback 15/1189' named the fight's room we'd just left; the landing asks, with the right room)
            elif leader and room and self.s.world.look_alike(room) and self.s.bot.locate_now("left the party"):
                # a room that looks like others: the board's room number first, so the leader comes to the right
                # one (Evolution, 2026-10-30, sent 8/848 from 8/16 — Revolution searched the wrong courtyard)
                self._comeback_ask = (leader, time.time(), self.s.state.locate_ok)
                self.s.log(f"Comeback: the party broke — checking which room this is, then asking {leader} to come back")
            elif leader and room and (getattr(getattr(self.s, "safety", None), "escape_told", None) or ("", None, 0))[:2] \
                    == (leader.lower(), tuple(room)) and time.time() - self.s.safety.escape_told[2] < 900:
                pass                                 # (told them already, when our sys goto escape landed here)
            elif leader and self._uninvited_by(leader):
                # (report 12-21: the leader's player uninvited us on purpose — its MudPilot said so first)
                self.s.log(f"Comeback: {leader} uninvited me on purpose — not asking them to come back")
            elif leader and room and self._here(leader) and not self._went_out(leader, time.time() - 2):
                # (report 12-21, Grimor: "sent comeback after uninvited from party" — the leader was standing right
                #  here and took us out of the party; @comeback asked them to come to the room they were in. A fresh
                #  look decides: still here = dropped on purpose, gone (a portal, a run) = ask as before)
                self._left_here = (leader, time.time())
                self.s.send(self.s.look_cmd(), from_bot=True)
            elif leader and room:
                self.s.log(f"Comeback: the party broke — asking {leader} to come back for me")
                self.s.send(f"/{leader} @comeback {room[0]}/{room[1]}", from_bot=True)

    # ------------------------------------------------------------ home party (0.8.227.25)
    # Dan, 2026-12-02: Rage (a player) invited Miserable, who left its own party to join; Revolution joined too.
    # Rage dropped them both in the Bank of Arlysia and walked off. Both MudPilots asked *Rage* to @comeback,
    # nobody answered, Miserable later started its loop alone and Revolution stood in the bank for 87 minutes.
    # Now the party we had before joining someone else's is remembered, and when that borrowed party breaks we go
    # back to it: the leader re-invites its members, a member asks its own leader to come back for it.
    HOME_SNAPSHOT_SECS = 600        # the party seen in the last 10 min is the one we left
    HOME_KEEP_SECS = 6 * 3600

    def _snapshot_party(self):
        me = (self.cfg.my_name or "").lower()
        others = [n for n in (self.s.state.party or {}) if n.lower() != me]
        if not others or not me:
            return
        fl = getattr(self.s.bot.x, "_following", None)
        self._recent_party = (fl or self.cfg.my_name, others, time.time())

    def _note_joined(self, who):
        """'You are now following Rage.' — joined someone's party. If it isn't the one we were just in, remember
        that one to go back to."""
        home = getattr(self, "home", None)
        if home and who.lower() == home["leader"].lower():
            self.home = None                         # back with our own leader
            return
        if home and time.time() - home["t"] < self.HOME_KEEP_SECS:
            return                                   # already away from home: keep the party we came from
        self.home = None
        rp = getattr(self, "_recent_party", None)
        if not rp or time.time() - rp[2] > self.HOME_SNAPSHOT_SECS:
            return
        leader, others, _ = rp
        if leader.lower() == who.lower() or any(n.lower() == who.lower() for n in others):
            return                                   # the same party (a regroup): nothing borrowed
        me = (self.cfg.my_name or "").lower()
        members = [n for n in others if n.lower() != leader.lower()]
        if leader.lower() == me and not members:
            return
        self.home = {"leader": leader, "members": members, "via": who, "t": time.time()}
        back = "my own party" if leader.lower() == me else f"{leader}'s party"
        self.s.log(f"Joined {who}'s party — if it breaks up, back to {back}")

    def _home_member_back(self, name):
        home = getattr(self, "home", None)
        me = (self.cfg.my_name or "").lower()
        if not home or home["leader"].lower() != me:
            return
        home["members"] = [n for n in home["members"] if n.lower() != name.lower()]
        if not home["members"]:
            self.home = None                         # everyone's back with us

    def _back_home(self, broken) -> bool:
        """The borrowed party broke ('You are no longer following Rage.'): back to the party we had before."""
        home = getattr(self, "home", None)
        if not home or not broken or broken.lower() == home["leader"].lower():
            return False
        if time.time() - home["t"] > self.HOME_KEEP_SECS or self._training():
            self.home = None
            return False
        try:
            from . import remoteperms
            trusted = bool(remoteperms.perms(self.cfg, broken))
        except Exception:
            trusted = False
        if trusted:
            # (01-01, Dan: the little-people party — Jetli, stunned, dropped out of Evolution's party and went 'back to
            #  my own party', invited Evolution, whose MudPilot joined: Evolution's own party fell apart, then the priest
            #  did the same. A leader with @ commands here comes back for us: ask it, as any member would)
            self.s.log(f"Comeback: dropped from {broken}'s party — {broken} has @ commands here, asking them back "
                       f"instead of going back to my own party")
            return False
        me = (self.cfg.my_name or "").lower()
        room = self.s.state.room
        if home["leader"].lower() == me:
            here = [n for n in home["members"] if self._here(n)]
            away = [n for n in home["members"] if n not in here]
            self.s.log(f"Comeback: {broken}'s party broke up — back to my own party"
                       + (f": inviting {', '.join(here)}" if here else "")
                       + (f" ({', '.join(away)} will ask me to come back for them)" if away else ""))
            for n in here:
                self.s.send(f"invite {n}", from_bot=True)
            if not here:
                self.home = None
            return True
        lead = home["leader"]
        self.home = None
        self.s.log(f"Comeback: {broken}'s party broke up — going back to {lead}'s party "
                   f"(asking {lead} to come back for me)")
        self.s.send(f"/{lead} @comeback {room[0]}/{room[1]}" if room else f"/{lead} @comeback", from_bot=True)
        return True

    def _our_leader(self, name) -> bool:
        """`name` is the leader we follow / were following (a rejoin, the last 'following', a break 10 min ago)."""
        x = self.s.bot.x
        rj = getattr(self.s, "_rejoin", None) or {}
        known = {(rj.get("leader") or "").lower(), (getattr(x, "_followed", None) or "").lower(),
                 (getattr(x, "_following", None) or "").lower()}
        ll = getattr(self, "_left_leader", None)
        if ll and time.time() - ll[1] < 600:
            known.add((ll[0] or "").lower())
        return bool(name) and name.lower() in known - {""}

    def answer(self, sender, msg) -> bool:
        """'{Rotting Glade, Trail - map 17 room 1637; exits: …}' from the member we asked @where."""
        f = self.fetch
        if not f or f["phase"] != "asked" or sender.lower() != f["name"].lower():
            return False
        m = WHERE_RE.search(msg)
        room = (int(m.group(1) or m.group(3)), int(m.group(2) or m.group(4))) if m else None
        if not room or not self.s.world.room(room):
            room = self._room_from_megamud(msg)       # MegaMUD: '{Eastern Road (Exits: N,NW)}'
        if not room:
            return False
        b = self.s.bot
        self.__dict__.setdefault("answered", {})[f["name"].lower()] = time.time()   # (see _search_from)
        t_start = f.get("t0") or f["t"]
        f["room"], f["phase"], f["t"] = room, "going", time.time()
        if f.get("no_invite") and not f.get("summoned") and self.s.state.room == room and \
                self._dropped(f["name"], since=t_start):
            f["no_invite"] = False                   # (12-20 hunt: here, but a fresh 'par' says the game dropped them)
        if b.path and b.loop and not f.get("back"):
            f["back"] = (b.path, True)
        f.setdefault("resume_before", getattr(b, "resume", None))   # what Rego carried on with before this trip
        if f.get("no_invite") and self.s.state.room == room:
            # still in the party and in this very room: with us all along (a sneaking follower comes in silently,
            # after our room shows). Left 'going', the walk carried on, and the first time we saw them it stopped
            # the loop 'Found Revolution on the way' and started it again (bug hunt 12-06: party 12-05 08:35, 18 of
            # 37 'hasn't been with us' in Sneak by)
            t_ = time.time()
            self.__dict__.setdefault("last_seen", {})[f["name"].lower()] = (room, t_)
            self.__dict__.setdefault("_where_here", {})[f["name"].lower()] = t_   # (see _scattered)
            self.s.log(f"Comeback: {f['name']} is here with us ({room[0]}/{room[1]}) — carrying on")
            self._finish()
            return True
        self.s.log(f"Comeback: {f['name']} is at {room[0]}/{room[1]} — going to get them")
        if self.s.state.room == room:
            f["phase"] = "invite" if not f.get("no_invite") else "going"
            return True

        follower = not self.leading() and not f.get("summoned") and (bool(f.get("no_invite"))
                                                                    or self._our_leader(f["name"]))

        def go(res, f=f):
            ts, far = res
            if self.fetch is not f or f.get("phase") != "going":
                return                               # (called off while the toll check was worked out)
            if follower:
                # a follower never walks off alone to find its leader: it stays put and asks them to come (Dan,
                # 2026-12-17: Tommy walked 155 rooms + a sys goto by himself chasing Miserable round town after the
                # party died at 3/560 — "followers shouldn't goto the leader at all, the leader should come to them
                # ... unless summoned")
                self.s.log(f"Comeback: {f['name']} is at {room[0]}/{room[1]} — staying here; asked them to come for me")
                here = self.s.state.room
                self.s.send(f"/{f['name']} @comeback" + (f" {here[0]}/{here[1]}" if here else ""), from_bot=True)
                self._finish()
                return
            if self.meet_outside_toll(f, room, ts=ts):
                return

            def done(ok, f=f):
                if not ok and self.fetch is f:
                    self.s.log(f"Comeback: no route to {f['name']} — carrying on")
                    self._finish()
            b.goto_bg(room, done=done)               # (off the window's thread — HUNT_1123 #24)
        self._toll_check(room, go, far=follower)
        return True

    def _toll_check(self, room, then, far=None):
        """then(toll_stop(room)), the toll check's route worked out on the route planner's thread (bgplan) when
        there's a window: on the window's thread every @where answer froze it for ~2 s (ui_freeze.log 11-19 → 11-30,
        party Miserable / PVE / Revolution's PVE: 13 stalls). Headless (tests) it's right here, as before."""
        after = getattr(self.s, "tk_after", None)
        if far is not None:
            # (far=True: also how far it is, for a follower — then((toll, rooms if too far else 0)))
            work = lambda: (None, 0) if far else (self.toll_stop(room), 0)
            done = lambda res, err: then((None, 0) if err else res)
        else:
            work = lambda: self.toll_stop(room)
            done = lambda res, err: then(None if err else res)
        if after is None or getattr(self.s.bot, "_planning", False):
            return then(work())
        from . import bgplan
        bgplan.plan(self.s, lambda _a: work(), done, after=after)

    MM_WHERE_RE = re.compile(r"^\{?\s*(.+?)\s*\(Exits?:\s*([A-Z, ]*)\)", re.I)

    def _room_from_megamud(self, msg):
        """A MegaMUD @where answer has the room's name and exits, not its number: the nearest room that fits."""
        m = self.MM_WHERE_RE.match(msg.strip())
        if not m:
            return None
        w, here = self.s.world, self.s.state.room
        exits = {x.strip().upper() for x in m.group(2).split(",") if x.strip()}
        cands = w.candidates(m.group(1), exits) or w.by_name.get(m.group(1).lower(), [])
        if not cands:
            return None
        if len(cands) == 1 or not here:
            return cands[0] if len(cands) == 1 else None
        # they were following us: the room they're in is almost always one we just walked through (Dan) — the
        # latest room on our own trail that fits beats the nearest look-alike (Temple Colonnade has dozens)
        trail = list(getattr(self.s.state, "history", None) or [])[-40:]
        for room in reversed(trail):
            if room in cands and room != here:
                return room
        best = None
        for c in cands[:40]:
            rt = w.route(here, c, level=self.s.state.level or None)
            if rt is not None and (best is None or len(rt) < best[1]):
                best = (c, len(rt))
        return best[0] if best and best[1] <= 60 else None

    # ------------------------------------------------------------ tolls
    def toll_stop(self, room):
        """(the room before the toll, copper) when the way from here to `room` pays a toll, else None."""
        w, b, here = self.s.world, self.s.bot, self.s.state.room
        if not here or not room:
            return None
        try:
            rt = w.route(here, tuple(room), level=b.route_level(), have=b.held_items() or set())
        except Exception:
            return None
        prev = tuple(here)
        for ex in rt or []:
            if getattr(ex, "kind", "") == "toll":
                m = re.search(r"Toll:\s*(\d+)", getattr(ex, "etype", "") or "")
                return prev, int(m.group(1)) if m else 0
            prev = tuple(ex.to)
        return None

    def meet_outside_toll(self, f, room, ts=False) -> bool:
        """Dan, 2026-11-17: Revolution walked into Rodolfo's Training Hall (80,000-copper toll each way in) four times
        to regroup with Miserable, who was training there. Don't pay to fetch someone: stop before the toll and
        @summon them out to us. True = doing that (the walk / the wait is under way)."""
        if ts is False:
            ts = self.toll_stop(room)                 # (ts: worked out already — _toll_check)
        if not ts or ts[1] < self.MEET_TOLL:
            return False                          # (a few copper at a town gate: just pay it)
        stop, toll = ts
        name = f["name"]
        f.update(room=stop, phase="going", t=time.time(), meet=time.time())
        self.s.send(f"/{name} @summon {stop[0]} {stop[1]}", from_bot=True)
        self.s.log(f"Comeback: the way to {name} pays a {toll:,}-copper toll — waiting outside it at "
                   f"{stop[0]}/{stop[1]} and asking them to come out (@summon)")
        b = self.s.bot
        if tuple(self.s.state.room or ()) != stop:
            def done(ok, f=f):
                if not ok and self.fetch is f:
                    self.s.log(f"Comeback: no route to {stop[0]}/{stop[1]} — carrying on")
                    self._finish()
            b.goto_bg(stop, done=done)               # (off the window's thread — HUNT_1123 #24)
        return True

    MEET_WAIT = 120
    MEET_TOLL = 10_000      # copper (1 platinum): below that, paying beats waiting

    def _meet_tick(self, f, now) -> bool:
        """Outside the toll, waiting for them to come out. True = still waiting."""
        st = self.s.state
        if not f.get("meet") or tuple(st.room or ()) != tuple(f["room"]) or self.s.bot.walking:
            return False
        if self._here(f["name"]) or any(n.lower() == f["name"].lower() for n in (st.party or {})):
            f["meet"] = None                      # out: on as usual (invite them / carry on together)
            return False
        if now - f["meet"] > self.MEET_WAIT:
            self.s.log(f"Comeback: {f['name']} didn't come out to {f['room'][0]}/{f['room'][1]} — waiting for them "
                       "here, not paying the toll")
            self.fetch = None
            self.s.bot.stop(f"Waiting for {f['name']} outside the toll at {f['room'][0]}/{f['room'][1]}")
            return True
        self.s.bot.status = f"Waiting outside the toll for {f['name']} (@summon sent)"
        f["t"] = now
        return True

    # ------------------------------------------------------------ helpers
    def _escaping(self) -> bool:
        """Our own low-HP 'sys goto' escape is under way and hasn't landed yet (safety._sys_goto_escape)."""
        e = getattr(getattr(self.s, "safety", None), "_escape", None)
        return bool(e and not e.get("done") and time.time() - e.get("t", 0) < 30)

    def _uninvited_by(self, leader) -> bool:
        """'@mpsync uninvited' from `leader` in the last minute: they took us out of the party on purpose."""
        u = getattr(self, "_uninvited", None)
        return bool(u and leader and u[0] == leader.lower() and time.time() - u[1] < 60)

    def _went_out(self, name, since) -> bool:
        mv = (getattr(self.s.state, "member_moves", None) or {}).get((name or "").lower())
        return bool(mv and mv[1] == "out" and mv[0] >= since)

    def _left_here_tick(self):
        """The leader we stopped following was in our room: once a fresh look is in (or 5 s), still here = they
        took us out of the party on purpose (no @comeback); gone = ask them to come back, as before."""
        lh = getattr(self, "_left_here", None)
        if not lh:
            return
        leader, t0 = lh[0], lh[1]
        v = self.s.state.view
        fresh = bool(v and (v.t or 0) > t0)
        if not fresh and time.time() - t0 < 5:
            return
        if not fresh and len(lh) < 3 and not self._went_out(leader, t0 - 2):
            # (report 01-02: the Enter look brought nothing back on a board that doesn't redraw the room on Enter —
            #  a real 'l' before deciding)
            self._left_here = (leader, time.time(), "l")
            self.s.send("l", from_bot=True)
            return
        self._left_here = None
        if getattr(self.s.bot.x, "_following", None) or self._uninvited_by(leader):
            return                                   # (back in a party / told it was meant)
        # (report 01-02: on a board where Enter doesn't redraw the room the look never came back, and 5 s later it
        #  asked the leader standing here to @comeback. No fresh look and no line saying they left: still here)
        if (not fresh or self._here(leader)) and not self._went_out(leader, t0 - 2):
            if time.time() - (getattr(self.s.state, "_sys_sent", 0) or 0) < 30:
                # a sys goto always ends the follow; the leader invites everyone back once we've all landed
                self.s.log(f"Comeback: the sys goto ended following {leader} — they'll invite me back here")
            else:
                self.s.log(f"Comeback: {leader} took me out of the party right here — not asking them to come back")
            return
        room = self.s.state.room
        if room:
            self.s.log(f"Comeback: the party broke — asking {leader} to come back for me")
            self.s.send(f"/{leader} @comeback {room[0]}/{room[1]}", from_bot=True)

    def _here(self, name):
        v = self.s.state.view
        return bool(v and any(p.split()[0].strip(".,").lower() == name.lower() for p in (v.players or []) if p.split())) \
            or self._came_in(name)

    def _came_in(self, name, since=0.0) -> bool:
        """"Tommy walks into the room from the east." since our room was shown: here, though the room's list hasn't
        got them (a leader's room shows before its followers arrive; no look is sent for them). Hunt 12-20
        party_sim_stock: a leader whose Go to had arrived asked @where for a member standing right there."""
        st = self.s.state
        v = st.view
        mv = (getattr(st, "member_moves", None) or {}).get((name or "").split()[0].lower()) if (name or "").split() \
            else None
        return bool(v and mv and mv[1] == "in" and mv[0] >= max(v.t or 0, since or 0))

    def _ask_where(self, name, ask=True):
        b = self.s.bot
        back = (b.path, True) if b.path and b.loop else None
        if back is None and b.walking and b.path and b.path.title.startswith("Go to ") and \
                getattr(b, "_goto_target", None):
            back = ("goto", b._goto_target, b.after_goto)   # a Go to: pick it up again once they're back
            # — and what it was for: '@loop' walking to the loop's start lost the loop and Evolution sat at
            # 17/183 resting for 18 min (Revolution's PVE party, 2026-11-03)
        er = getattr(getattr(b, "errands", None), "active", None)
        if er and er.get("then") and er["then"][0] is not None:
            # on an errand (fetching a key): afterwards, where it was for — its Go to fetches the key again if still
            # needed (Dan, 2026-12-05: Revolution was fetched on the runic key detour; the party walked on to
            # 8/1040, took the key and stood there for 10 h — the Go to it was for was forgotten)
            if er.get("target"):
                back = ("goto", tuple(er["target"]), er.get("after"))
            elif er["then"][1]:
                back = (er["then"][0], True)
        prev = self.fetch
        if prev and prev.get("name") and prev["name"].lower() != name.lower():
            # a second member's @comeback while we're fetching the first (a three-character party broke): fetch this
            # one, keep the first for afterwards, and keep where we were really going — not the first one's room
            back = prev.get("back")
            q = self.__dict__.setdefault("queued", [])
            if name in q:
                q.remove(name)                       # (fetching them now: not again afterwards)
            if prev["name"] not in q:
                q.append(prev["name"])
            # (0.8.201, party hunt: _next_queued only fetches a name in `missing` — a member queued here never was,
            #  so after the second one was back the first was dropped and the loop went on)
            self.missing.setdefault(prev["name"], {"t": prev.get("t0") or prev.get("t") or time.time(),
                                                   "why": "left behind"})
            self.s.log(f"Comeback: {name} too — fetching {name}, then {prev['name']}")
        keep = {}
        if prev and prev.get("name") and prev["name"].lower() == name.lower():
            # already fetching this one: what we do afterwards stays the same. 0.8.197 (Dan, 2026-11-15): Miserable
            # was on the Go to back to Revolution when Revolution's own @comeback came in — the new fetch's 'back'
            # became that Go to, the Stonecaps loop was forgotten, and he stood in 14/6559 from 02:25 till morning
            back = prev.get("back") if prev.get("back") is not None else back
            if "resume_before" in prev:
                keep["resume_before"] = prev["resume_before"]
        self.fetch = {"name": name, "phase": "asked", "room": None, "back": back, "t": time.time(), **keep}
        if ask:
            self.s.send(f"/{name} @where", from_bot=True)

    def holding(self) -> str | None:
        """Leader waiting for a dropped member (the loop stays put)."""
        if not self.cfg.party_comeback:
            return None
        now = time.time()
        lim = float(self.cfg.comeback_wait_mins or 0) * 60
        tp = getattr(self, "teleport", None)
        if tp and tp.get("gone") and tp.get("landed") is not None and self.teleport_active():
            return sorted(tp["gone"])[0]             # our own teleport: stay where we landed till they're back
        f = self.fetch
        if f and f["phase"] in ("asked", "invite", "invited") and f["name"] in self.missing:
            return f["name"]                         # finding / inviting them back: stay put
        if f and f.get("no_invite") and f["phase"] == "asked" and now - f["t"] < self.SCATTER_HOLD_SECS:
            # 0.8.222 (Dan, 11-20 bug hunt D1): a member still in the party but not with us — stand still while their
            # @where answer comes in (30 s at most), instead of walking on further away from them
            return f["name"]
        for n, m in list(self.missing.items()):
            if m["why"] == "dropped" and not self.fetch:
                if now - m["t"] > lim:
                    self.s.log(f"Comeback: {n} didn't come back in {self.cfg.comeback_wait_mins} min — carrying on without them")
                    del self.missing[n]
                    continue
                return n
        return None

    REFIND_TRIES = 3            # invited where they said and they weren't there: ask @where again this many times
    SEARCH_HOPS = 4            # no @where answer: rooms back along our trail to look in, past where we last saw them

    def _note_seen(self):
        """Where each party member was last in the room with us (their 'Also here')."""
        st = self.s.state
        v = st.view
        if not v or not st.room:
            return
        seen = getattr(self, "last_seen", None)
        if seen is None:
            seen = self.last_seen = {}
        for n in (getattr(self, "_last_members", None) or []):
            if self._came_in(n):
                seen[n.split()[0].lower()] = (st.room, time.time())   # (walked in after us: see _came_in)
        for p in (v.players or []):
            n = p.split()[0].strip(".,") if p.split() else ""
            if n and any(n.lower() == m.lower() for m in (getattr(self, "_last_members", None) or [])):
                seen[n.lower()] = (st.room, time.time())

    def _trail_back(self, room) -> list:
        """The rooms we walked through before `room`, most recent first (where a dropped follower might be)."""
        hist = list(getattr(self.s.state, "history", None) or [])
        if room not in hist:
            return []
        i = len(hist) - 1 - hist[::-1].index(room)
        out = []
        for r in reversed(hist[:i]):
            if r != room and r not in out:
                out.append(r)
            if len(out) >= self.SEARCH_HOPS:
                break
        return out

    def _search_from(self, name):
        """No answer to @where (MegaMUD in the dark doesn't): the room we last saw them in, if recent."""
        seen = (getattr(self, "last_seen", None) or {}).get(name.lower())
        said = (getattr(self, "answered", None) or {}).get(name.lower(), 0)
        if said and time.time() - said < 600 and (not seen or said > seen[1]):
            # they told us where they were after we last saw them (and weren't there): where we saw them before is
            # older news. Party PVE 11-27: Evolution died, said the temple, wasn't there when we got there — and we
            # walked 157 steps back to the graveyard where he'd died 6 minutes earlier
            return None
        if seen and time.time() - seen[1] < 600 and seen[0] != self.s.state.room:
            return seen[0]
        trail = self._trail_back(self.s.state.room) if self.s.state.room else []
        return trail[0] if trail else None

    ARRIVED_SECS = 300

    def _scattered(self) -> str | None:
        """Leading and walking, a member still in the party but not with us for a while (Dan, 2026-10-28: the
        Caves of Chaos scatter the party on the phoenix feather quest — find them before heading up to Morukai).
        Their name, once, or None."""
        s, st, b, cfg = self.s, self.s.state, self.s.bot, self.cfg
        secs = int(getattr(cfg, "party_missing_secs", 30) or 0)
        # (hunt 12-20 party_sim_stock: …or a Go to that has just arrived without them — a member held / blocked at the
        #  first step stayed behind, the leader arrived ~20 s later and stood there for good: nothing asked once the
        #  walk was over, and a member still in the party doesn't ask @comeback itself)
        arrived = not b.walking and time.time() - (getattr(b, "_arrived_at", 0) or 0) < self.ARRIVED_SECS and \
            not getattr(cfg, "hands_off", False)
        if not secs or not cfg.party_comeback or not self.leading() or not (b.walking or arrived) or st.in_combat or \
                self.fetch:
            return None
        if self._training():
            return None                              # a training trip regroups everyone itself
        me = (cfg.my_name or "").lower()
        seen = getattr(self, "last_seen", None) or {}
        now = time.time()
        hist = list(getattr(st, "history", None) or [])
        for n in list(st.party or {}):
            if n.lower() == me or n in self.missing or self._here(n):
                continue
            ls = seen.get(n.lower())
            if not ls:
                continue                             # never seen them with us yet (just joined): not this
            if now - ls[1] < secs:
                continue
            moved = hist[::-1].index(ls[0]) if ls[0] in hist else 99    # rooms we've been to since
            # (…but not for ever: standing still a room or two from where we last saw them — held by their @wait —
            #  it never asked at all; party sim 2026-12-01)
            if moved < 3 and now - ls[1] < 2 * secs:
                continue                             # only a step or two ahead: they're catching up
            done = self.__dict__.setdefault("_scatter_asked", {})
            wh = (getattr(self, "_where_here", None) or {}).get(n.lower())
            if now - done.get(n.lower(), 0) < 120 and (ls[1] <= done.get(n.lower(), 0) or ls[1] == wh):
                continue                             # (asked lately and not seen since — but found and left behind
                                                     #  again, it's a new ask: hunt 12-20 party_sim_stock, a 2-min split.
                                                     #  Their own @where answer "here with us" isn't seeing them: in the
                                                     #  dark / with a sneaking member that re-asked every 30 s and the
                                                     #  fetch stopped the Go to — sim_regress 12-20)
            done[n.lower()] = now
            return n
        return None

    def _silent_drop_check(self):
        """A member gone from a fresh 'par' with no line saying so (Omni party, 12-21 05:39: Tank lay mortally wounded
        in 7/1340, the leader walked on to fetch Dimebag and Tommy, and the game took Tank out of the party without a
        word — no 'is no longer following you'. The leader never missed him and looped 3.5 hours without him; he lay
        alone till a dragon walked in). Treated like a member left behind: go back for them (queued after a fetch)."""
        st = self.s.state
        if getattr(st, "_party_reading", False):
            return
        seq = getattr(st, "party_seq", 0)
        cur = [n for n in (st.party or {})]
        if not cur or seq == getattr(self, "_drop_seq", None):
            return
        self._drop_seq = seq
        prev = getattr(self, "_par_snapshot", None) or []
        self._par_snapshot = cur
        if not prev or not self.cfg.party_comeback or not self.leading():
            return
        now = time.time()
        if self.moving_together() or self.teleport_active() or self._training() or \
                now - getattr(self.s.bot, "_user_stop_at", 0) < 60:
            return
        try:
            if self.s.bot.portal_cmd_just_sent():
                return
        except Exception:
            pass
        me = (self.cfg.my_name or "").lower()
        have = {n.lower() for n in cur}
        told = getattr(self, "_unfollow_seen", None) or {}
        pu = getattr(self, "_portal_unfollow", None) or {}
        seen_ = getattr(self, "_seen_member", None) or {}
        for n in prev:
            k = n.lower()
            # (a 'no longer following' / 'just disconnected' line since we last had them: that line's own handling
            #  already decided — wait, fetch, or leave them be)
            explained = told.get(k, 0) and told[k] >= seen_.get(k, 0) - 10
            if k == me or k in have or any(m.lower() == k for m in self.missing) or self.is_dismissed(n) or \
                    self.stepped_away(n) or explained or now - pu.get(k, 0) < 60 or not self.was_member(n):
                continue
            if self._our_leader(n):
                continue                             # the leader we just followed isn't our member to invite (01-01:
                                                     #  the priest invited Evolution and pulled it out of its own party)
            f = self.fetch
            if f and (f.get("name") or "").lower() == k:
                continue
            if self._here(n):
                # still in the room with us (down, or just dropped out): ask them back in, no walk needed
                self.s.log(f"Comeback: {n} isn't in the party any more but is here — inviting them back")
                self.s.send(f"invite {n}", from_bot=True)
                continue
            self.left_behind(n, "fell out of the party without a word")

    def _rego_check(self):
        """0.8.222 (Dan, 11-20 bug hunt D2): an @rego held for a member who sent @stop but never logged off (no
        "started to follow you" ever comes). Still in the party and following ~2 minutes after the @stop (seen in a
        'par' since): count them back and go ahead, logged. Held 15 minutes anyway: dropped, logged — not silently."""
        rw = self.rego_when_back
        if not rw:
            return
        now, st, b = time.time(), self.s.state, self.s.bot
        party = {n.split()[0].lower(): rec for n, rec in (st.party or {}).items() if n and n.split()}
        stale = False
        for n in list(self.away):
            t0 = self.away.get(n) or 0
            if not self.stepped_away(n) or now - t0 < self.STILL_HERE_SECS or n not in party:
                continue
            if float((party.get(n) or {}).get("t") or 0) >= t0 + self.STILL_HERE_SECS:
                self.away.pop(n, None)
                self.s.log(f"Comeback: {n.capitalize()} sent @stop but is still in the party and following "
                           f"{int((now - t0) // 60)} min later — counting them back")
            else:
                stale = True                         # in the list from before: a fresh 'par' says if they're still in
        if stale and b.ready("rego_par", 30) and not b.walking:
            b.send("par")
        if any(self.stepped_away(n) for n in list(self.away)):
            return
        self.rego_when_back = None
        rn = getattr(self, "restart_names", None)
        if rn:
            self.restart_names = None
            gone = [n.capitalize() for n in rn if n not in party]
            if gone and not b.walking:
                self.s.log(f"Comeback: {', '.join(gone)} didn't come back after the restart in "
                           f"{float(self.cfg.comeback_wait_mins or 5):g} min — carrying on ({rw[0]}'s @rego)")
                b.rego()
                return
        if now - rw[1] >= self.AWAY_SECS:
            self.s.log(f"Comeback: dropped {rw[0]}'s @rego — held {int(self.AWAY_SECS // 60)} min and not everyone "
                       f"came back")
        elif not b.walking:
            self.s.log(f"Everyone's back — carrying on ({rw[0]}'s @rego)")
            b.rego()

    def tick(self):
        self._rego_check()
        self._teleport_tick()
        try:
            self._regroup_check()
        except Exception as e:                       # (never let the last-ditch regroup stop the comeback tick)
            self.s.log(f"Comeback: regroup check failed ({e.__class__.__name__})")
        self._left_here_tick()
        ca = getattr(self, "_comeback_ask", None)
        if ca and (self.s.state.locate_ok > ca[2] or time.time() - ca[1] > 6):
            self._comeback_ask = None               # the room number's in (or never came): now ask the leader
            room = self.s.state.room
            if room:
                self.s.log(f"Comeback: asking {ca[0]} to come back for me at {room[0]}/{room[1]}")
                self.s.send(f"/{ca[0]} @comeback {room[0]}/{room[1]}", from_bot=True)
        if self.s.state.party:
            self._last_members = list(self.s.state.party)
            sm_, now_ = self.__dict__.setdefault("_seen_member", {}), time.time()
            for n_ in self.s.state.party:
                sm_[n_.lower()] = now_
            self._snapshot_party()
            try:
                self.s.bot.note_loop_mates()
            except Exception:
                pass
        self._silent_drop_check()
        self._note_seen()
        self._prune_back()
        n = self._scattered()
        if n:
            self.s.log(f"Comeback: {n} hasn't been with us for {int(getattr(self.cfg, 'party_missing_secs', 30))} s "
                       f"(still in the party) — asking @where and going to get them before carrying on")
            self._ask_where(n)
            self.fetch["no_invite"] = True           # still in the party: walk to them, no invite
            ad_ = getattr(self.s.bot, "_arrived_dest", None)
            if self.fetch.get("back") is None and not self.s.bot.walking and ad_:
                self.fetch["back"] = ("goto", tuple(ad_), None)   # (a Go to that arrived without them: back there after)
        f = self.fetch
        if not f:
            lim_ = float(self.cfg.comeback_wait_mins or 0) * 60
            for n_, m_ in list(self.missing.items()):
                if m_.get("quiet") and m_.get("why") == "dropped" and time.time() - m_["quiet"] > self.QUIET_REASK \
                        and time.time() - m_["t"] < lim_ and self.cfg.party_comeback and \
                        not getattr(self.s.bot.x, "_following", None):
                    m_["quiet"] = None               # (back in, didn't answer: ask again — at most once a round)
                    self._ask_where(n_)
                    self.fetch["back_in"] = True
                    return
            return
        s, b, st = self.s, self.s.bot, self.s.state
        now = time.time()
        if f["phase"] == "sysg":
            self._sysg_tick(f)
            return
        gone_at = (self.missing.get(f["name"]) or {}).get("t") or f.setdefault("t0", f["t"])
        rejoined = any(n.lower() == f["name"].lower() and (rec or {}).get("t", 0) > gone_at
                       for n, rec in (st.party or {}).items())   # seen in a 'par' / joined since they went missing
        # (soak 12-06: also once we've asked them back in, phase invite/invited. Dropped line, back in our own room,
        #  joined at once — but that phase's check waits till we stop resting, and the walk held by them is why we
        #  sat there resting at full HP: held 4+ min with them back in the party, in the room)
        if f["phase"] in ("asked", "going", "invite", "invited") and rejoined and not f.get("no_invite"):
            # back in the party already (Dan, 2026-10-28: Revolution re-joined a second after we set off for the
            # tomb where we'd last seen him — 313 steps back up the pyramid). Call off the search
            s.log(f"Comeback: {f['name']} is back in the party — not going looking")
            walking_there = b.walking and b.path and b.path.title.startswith("Go to ") and \
                getattr(b, "_goto_target", None) == f.get("room")
            if f["phase"] == "going" and f.get("room"):
                # stops it — and one still being worked out on the planner's thread mustn't set off when it's done
                b.call_off_goto(f["room"], f"{f['name']} is back — no need to go to {f['room'][0]}/{f['room'][1]}")
            if f["phase"] == "going" and walking_there:
                if f.get("resume_before") and not f.get("back"):
                    # Rego carries on with what we were doing before the search (the loop), not the called-off
                    # trip to them (2026-10-30: Revolution's @rego after his restart walked us to 17/1630 and
                    # we stood there idle, the Full Glades loop forgotten)
                    b.resume = f["resume_before"]
            return self._finish()
        if f.get("no_invite") and not self.leading() and (rejoined or (getattr(b.x, "_following", "") or "").lower()
                                                          == f["name"].lower()):
            # following them again (back from a restart, they invited us): nothing left to look for. Party Miserable
            # 11-25 / 11-26: joined Revolution, then 12 s later "didn't answer @where — going back to 14/6560" walked
            # off from the leader we were following
            if f["phase"] == "going" and f.get("room"):
                b.call_off_goto(f["room"], f"Following {f['name']} again — no need to go to {f['room'][0]}/{f['room'][1]}")
            self.fetch = None
            self.missing.pop(f["name"], None)
            return
        if f["phase"] == "asked" and self._here(f["name"]) and not f.get("invited_here"):
            f["invited_here"] = now                  # standing right here: just ask them back in
            s.send(f"invite {f['name']}", from_bot=True)
        if f["phase"] == "asked" and f.get("invited_here") and now - f["invited_here"] < 15:
            return                                   # …and give them the chance before going anywhere
        if st.in_combat or st.resting:
            return
        if f["phase"] == "asked" and now - f["t"] > 10 and not f.get("searched") and not self.leading() \
                and (f.get("no_invite") or self._our_leader(f["name"])):
            # a follower whose leader doesn't answer: wait where we are (they may be at the login menu, or dead). Dan,
            # 2026-12-17: Miserable logged in but hadn't entered the realm, so Dimebag walked back into 3/560 — the
            # room of crimson mists that had just killed the party — "where we last saw them"
            f["searched"] = 1
        elif f["phase"] == "asked" and now - f["t"] > 10 and not f.get("searched") and f.get("back_in") and \
                not self._near(self._search_from(f["name"])):
            # back in from a dropped line (or logged off) and no answer yet: still at the menu, mortally wounded, or
            # gone again. Where we last saw them is where they dropped — the room that killed the party, often.
            # Live 12-20 10:35, omniv1: Tommy entered the Realm, didn't answer from the menu, and the leader set off
            # 175 rooms (+ a raft errand) back to 3/632; Tommy logged off again 6 s later. Wait here instead and ask
            # again; their answer, @comeback or rejoin brings us together. (A room or two away still looks: 12-20
            # 08:55, Tommy was back in next door)
            name, m_ = f["name"], dict(self.missing.get(f["name"]) or {"t": now, "why": "dropped"})
            self._finish()
            self.missing[name] = {**m_, "quiet": now if m_.get("why") == "dropped" else None}
            s.log(f"Comeback: {name} is back in but didn't answer @where — not going back to where they dropped; "
                  f"waiting here for them")
            return
        elif f["phase"] == "asked" and now - f["t"] > 10 and not f.get("searched"):
            room = self._search_from(f["name"])
            if room:
                s.log(f"Comeback: {f['name']} didn't answer @where — going back to {room[0]}/{room[1]}, where we "
                      "last saw them")
                f.update(phase="going", room=room, t=now, searched=1, trail=self._trail_back(room))
                f.setdefault("resume_before", getattr(b, "resume", None))

                def went(ok, f=f, room=room):        # (off the window's thread — freeze hunt 12-01)
                    if not ok and self.fetch is f:
                        s.log(f"Comeback: no route back to {room[0]}/{room[1]} — carrying on")
                        self._finish()
                b.goto_bg(room, done=went)
                return
        if f["phase"] == "asked" and now - f["t"] > 30:
            s.log(f"Comeback: {f['name']} didn't say where they are — carrying on")
            return self._finish(lost=True)
        if f["phase"] == "going" and b.walking and self._here(f["name"]) and st.room != f.get("room") and \
                (self._came_in(f["name"], since=f["t"]) or (getattr(st.view, "t", 0) or 0) > f["t"]):
            # (party_sim3 12-20: a room shown — or them walking in — since we set off. The room we stood in when they
            #  left still listed a member who'd just left by 'sys goto' (or had walked in after it showed): 'Found
            #  Revolution on the way' before a step, then 20 s standing)
            # walked into them on the way to where they said they were: stop here (Dan, 2026-10-30: Buddy found
            # Revolution, got the invite — and walked on to the room Revolution had been in)
            b.stop(f"Found {f['name']} on the way")
            f["room"] = st.room
        if f["phase"] == "going" and self._meet_tick(f, now):
            return
        if f["phase"] == "going":
            if st.room == f["room"] and not b.walking and f.get("searched") and not self._here(f["name"]):
                # looking for them without an answer: not here — the next room back along our trail
                nxt = (f.get("trail") or [None])[0]
                if nxt and f["searched"] <= self.SEARCH_HOPS:
                    f["trail"] = f["trail"][1:]
                    f.update(room=nxt, t=now, searched=f["searched"] + 1)
                    s.log(f"Comeback: {f['name']} isn't here — trying {nxt[0]}/{nxt[1]}")

                    def went(ok, f=f):               # (off the window's thread — freeze hunt 12-01)
                        if not ok and self.fetch is f:
                            s.log(f"Comeback: couldn't find {f['name']} along our way back — carrying on")
                            self._finish(lost=True)
                    b.goto_bg(nxt, done=went)
                    return
                s.log(f"Comeback: couldn't find {f['name']} along our way back — carrying on")
                return self._finish(lost=True)
            if st.room == f["room"] and not b.walking:
                dropped = self._dropped(f["name"], since=f.get("t0") or f["t"]) \
                    if f.get("no_invite") and not f.get("summoned") else False
                if dropped is None:
                    # (12-20 hunt: no 'par' read since we set off for them — the last one may be from before the game
                    #  dropped them. Ask, and wait a few seconds for the answer before walking off)
                    pa = f.setdefault("par_asked", now)
                    if pa == now:
                        s.send("par", from_bot=True)
                    if now - pa < self.PAR_CHECK_SECS:
                        b.status = f"Found {f['name']} — checking they're still in the party"
                        return
                    dropped = False
                if dropped:
                    # (12-19, Dan: 'left a guy behind' — Dimebag held, the blind leader walked on, the game took him
                    #  out of the party; we came back, 'Found Dimebag', and walked off without inviting him)
                    self.s.log(f"Found {f['name']} — not in the party any more, inviting them back")
                    f["no_invite"] = False
                    f["phase"], f["t"] = "invite", now
                elif f.get("no_invite"):
                    self.s.log(f"Found {f['name']}")
                    rs = getattr(b, "resume", None) or {}
                    if rs.get("target") == f["room"] and not rs.get("after"):
                        b.resume, b.stop_note = None, ""   # the walk to them is done: nothing left to Rego
                    return self._finish()            # …and carry on with the trip (the loop / the Go to)
                f["phase"], f["t"] = "invite", now
            elif not b.walking and not getattr(b, "_planning", False) and now - f["t"] > 30:
                return self._finish()                # (not while its route is still being worked out: bgplan)
        if f["phase"] == "invite":
            s.send(f"invite {f['name']}", from_bot=True)
            f["phase"], f["t"] = "invited", now
        elif f["phase"] == "invited" and (f["name"] in st.party or now - f["t"] > 20):
            if f["name"] in st.party:
                return self._finish()
            # invited, and they're still not with us: they weren't where they said (a look-alike room — Evolution,
            # 2026-10-30, said 8/847 from 8/16). Never walk off without them (Dan: Revolution 'didn't care'):
            # ask again a few times, then stop and wait
            tries = f.get("tries", 0) + 1
            if tries <= self.REFIND_TRIES:
                back = f.get("back")
                s.log(f"Comeback: {f['name']} still isn't with us — asking where they are again ({tries}/{self.REFIND_TRIES})")
                self._ask_where(f["name"])
                self.fetch.update(back=back, tries=tries)
                return
            if self._sysg_regroup(f):
                return
            self.fetch = None
            b.stop(f"Stopped: lost {f['name']} — they never turned up where they said. Waiting for them "
                   f"(Rego carries on without them)")
            s.on_alert(f"Lost {f['name']} — stopped and waiting")

    SYSG_WAIT = 120              # last-ditch sys goto regroup: how long to wait at the landing for the lost one

    def _sysg_regroup(self, f) -> bool:
        """Last ditch on a realm with goto's (Dan, 12-28: Omni, Tank teleported away in a pitch-black plane and kept
        answering @where with the room it left — the party sat 14 h): everyone 'sys goto sil', the lost one too
        ('@do'), regroup where it lands, then carry on. Once per search."""
        cfg, s, b = self.cfg, self.s, self.s.bot
        if f.get("sysg_tried") or not getattr(cfg, "sys_gotos", False) or not self.leading() or s.state.dead:
            return False
        cmds = [c.strip().lower() for c in re.split(r"[,\s]+", getattr(cfg, "sys_goto_cmds", "") or "") if c.strip()]
        if not cmds:
            return False
        what = f"sys goto {next((c for c in cmds if c.startswith('sil')), cmds[0])}"
        resume = getattr(b, "resume", None)
        if b.walking:
            b.stop(f"Stopped: regrouping with {f['name']} by '{what}'")
            resume = getattr(b, "resume", None) or resume
        names = list(dict.fromkeys(f.get("names") or [f["name"]]))
        who = ", ".join(names)
        s.log(f"Comeback: {who} can't be found — last try: the whole party '{what}', {who} too, "
              f"and regroup where it lands")
        for n in names:
            s.send(f"/{n} @do {what}", from_bot=True)
        s.send(what, from_bot=True)                  # (before_send: '@party sys goto …' to the ones here)
        tp = getattr(self, "teleport", None)
        if tp is not None and self.teleport_active():
            for n in names:
                if n not in tp["members"]:
                    tp["members"].append(n)
                tp["gone"].add(n)
        now = time.time()
        f.update(phase="sysg", t=now, sysg_tried=True, sysg_resume=resume, names=names, sysg_what=what,
                 sysg_do={n: now for n in names}, sysg_inv=now)   # (invites from 15 s on: they need time to land)
        return True

    def _sysg_tick(self, f) -> bool:
        s, b, st, now = self.s, self.s.bot, self.s.state, time.time()
        names = list(f.get("names") or [f["name"]])
        party = st.party or {}
        left = [n for n in names if not any(p.lower() == n.lower() and (rec or {}).get("t", 0) > f["t"]
                                            for p, rec in party.items())]
        for n in names:
            if n not in left and self.missing.pop(n, None) is not None:
                s.log(f"Comeback: {n} is back after the sys goto")
        f["names"] = left
        if not left:
            self.fetch = None
            s.log("Comeback: everyone's back after the sys goto — carrying on")
            if f.get("sysg_resume") and not b.walking:
                b.resume = f["sysg_resume"]
                b.rego()
            return True
        if now - f.get("sysg_inv", 0) > 15 and not st.in_combat:
            # (a pitch-black landing hides who's here — Omni 12-29: invite anyway, "isn't here" costs nothing)
            f["sysg_inv"] = now
            for n in left:
                s.send(f"invite {n}", from_bot=True)
        for n in left:
            if now - f.setdefault("sysg_do", {}).get(n, 0) > 45 and f.get("sysg_what"):
                f["sysg_do"][n] = now                # (busy in a fight the first time: "not while in combat")
                s.send(f"/{n} @do {f['sysg_what']}", from_bot=True)
        if now - f["t"] > self.SYSG_WAIT:
            self.fetch = None
            if f.get("sysg_resume"):
                b.resume = f["sysg_resume"]
            who = ", ".join(left)
            b.stop(f"Stopped: lost {who} — not even a sys goto brought them back. Waiting for them "
                   f"(Rego carries on without them)")
            s.on_alert(f"Lost {who} — stopped and waiting")
            return True
        b.status = f"Waiting for {', '.join(left)} after the sys goto"
        return True

    REGROUP_SECS = 300           # a member (still online) out of the party this long: everyone sys goto's and regroups

    def _regroup_check(self):
        """Dan, 12-29: "Mudpilot unless the party member is offline should never leave one behind. Worst case if it
        can't sort it out it needs to @everybody to sys goto sil and regroup." (Omni: Tank and Tommy were apart from
        the leader 50 minutes after a dark sys goto — the searches took turns, Tank then Tommy then Tank, and none
        ever got as far as the last-ditch sys goto.) Anyone still online who's been out of the party 5 minutes:
        the whole party sys goto's and regroups there. Once per 30 minutes."""
        cfg, s, b, st = self.cfg, self.s, self.s.bot, self.s.state
        if not getattr(cfg, "sys_gotos", False) or not self.leading() or st.dead or st.in_combat:
            return
        if getattr(cfg, "hands_off", False) or not getattr(cfg, "party_comeback", True):
            return
        f = self.fetch
        if f and f.get("phase") == "sysg":
            return
        now = time.time()
        if now - getattr(self, "_regroup_at", 0) < 1800:
            return
        party = {n.lower() for n in (st.party or {})}
        late = []
        for n, m in list(self.missing.items()):
            if n.lower() in party or m.get("why") in ("dropped", "lost") or self.is_dismissed(n):
                continue
            if now - (m.get("t") or now) >= self.REGROUP_SECS:
                late.append(n)
        tp = getattr(self, "teleport", None)
        if tp and tp.get("gone") and now - tp["t"] >= self.REGROUP_SECS:
            late += [n for n in tp["gone"] if n.lower() not in party and not self.offline(n)]
        late = [n for n in dict.fromkeys(late) if not self.offline(n)]
        if not late:
            return
        self._regroup_at = now
        if f:
            if f.get("phase") == "going" and f.get("room"):
                b.call_off_goto(f["room"], f"Regrouping by sys goto instead of walking to {f['name']}")
            resume = f.get("resume_before") or getattr(b, "resume", None)
        else:
            resume = getattr(b, "resume", None)
        g = {"name": late[0], "names": late, "phase": "asked", "t": now, "resume_before": resume}
        if resume and not getattr(b, "resume", None):
            b.resume = resume
        self.fetch = g
        if not self._sysg_regroup(g):
            self.fetch = f                           # (no sys goto here: carry on as before)

    def _near(self, room, hops=2) -> bool:
        """`room` is at most `hops` exits from where we stand (and no teleport of ours in between)."""
        here, w = self.s.state.room, self.s.world
        if not room or not here or self.teleport_active():
            return False
        ring, seen = {tuple(here)}, {tuple(here)}
        for _ in range(hops):
            ring = {tuple(ex.to) for r in ring for ex in ((w.room(r).exits if w.room(r) else {}) or {}).values()
                    if getattr(ex, "to", None)} - seen
            if tuple(room) in ring:
                return True
            seen |= ring
        return False

    PAR_CHECK_SECS = 8
    QUIET_REASK = 30            # back in from a dropped line and no @where answer: ask again this often (while held)

    def _dropped(self, name, since=None):
        """We lead, and a 'par' read since the trip began doesn't list them: out of the party. None = no 'par' read
        since `since` (the trip to them began) — the one we have may be from before they were dropped.
        (12-20 hunt: not 'leading()' — in a party of two, the member dropped leaves 'You are not in a party', which
        also clears our own-party flag; it still has to invite them. Never someone we follow / followed.)"""
        st = self.s.state
        if getattr(self.s.bot.x, "_following", None) or self._our_leader(name):
            return False
        at = getattr(st, "party_read_at", 0) or 0
        if since is not None and at <= since:
            return None
        if time.time() - at > 60:
            return False if since is None else None
        return not any(p.lower() == name.lower() for p in (st.party or {}))

    def _prune_back(self):
        """0.8.179: a 'dropped' member who's back in the party (seen in a 'par' since) or standing here isn't
        missing any more. Evolution noted Buddy 'dropped' while following him, Buddy was back 22 s later, and the
        note (only cleared when we lead) held Evolution's walk 'waiting for Buddy (regrouping)' with all three
        grouped up at 100% (2026-11-12)."""
        party = self.s.state.party or {}
        for n, m in list(self.missing.items()):
            if m.get("why") == "lost" and time.time() - m["t"] > self.AWAY_SECS:
                del self.missing[n]                  # (given up on, and not back in 15 min: forgotten)
                continue
            if m.get("why") not in ("dropped", "lost") or (self.fetch and self.fetch.get("name") == n):
                continue
            back = any(p.lower() == n.lower() and (rec or {}).get("t", 0) > m["t"] for p, rec in party.items())
            v = self.s.state.view
            # (0.8.224, real logs 9 of 9: the room display from BEFORE the disconnect still listed them — only one
            #  drawn since counts as "standing here")
            if back or (self._here(n) and v is not None and (getattr(v, "t", 0) or 0) > m["t"]):
                self.s.log(f"Comeback: {n} is back with us — not waiting any more")
                del self.missing[n]

    def _next_queued(self):
        q = self.__dict__.setdefault("queued", [])
        while q:
            n = q.pop(0)
            # (review 12-20: a member who never left the party — didn't follow a walk-through exit, left behind with a
            #  bare @wait — is listed by every 'par'; that isn't them coming back. Queued behind another fetch, the
            #  first 'par' dropped them from the queue and nobody went for them)
            if n in self.missing and (self.missing[n].get("in_party") or not any(
                    p.lower() == n.lower() and (rec or {}).get("t", 0) > self.missing[n]["t"]
                    for p, rec in (self.s.state.party or {}).items())):
                return n
        return None

    def _finish(self, lost=False):
        f, self.fetch = self.fetch, None
        if f:
            self.missing.pop(f["name"], None)
            if lost and not f.get("no_invite") and not getattr(self.s.bot.x, "_following", None):
                # gave up looking without finding them: a dropped line takes longer than the search (a reconnect is
                # 60 s + the login). Keep them noted so their "just entered the Realm" still asks @where and
                # invites them back (bug hunt 11-29, deaths 1: Buddy 11-19, Revolution 11-28 — the leader walked
                # off and never took them back)
                self.missing[f["name"]] = {"t": time.time(), "why": "lost"}
                self.s.log(f"Comeback: will invite {f['name']} back if they log back in")
            nxt = self._next_queued()
            if nxt:
                self.s.log(f"Comeback: {f['name']} is back — now fetching {nxt}")
                in_p = (self.missing.get(nxt) or {}).get("in_party")
                self._ask_where(nxt)
                self.fetch["back"] = f.get("back")       # (and afterwards, on to where we were going)
                if in_p and any(p.lower() == nxt.lower() for p in (self.s.state.party or {})):
                    self.fetch["no_invite"] = True       # still in the party: walk to them, no invite
                return
            back = f.get("back")
            bh = getattr(getattr(self.s, "bosshunt", None), "active", None)
            if bh and not bh.get("arrived") and not bh.get("killed") and not self.s.state.dead:
                # (Dan, 12-29, Omni: a boss hunt on its way there is where we're going now — the fetch's 'back' was
                #  the trip from before the hunt, and the golem walk ended at the Pier instead)
                room = tuple(bh["room"])
                if not self.s.bot.walking or getattr(self.s.bot, "_goto_target", None) != room:
                    self.s.log(f"Comeback: carrying on with the boss hunt to {room[0]}/{room[1]}")
                    self.s.bot.goto_bg(room)
                back = None
            elif back and back[0] == "goto" and not self.s.state.dead:
                er = getattr(self.s.bot, "errands", None)
                if er is not None and getattr(er, "active", None) and self.s.bot.walking:
                    # (12-24, sunstone run: the saracen-head farm had already walked on — "carrying on" to the Go to's
                    #  end overrode it and the party walked to the sergeant with no heads; the errand ends there anyway)
                    self.s.log(f"Comeback: the errand on the way to {back[1][0]}/{back[1][1]} carries on")
                elif not self.s.bot.walking or (self.s.bot.path and self.s.bot.path.title.startswith("Go to ")
                                                and getattr(self.s.bot, "_goto_target", None) != back[1]):
                    self.s.log(f"Comeback: carrying on to {back[1][0]}/{back[1][1]}")
                    self.s.bot.goto_bg(back[1], then=back[2] if len(back) > 2 else None)
            elif back and not self.s.bot.walking and not self.s.state.dead:
                self.s.log(f"Comeback: back to {back[0].title}")
                self.s.bot.start_path(back[0], loop=True, checked=True)
            elif not back and f.get("resume_before") and not self.s.bot.walking:
                self.s.bot.resume = f["resume_before"]   # we were stopped: Rego still carries on with the loop
