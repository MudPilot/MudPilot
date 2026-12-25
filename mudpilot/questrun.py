"""Quest guide → Run it: walk a quest flag's steps by itself, for you alone or the whole party.

Dan, 12-24: "he said that it'll do quests for entire parties too… would be a cool feature as opposed to manually
building each quest in the multi goto's" / "i'd like that to be an option for us on mp also." Built from the idea, not
from anyone's code (borrowed-ideas rule). Game fact from Dan: "The kill step lands for everyone in the room, not just
the person that lands the kill blow."

The steps come from MME (WorldDB.quest_steps: talk to someone about a word, a room command, kill a monster), the
flags from 'abil' (yours) and party sync (your party's MudPilots tell each other their quest flags). Each round:

  1. Which step: the lowest flag in the party (just yours when it's solo) picks the step whose 'from' it's at.
     Everyone past it is done with that one.
  2. What it needs: your level; items it asks for — for everyone the step is for (Dan, 12-24: "some quests require
     items that need to be gotten individually, gleaming shard for the good 3rd quest"). Members are asked '@have';
     whoever lacks one gets it handed over ('give X to Y') once you're carrying a spare; otherwise you fetch / farm
     another (the same errands a Go to uses: shop, ask, or hunting the monster that drops it), round and round until
     everyone has one — a member whose own MudPilot loots one counts as soon as their '@have' says yes.
  3. There: a Go to the step's room — the party comes along as on any Go to.
  4. The step: a talk / room command is sent by you, and each member who still needs it is told '@do <command>';
     a kill waits in the room (the fight is the bot's own) until that monster dies — it counts for everyone here.
     Not here yet: waits for it to come back (up to KILL_WAIT).
  5. Did it work: 'abil' read, the party asked to check their flags (@mpsync qwatch). Someone's flag went up →
     next step. Not → the step again, up to TRIES; then it stops and says why.

Done when nobody in the party needs another step — or at the step you marked 'stop here' (Dan, 12-24: "the option to
see the list of quest steps and stop at a certain point, not all of them should be done afk"). Stop (or Hands off, a
hang-up, a death) ends it."""
from __future__ import annotations

import re
import time

SKILL_TRIES = 50       # a step that rolls a stat ('peruse red book' vs intellect): tried this many times
TRIES = 3              # a step that doesn't move anyone's flag this many times: stop
CHECK_SECS = 14.0      # after a step: this long for the flags to come back
SETTLE_SECS = 2.5      # out of combat this long after arriving before the step
KILL_WAIT = 600.0      # a kill step whose monster isn't here: wait this long for it
LOOK_EVERY = 30.0      # …looking this often
STALL_SECS = 60.0      # not walking, not planning, not there: the Go to failed
START_GRACE = 12.0
DO_GAP = 1.2           # between the '@do' telepaths to members
AFTER_DO = 2.0         # after the last one, before reading the flags
HAVE_SECS = 8.0        # members' '@have' answers
NO_RE = re.compile(r"\b(?:no|not|none|nope|don'?t|doesn'?t)\b", re.I)


class QuestRun:
    def __init__(self, session):
        self.s = session
        self.run: dict | None = None
        self.on_change = None

    # ------------------------------------------------------------ flags
    def _mine(self, ab):
        st, cfg = self.s.state, self.s.settings
        cur = st.abil_rows.get(("granted", int(ab))) or st.abil_rows.get(("total", int(ab)))
        if cur:
            return int(cur[0])
        v = (cfg.known_abils or {}).get(str(ab))
        try:
            return int(v) if v is not None else None
        except (TypeError, ValueError):
            return None

    def members(self) -> list:
        me = (self.s.settings.my_name or "").lower()
        return [n for n in (self.s.state.party or {}) if n.lower() != me]

    def flags(self, ab, party=None) -> dict:
        """{name: flag value or None} — you, and (party run) each member. A member whose MudPilot hasn't told us
        their flags: None (unknown — they're treated as needing every step from the start)."""
        r = self.run
        party = (r.get("party") if r else True) if party is None else party
        me = self.s.settings.my_name or "me"
        out = {me: self._mine(ab)}
        if party:
            try:
                q = {k.lower(): v for k, v in self.s.partysync.quest_flags().items()}
            except Exception:
                q = {}
            from .questnames import for_alignment
            pl = getattr(self.s, "players", None)
            for n in self.members():
                try:
                    al = ((pl.get(n, create=False) if pl is not None else None) or {}).get("alignment") or ""
                    if al and not for_alignment(self.s.world, ab, al):
                        continue                    # (an evil member can't do the neutral quest — they just come along)
                except Exception:
                    pass
                v = (q.get(n.lower()) or {}).get(str(ab))
                out[n] = int(v) if v is not None else None
        return out

    # ------------------------------------------------------------ steps
    def steps(self, ab) -> list:
        """MME's steps for this flag that move it to a set value, for your class: [{from, to, how, cmd, kill,
        where, req}] in order."""
        w = self.s.world
        out, seen = [], set()
        for s_ in (getattr(w, "quest_steps", {}) or {}).get(int(ab)) or []:
            if s_.get("add"):
                continue
            q = s_["req"]
            # (Dan 12-25: a leader who's done the quest walks a smaller one through it — a step for anyone in the
            #  party's class / race stays; the '@do' goes to whoever still needs it)
            from .questnames import fits_party
            if not fits_party(w, q):
                continue
            frm = 0
            for a, v in (q.get("abil_eq") or []) + (q.get("abil") or []):
                if int(a) == int(ab):
                    frm = int(v)
            key = (frm, s_["value"], s_["how"])
            if key in seen or not s_.get("where"):
                continue
            seen.add(key)
            out.append({"from": frm, "to": int(s_["value"]), "how": s_["how"], "cmd": s_.get("cmd"),
                        "kill": s_.get("kill"), "where": tuple(s_["where"][0]), "req": q})
        out.sort(key=lambda x: (x["to"], x["from"]))
        return out

    def next_step(self, ab, fl=None):
        """The step the party's lowest flag is at (None = everyone's done). Who it's for: the names at its 'from'
        (a step that wants 'at least N' takes anyone from N up to just under its 'to')."""
        fl = fl if fl is not None else self.flags(ab)
        steps = self.steps(ab)
        if not steps:
            return None, []
        last = max(s["to"] for s in steps)
        vals = {n: (v if v is not None else 0) for n, v in fl.items()}
        need = {n: v for n, v in vals.items() if v < last}
        if not need:
            return None, []
        low = min(need.values())
        cands = [s for s in steps if s["from"] <= low < s["to"]]
        if not cands:
            return {"gap": low}, [n for n, v in need.items() if v == low]   # (MME knows no step from here)
        exact = [s for s in cands if s["from"] == low]
        st_ = (exact or cands)[0]
        who = [n for n, v in need.items() if st_["from"] <= v < st_["to"]]
        return st_, who

    # ------------------------------------------------------------ start / stop
    def start(self, ab, party=True, stop_before=None) -> str:
        """stop_before: (from, to) of a step not to do — the run stops when that's the next one."""
        s = self.s
        if self.run:
            return "a quest run is already going"
        if not s.telnet.connected:
            return "not connected"
        if getattr(s.settings, "hands_off", False):
            return "Hands off is on"
        if not self.steps(ab):
            return "MME has no steps for that quest flag for your class and race"
        try:
            from .questnames import align_warning
            aw = align_warning(s.world, ab, getattr(s.state, "alignment", "") or "")
            if aw and not (party and self.members()):
                return aw.lstrip("⚠ ")              # (every step checks it: nothing would happen)
            if aw:
                s.log(f"Quest run: {aw.lstrip('⚠ ')} — the party members it fits still get their steps")
        except Exception:
            pass
        party = bool(party and self.members())
        self.run = {"ab": int(ab), "party": party, "phase": "check", "t": time.time(), "tries": {}, "step": None,
                    "who": [], "asked": 0.0, "before": None, "stop_before": tuple(stop_before) if stop_before else None}
        name = self.qname(ab)
        s.log(f"Quest run: {name}" + (f" for the party ({', '.join([s.settings.my_name or 'me'] + self.members())})"
                                      if party else " (just you)"))
        self._read_flags()
        self._changed()
        return ""

    def qname(self, ab):
        from .questnames import title
        try:
            return title(self.s.world, ab, self.s.state.abil_names.get(int(ab)) or "")
        except Exception:
            return self.s.state.abil_names.get(int(ab)) or f"quest flag {ab}"

    def cancel(self, why="Stopped"):
        if not self.run:
            return
        ab = self.run["ab"]
        self.run = None
        self.s.log(f"Quest run ({self.qname(ab)}) stopped: {why}")
        self._changed()

    def _fail(self, why):
        ab = self.run["ab"] if self.run else 0
        self.cancel(why)
        msg = f"Quest run ({self.qname(ab)}) stopped: {why}"
        self.s.bot.status = msg
        try:
            self.s.on_alert(msg)
        except Exception:
            pass

    def note_stop(self, why):
        """Bot.stop: your Stop (or a hang-up, death, Hands off) ends the run too."""
        if self.run and (why.startswith("Stopped by you") or "died" in why.lower() or "hung up" in why.lower()
                         or "hands off" in why.lower()):
            self.cancel(why)

    def status_text(self) -> str:
        r = self.run
        if not r:
            return ""
        st_ = r.get("step")
        what = {"check": "checking flags", "items": "getting what the step needs", "go": "going to the step",
                "walking": "walking to the step", "settle": "at the step", "do": "doing the step",
                "kill": "waiting for the kill", "verify": "checking it worked"}.get(r["phase"], r["phase"])
        return f"Quest run {self.qname(r['ab'])}: {what}" + (f" — {st_['how']}" if st_ else "")

    def _changed(self):
        cb = self.on_change
        if cb:
            try:
                cb()
            except Exception:
                pass

    def _read_flags(self):
        s, r = self.s, self.run
        r["asked"] = time.time()
        r["before"] = self.flags(r["ab"])
        try:
            s.send("abil", from_bot=True)
        except Exception:
            pass
        if r["party"]:
            try:
                s.partysync.quest_watch(120)
            except Exception:
                pass

    # ------------------------------------------------------------ per tick
    def _tell_party(self):
        """The party's MudPilots show this run in their tracker panel: '@mpsync quest <flag> <from> <to>' when the
        step changes, 'quest off' when the run's over."""
        r = self.run
        st_ = (r or {}).get("step") or {}
        sb = tuple(r.get("stop_before") or ()) if r else ()
        # (+ the 'stop here' step, so members' trackers end there too — Dan 12-25)
        key = (r["ab"], st_.get("from"), st_.get("to"), sb) if r and r.get("party") and "from" in st_ else None
        if key == getattr(self, "_told", None):
            return
        old, self._told = getattr(self, "_told", None), key
        if key is None and old is None:
            return
        msg = (f"@mpsync quest {key[0]} {key[1]} {key[2]}" + (f" stop {key[3][0]} {key[3][1]}" if key[3] else "")) \
            if key else "@mpsync quest off"
        for n in (self.members() if key else getattr(self, "_told_to", [])):
            try:
                self.s.send(f"/{n} {msg}", from_bot=True)
            except Exception:
                pass
        self._told_to = self.members() if key else []

    def tick(self):
        try:
            self._tell_party()
        except Exception:
            pass
        r = self.run
        if not r:
            return
        s, b, st = self.s, self.s.bot, self.s.state
        now = time.time()
        if not s.telnet.connected or getattr(s.settings, "hands_off", False):
            return self.cancel("not connected" if not s.telnet.connected else "Hands off")
        ab = r["ab"]
        ph = r["phase"]
        if ph in ("check", "verify"):
            if self._still_waiting(r, now):
                return
            if ph == "verify":
                key = (r["step"]["from"], r["step"]["to"]) if r.get("step") else None
                if self._moved(r):
                    s.log(f"Quest run: {r['step']['how']} — done ({self._flag_note(ab)})")
                elif key:
                    n = r["tries"].get(key, 0) + 1
                    r["tries"][key] = n
                    if n >= (SKILL_TRIES if self._skill_check(r["step"]) else TRIES):
                        return self._fail(f"'{r['step']['how']}' didn't move anyone's flag after {n} tries")
                    s.log(f"Quest run: {r['step']['how']} — no flag moved yet; again ({n}/"
                          f"{SKILL_TRIES if self._skill_check(r['step']) else TRIES})")
            bb = r.get("brb")
            if bb and bb.get("went") and ph == "verify" and self._moved(r):
                return self._brb_back(r, now)
            step, who = self.next_step(ab)
            if not step:
                self.run = None
                msg = f"Quest run: {self.qname(ab)} — done for " + ("the whole party" if r["party"] else "you")
                s.log(msg)
                b.status = msg
                try:
                    s.on_alert(msg)
                except Exception:
                    pass
                self._changed()
                return
            sb = r.get("stop_before") if "gap" not in step else None
            if sb and (step["from"], step["to"]) == sb or (sb and step["to"] >= sb[1]):
                self.run = None
                msg = (f"Quest run: {self.qname(ab)} — stopped before '{step['how']}' ({step['from']} → {step['to']}), "
                       f"as you marked")
                s.log(msg)
                b.status = msg
                try:
                    s.on_alert(msg)
                except Exception:
                    pass
                self._changed()
                return
            if "gap" in step:
                return self._fail(f"MME has no step for {self.qname(ab)} at {step['gap']} ({', '.join(who)}) — "
                                  f"do this part by hand, then Run it again")
            r.update(step=step, who=who, phase="items", t=now, have={}, have_asked=0.0)
            s.log(f"Quest run: next step {step['from']} → {step['to']}: {step['how']}"
                  + (f" (for {', '.join(who)})" if r["party"] else ""))
            self._changed()
            return
        step = r["step"]
        if ph == "items":
            lvl = st.level or s.settings.char_level or 0
            need_lvl = int(step["req"].get("level") or 0)
            if need_lvl and lvl and lvl < need_lvl:
                return self._fail(f"'{step['how']}' needs level {need_lvl} (you're {lvl})")
            if b.walking or getattr(b, "_planning", False) or st.in_combat or \
                    (b.errands.active or b.errands.asking):
                return
            have = b.held_items() or set()
            items = self._order_items(list(step["req"].get("items") or []))
            if items and r["party"]:
                todo = self._members_items(r, step, items, have, now)
                if todo is True:
                    return                          # asking / handing over
                if todo:
                    num, member = todo
                    if num in self._death():
                        return self._kill_for(r, step, num, now)   # (everyone in the room gets one as it dies)
                    if num in have:
                        return
                    # nobody spare: one for everyone short, in one go (12-24, Dan's sunstone wristband run with four:
                    # a saracen head each, a dwarven ale each — one trip, not one per member), then round again to
                    # hand them over
                    if r.get("fetched_for") != num:
                        r["fetched_for"] = num
                        return self._fetch_for_all(r, step, num, now)
                    return
            missing = [i for i in items if i not in have]
            kill_ = [i for i in missing if i in self._death()]
            if kill_:
                return self._kill_for(r, step, kill_[0], now)
            npc_ = [i for i in missing if (getattr(s.world, "npc_gives", None) or {}).get(i)]
            if npc_ and not r.get("fetched"):
                r["fetched"] = True                 # (Tolgard's heavy box: you ask for it yourself)
                return self._fetch_for_all(r, step, npc_[0], now)
            if missing and not r.get("fetched"):
                from types import SimpleNamespace
                where = step["where"]
                mp = SimpleNamespace(title=f"Go to {where[0]}/{where[1]}", steps=[])
                b._goto_target = where
                ok, why = b.errands.plan(mp, False, missing)
                r["fetched"] = True
                if not ok:
                    return self._fail(f"'{step['how']}' needs {', '.join(s.world.item_name(i) for i in missing)} "
                                      f"— {why}")
                r.update(phase="walking", t=now, target=where, idle=None, back="items")
                self._changed()
                return
            r.update(phase="go", t=now, fetched=False)
            return
        if ph == "go":
            if getattr(b, "_planning", False) or st.in_combat:
                return
            where = step["where"]
            r["target"] = where
            if st.room and tuple(st.room) == where:
                r.update(phase="settle", t=now)
                return
            r.update(phase="planning", t=now)
            self._changed()

            def fn(ask, room=where):
                b._goto_by_next = "questrun.go"
                return b.goto(room, ask=ask)

            def done(ok, err, step=step):
                rr = self.run
                if not rr or rr.get("step") is not step:
                    return
                if err is not None:
                    return self._fail(f"error planning the route ({err})")
                if not ok:
                    if st.room and tuple(st.room) == rr.get("target"):
                        rr.update(phase="settle", t=time.time())
                        return
                    if self.members() and not rr.get("brb"):
                        return self._brb_start(rr, time.time())   # (only you get through: go alone, come back)
                    return self._fail(getattr(b, "no_route_msg", "") or "no route from here")
                rr.update(phase="walking", t=time.time(), idle=None)
                self._changed()
            from . import bgplan
            bgplan.plan(s, fn, done, after=getattr(s, "tk_after", None))
            return
        if ph == "planning":
            return
        if ph == "walking":
            if st.room and tuple(st.room) == r.get("target") and not b.walking and not b.errands.active:
                back_ = r.pop("back", None)
                if back_ == "brbinvite":
                    r.update(phase="brbinvite", t=now, inv_t=0.0, inv_n=0, told=False)
                    return
                if back_ == "killfor":
                    r.update(phase="killfor", t=now, looked=now, fought=False)
                    return
                if back_ == "npcask":
                    r.update(phase="npcask", t=now, npc_i=-1, npc_t=0.0)
                    return
                if back_ == "items":
                    # (asked again: a member may have looted one while we farmed — their own MudPilot picks it up)
                    r.update(phase="items", t=now, fetched_for=None, have_asked=0.0,
                             have={k: v for k, v in (r.get("have") or {}).items() if v})
                    return
                r.update(phase="settle", t=now)
                return
            busy = (b.walking or getattr(b, "_planning", False) or st.in_combat
                    or getattr(b, "_pending_goto", None) or getattr(b, "_pending_abil", None)
                    or b.errands.active or b.errands.asking
                    or (getattr(s, "comeback", None) is not None and getattr(s.comeback, "fetch", None)))
            if busy or now - r["t"] < START_GRACE:
                r["idle"] = None
                return
            r["idle"] = r.get("idle") or now
            if now - r["idle"] > STALL_SECS:
                if r.get("back") == "items" and not b.errands.active:
                    # (12-24, Dan: the head farm was stopped by a hand move and a bank trip; the run took "not walking"
                    #  for "errand done" and walked to the sergeant with no heads) — check the items again
                    r.pop("back", None)
                    r.update(phase="items", t=now, fetched=False, fetched_for=None, have_asked=0.0, idle=None,
                             have={k: v for k, v in (r.get("have") or {}).items() if v})
                    s.log("Quest run: the errand for the step's items stopped — checking the items again")
                    return
                if r.get("target") and st.room and tuple(st.room) != r["target"]:
                    r.update(phase="go", t=now)       # (an errand finished somewhere else: on to the step's room)
                    r["idle"] = None
                    r["regos"] = r.get("regos", 0) + 1
                    if r["regos"] > 3:
                        return self._fail(f"couldn't get to the step ({(b.status or 'not walking')[:80]})")
                    return
                return self._fail(f"the Go to stopped short ({(b.status or 'not walking')[:80]})")
            return
        if ph == "npcask":
            return self._npc_ask_tick(r, now)
        if ph == "settle":
            if st.in_combat or b.walking:
                r["t"] = now
                return
            if now - r["t"] < SETTLE_SECS:
                return
            if step.get("kill") or not step.get("cmd"):
                r.update(phase="kill", t=now, looked=now, fought=False)
            else:
                r.update(phase="do", t=now, sent=False, do_i=0, do_t=0.0)
            return
        if ph == "do":
            if st.in_combat:
                return
            if not r["sent"]:
                r["before"] = self.flags(r["ab"])
                me_ = s.settings.my_name or "me"
                if not r["party"] or me_ in r["who"] or not r["who"]:
                    s.send(step["cmd"])             # (past it already: only the members do it)
                r["sent"] = True
                r["do_t"] = now
                return
            others = [n for n in r["who"] if n != (s.settings.my_name or "me")] if r["party"] else []
            if r["do_i"] < len(others):
                if now - r["do_t"] < DO_GAP:
                    return
                n = others[r["do_i"]]
                s.send(f"/{n} @do {step['cmd']}", from_bot=True)
                r["do_i"] += 1
                r["do_t"] = now
                return
            if now - r["do_t"] < AFTER_DO:
                return
            self._read_flags()
            r.update(phase="verify")
            return
        if ph == "brbgo":
            return self._brb_go_tick(r, now)
        if ph == "brbinvite":
            return self._brb_invite_tick(r, now)
        if ph == "killfor":
            return self._killfor_tick(r, now)
        if ph == "kill":
            name = self._kill_name(step)
            here = [m for m, _r in (st.view.monsters if st.view else [])] if st.view else []
            there = name and any(name in (m or "").lower() for m in here)
            if st.in_combat:
                r["fought"] = r["fought"] or bool(there) or r.get("fought")
                r["t"] = now
                return
            if there:
                r["fought"] = True
                return                              # the bot's fight starts on its own
            if r.get("fought"):
                if r.get("before") is None:
                    r["before"] = self.flags(r["ab"])
                self._read_flags()
                r.update(phase="verify")
                return
            if r.get("before") is None:
                r["before"] = self.flags(r["ab"])
            if now - r["t"] > KILL_WAIT:
                return self._fail(f"waited {int(KILL_WAIT // 60)} min and no {name or 'monster'} came")
            b.status = f"Quest run: waiting for the {name or 'monster'} ({step['how']})"
            if now - r.get("looked", 0) > LOOK_EVERY:
                r["looked"] = now
                s.send("l", from_bot=True)
            return

    # ------------------------------------------------------------ brb: a step only you can get to
    BRB_MINS = 15
    INVITE_EVERY = 15.0
    REJOIN_WAIT = 90.0

    def _brb_start(self, r, now):
        """The party can't get to the step (Jorah's transport to the Grey Lord lets only the neutral quester through):
        tell the party's MudPilots 'brb' (sit tight, no @comeback), disband, go alone; back here afterwards to pick
        them up (Dan 12-25)."""
        s, st = self.s, self.s.state
        names = self.members()
        back = tuple(st.room) if st.room else None
        if not back:
            return self._fail(getattr(s.bot, "no_route_msg", "") or "no route from here")
        r["brb"] = {"back": back, "members": names, "t": now, "went": False}
        for n in names:
            s.send(f"/{n} @mpsync brb {self.BRB_MINS}", from_bot=True)
        s.log(f"Quest run: only I can get to '{r['step']['how']}' — telling {', '.join(names)} I'll be right back, "
              f"leaving the party here ({back[0]}/{back[1]}) and coming back for them")
        r.update(phase="brbgo", t=now, sent_disband=False)
        self._changed()

    def _brb_go_tick(self, r, now):
        s, st = self.s, self.s.state
        if not r.get("sent_disband"):
            if now - r["t"] < DO_GAP * max(1, len(r["brb"]["members"])):
                return                              # (the brb telepaths land before the disband)
            r["sent_disband"] = True
            s.send("disband", from_bot=True)
            try:
                s.comeback.solo()                   # (nobody waited for or fetched while I'm away)
            except Exception:
                pass
            r["t"] = now
            return
        if self.members() and now - r["t"] < 6:
            return                                  # (the game's "disbanded" line)
        r["brb"]["went"] = True
        r.update(phase="go", t=now)

    def _brb_back(self, r, now):
        s, b = self.s, self.s.bot
        back = tuple(r["brb"]["back"])
        r["brb"]["went"] = False
        s.log(f"Quest run: done there — going back to {back[0]}/{back[1]} for {', '.join(r['brb']['members'])}")
        if s.state.room and tuple(s.state.room) == back:
            r.update(phase="brbinvite", t=now, inv_t=0.0, inv_n=0, told=False)
            return
        r.update(phase="walking", t=now, target=back, idle=None, back="brbinvite")
        b.goto_bg(back, done=lambda ok, r=r: ok or self.run is not r
                  or self._fail(f"no way back to the party at {back[0]}/{back[1]} — they're waiting there"))
        self._changed()

    def _brb_invite_tick(self, r, now):
        s, st = self.s, self.s.state
        names = r["brb"]["members"]
        if not r.get("told"):
            r["told"] = True
            for n in names:
                s.send(f"/{n} @mpsync brb off", from_bot=True)
                try:
                    s.comeback.undismiss(n)
                except Exception:
                    pass
            r["inv_t"] = now - self.INVITE_EVERY + 3   # (first invite 3 s after 'brb off')
            return
        inp = {n.split()[0].lower() for n in (st.party or {})}
        left = [n for n in names if n.lower() not in inp]
        if not left or now - r["t"] > self.REJOIN_WAIT:
            if left:
                s.log(f"Quest run: {', '.join(left)} didn't join back — carrying on")
            else:
                s.log("Quest run: everyone's back in the party — carrying on")
            r.pop("brb", None)
            r.update(phase="check", asked=now, t=now)
            self._read_flags()
            return
        if now - r.get("inv_t", 0) >= self.INVITE_EVERY:
            r["inv_t"] = now
            for n in left:
                s.send(f"invite {n}", from_bot=True)

    def _wear_items(self) -> set:
        """Items worn to meet an NPC (board_fixes.ASK_WEARING: the gnomish fish-helm) — everyone in the party gets one."""
        from .board_fixes import ASK_WEARING
        names = getattr(self.s.world, "item_names", None) or {}
        return {(names.get(v) or {}).get("num") for v in ASK_WEARING.values()} - {None}

    def _death(self) -> dict:
        return getattr(self.s.world, "death_gives", None) or {}

    def _order_items(self, items) -> list:
        """A step's items in the order to get them: ones a monster's death hands out first (if you die carrying the
        rest they're gone — Dan 12-25), board_fixes.KILL_FIRST before the other kills, then the rest as MME lists them."""
        from .board_fixes import KILL_FIRST
        d, w = self._death(), self.s.world

        def key(i):
            if i not in d:
                return (2, 0)
            nm = (((w.monsters or {}).get(d[i]) or {}).get("name") or "").lower()
            return (0 if nm in KILL_FIRST else 1, 0)
        return sorted(items, key=key)

    def _kill_for(self, r, step, num, now):
        """An item handed out as a monster dies (Kai Master → Storm Spirit): go to where it stands and kill it — the
        whole party in the room, so each gets one."""
        s, b, w = self.s, self.s.bot, self.s.world
        m = (w.monsters or {}).get(self._death()[num]) or {}
        rooms = list(m.get("spawn_rooms") or [])
        if not rooms:
            try:
                rooms = [k for k, _how in w.monster_rooms(m.get("num"), 1)]
            except Exception:
                rooms = []
        name = w.item_name(num)
        if not rooms:
            return self._fail(f"'{step['how']}' needs the {name} ({m.get('name') or 'a monster'} drops it as it "
                              f"dies) — MME doesn't say where it stands")
        tries = r.setdefault("kill_tries", {})
        tries[num] = tries.get(num, 0) + 1
        if tries[num] > TRIES:
            return self._fail(f"killed the {m.get('name')} {TRIES} times and still no {name}")
        at = tuple(rooms[0])
        r.update(kill_for=num, kill_mon=(m.get("name") or "").lower())
        s.log(f"Quest run: the {name} comes from the {m.get('name')} as it dies — going to kill it at "
              f"{at[0]}/{at[1]}" + (" (the whole party in the room, so each gets one)" if r["party"] else ""))
        if s.state.room and tuple(s.state.room) == at:
            r.update(phase="killfor", t=now, looked=now, fought=False)
            return
        r.update(phase="walking", t=now, target=at, idle=None, back="killfor")
        b.goto_bg(at, done=lambda ok, r=r: ok or self.run is not r
                  or self._fail(f"no way to {at[0]}/{at[1]} for the {m.get('name')}"))
        self._changed()

    def _killfor_tick(self, r, now):
        s, b, st = self.s, self.s.bot, self.s.state
        name, num = r.get("kill_mon") or "", r.get("kill_for")
        here = [m for m, _r in (st.view.monsters if st.view else [])] if st.view else []
        there = name and any(name in (m or "").lower() for m in here)
        if st.in_combat or there:
            r["fought"] = True
            r["t"] = now
            return                                  # (the bot's fight starts on its own)
        if r.get("fought"):
            if now - r["t"] < 3:
                return                              # (the death's hand-out and the pack)
            if not r.get("packed"):
                r["packed"] = True
                s.send("i", from_bot=True)
                r["t"] = now
                return
            r.pop("packed", None)
            s.log(f"Quest run: the {name} is dead — checking for the {s.world.item_name(num)}")
            r.update(phase="items", t=now, fetched=False, fetched_for=None, have_asked=0.0,
                     have={k: v for k, v in (r.get("have") or {}).items() if v and k[1] != num})
            return
        if now - r["t"] > KILL_WAIT:
            return self._fail(f"waited {int(KILL_WAIT // 60)} min and no {name or 'monster'} came")
        b.status = f"Quest run: waiting for the {name} (for the {s.world.item_name(num)})"
        if now - r.get("looked", 0) > LOOK_EVERY:
            r["looked"] = now
            s.send("l", from_bot=True)

    def _skill_check(self, step) -> bool:
        """The step's command rolls a stat (MME 'testskill' — 'peruse red book' against intellect): it fails often and
        is simply tried again (mudinfo: "Wait 10 seconds and try again")."""
        w, cmd = self.s.world, (step or {}).get("cmd") or ""
        if not cmd or step.get("kill"):
            return False
        cf = "Room {}/{}".format(*step["where"]) if step.get("where") else None
        for tb in (getattr(w, "textblocks", {}) or {}).values():
            if cf and tb[2] != cf:
                continue
            for line in str(tb[0]).splitlines():
                if line.lower().startswith(cmd.lower() + ":") and "testskill" in line.lower():
                    return True
        return False

    def _fetch_for_all(self, r, step, num, now):
        """Get item #num for everyone the step is for who hasn't one: an NPC that hands it out (Tolgard's heavy box)
        → each of them asks; a shop → one each, bought and handed over there; a drop → farmed till there's one each."""
        s, b, w = self.s, self.s.bot, self.s.world
        me = s.settings.my_name or "me"
        hv = r.get("have") or {}
        short = [n for n in r["who"] if n != me and not hv.get((n, num))]
        mine = (me in r["who"] or not r["party"]) and num not in (b.held_items() or set())
        if not r["party"]:
            short = []
        name = w.item_name(num)
        g = next((g_ for g_ in (getattr(w, "npc_gives", None) or {}).get(num) or []
                  if self._ask_ok(g_, step)), None)
        if g:
            from .board_fixes import ASK_WEARING
            wear = ASK_WEARING.get((name or "").lower())
            wnum = ((getattr(w, "item_names", None) or {}).get(wear or "") or {}).get("num")
            if wnum and r.get("wear_for") != num and (wnum not in (b.held_items() or set()) or self.members()):
                # (3rd neutral: "wear gnomish fish-helm when going to the water spirit" — get it first)
                r["wear_for"] = num
                s.log(f"Quest run: the {name} needs the {wear} worn — getting that first")
                return self._fetch_for_all(r, step, wnum, now)
            r["wear"] = wear if wnum else None
            who = ([me] if mine else []) + short
            # (Dan 12-25: "will it get a gnomish fish helm for everybody in the party and make them wear it before going
            #  to get the ice tear?") — the helm's for everyone who walks in with us, not just the ones on the quest
            if num in self._wear_items():
                who = ([me] if num not in (b.held_items() or set()) else []) + [n for n in self.members() if n != me]
            r.update(npc=g, npc_who=who, npc_num=num)
            s.log(f"Quest run: '{g['cmd']}' at {g['room'][0]}/{g['room'][1]} gives the {name} — "
                  f"{', '.join(who)} ask{'s' if len(who) == 1 else ''}")
            if s.state.room and tuple(s.state.room) == tuple(g["room"]):
                r.update(phase="npcask", t=now, npc_i=-1, npc_t=0.0)
                return
            r.update(phase="walking", t=now, target=tuple(g["room"]), idle=None, back="npcask")
            b.goto_bg(tuple(g["room"]), done=lambda ok, r=r: ok or self.run is not r
                      or self._fail(f"no way to {g['room'][0]}/{g['room'][1]} for the {name}"))
            self._changed()
            return
        from types import SimpleNamespace
        where = step["where"]
        mp = SimpleNamespace(title=f"Go to {where[0]}/{where[1]}", steps=[])
        b._goto_target = where
        src = b.errands.source_for(num)
        n_all = len(short) + (1 if me in r["who"] else 0)
        if src and src.get("kind") in ("shop", "ask"):
            ok, why = b.errands.plan(mp, False, [num], for_members={num: short})
        else:
            ok, why = b.errands.plan(mp, False, [num], counts={num: max(1, n_all)})
        if not ok:
            return self._fail(f"'{step['how']}' needs a {name} for {', '.join(short) or me} — {why}")
        s.log(f"Quest run: getting {n_all if n_all > 1 else 'a'} {name}{'s' if n_all > 1 else ''} "
              f"({', '.join(([me] if me in r['who'] else []) + short)})")
        r.update(phase="walking", t=now, target=where, idle=None, back="items")
        self._changed()

    def _ask_ok(self, g, step) -> bool:
        """An NPC's hand-out is for the people at this step: its quest-flag need is the step's own 'from'."""
        q = g.get("req") or {}
        ab = self.run["ab"] if self.run else None
        for a, v in (q.get("abil_eq") or []) + (q.get("abil") or []):
            if int(a) == int(ab) and int(v) != int(step["from"]):
                return False
        return True

    def _npc_ask_tick(self, r, now):
        """At the NPC: the ask for each of them (ours, then '@do' to members), then the pack and '@have' again."""
        s, b = self.s, self.s.bot
        if s.state.in_combat or b.walking:
            r["t"] = now
            return
        me = s.settings.my_name or "me"
        who, g = r.get("npc_who") or [], r["npc"]
        i = r.get("npc_i", -1)
        if i == -1 and r.get("wear") and not r.get("worn"):
            r["worn"] = True                       # (the fish-helm on before the water spirit — each of us)
            me_ = s.settings.my_name or "me"
            for n in [me_] + [x for x in self.members() if x != me_]:
                s.send(f"wear {r['wear']}" if n == me else f"/{n} @do wear {r['wear']}", from_bot=n != me)
            r["npc_t"] = now
            return
        if i + 1 < len(who):
            if now - r.get("npc_t", 0) < DO_GAP:
                return
            n = who[i + 1]
            s.send(g["cmd"] if n == me else f"/{n} @do {g['cmd']}", from_bot=n != me)
            r.update(npc_i=i + 1, npc_t=now)
            return
        if now - r.get("npc_t", 0) < AFTER_DO:
            return
        num = r.get("npc_num")
        r["npc_tries"] = r.get("npc_tries", 0) + 1
        if r["npc_tries"] > TRIES:
            return self._fail(f"'{g['cmd']}' didn't hand out the {s.world.item_name(num)}")
        try:
            s.send("i", from_bot=True)
        except Exception:
            pass
        # ask the members again: they have theirs now
        r.update(phase="items", t=now, fetched_for=None, have_asked=0.0, gave_t=now,
                 have={k: v for k, v in (r.get("have") or {}).items() if v and k[1] != num})
        if num in (b.held_items() or set()) or (r["party"] and (s.settings.my_name or "me") not in (r.get("who") or [])):
            r["fetched"] = False                # (ours came: a later item may still need fetching)

    def _members_items(self, r, step, items, have, now):
        """Every member the step is for needs their own copy of each item. True = busy (asking '@have' / handing one
        over); (item, member) = nobody can hand that member one: get another; None = everyone has theirs."""
        s = self.s
        me = (s.settings.my_name or "me")
        others = [n for n in r["who"] if n != me]
        if not others:
            return None
        hv = r.setdefault("have", {})
        known = getattr(s.bot.errands, "known_have", {}) or {}
        ask = [(n, i) for n in others for i in items if (n, i) not in hv]
        for (n, i) in list(ask):
            k = known.get((n.lower(), i))
            if k and k[0] and now - k[1] < 600:
                hv[(n, i)] = True
                ask.remove((n, i))
        if ask:
            if not r.get("have_asked"):
                r["have_asked"] = now
                r["have_q"] = {(n.lower(), i) for n, i in ask}
                for n, i in ask:
                    s.send(f"/{n} @have {s.world.item_name(i)}", from_bot=True)
                return True
            if now - r["have_asked"] < HAVE_SECS:
                return True
            for n, i in ask:
                hv[(n, i)] = False                  # (no answer: count them as not having one)
        short = [(n, i) for n in others for i in items if not hv.get((n, i))]
        if not short:
            return None
        n, i = short[0]
        if i in have and i not in self._death():
            # hand ours over (we fetch our own again later — the leader's copy is checked last)
            nm = s.world.item_name(i)
            s.send(f"give {nm} to {n}")
            s.log(f"Quest run: giving the {nm} to {n} for '{step['how']}'")
            hv[(n, i)] = True
            r["gave_t"] = now
            try:
                s.send("i", from_bot=True)
            except Exception:
                pass
            return True
        if now - r.get("gave_t", 0) < 3:
            return True                             # (the pack's read after a give)
        return (i, n)

    def have_answer(self, sender, msg) -> bool:
        """'{yes: gleaming shard}' / '{no}' from a member this run asked."""
        r = self.run
        if not r or not r.get("have_q"):
            return False
        body = msg.strip().strip("{}").strip()
        w = self.s.world
        for (who, i) in list(r["have_q"]):
            if who != sender.lower():
                continue
            nm = w.item_name(i).lower()
            if nm in body.lower() or re.match(r"(?:yes|no)\b", body, re.I):
                name = next((n for n in r["who"] if n.lower() == who), sender)
                r.setdefault("have", {})[(name, i)] = not NO_RE.search(body)
                r["have_q"].discard((who, i))
                try:
                    self.s.bot.errands.known_have[(who, i)] = (r["have"][(name, i)], time.time())
                except Exception:
                    pass
                return True
        return False

    def _kill_name(self, step) -> str:
        num = step.get("kill")
        m = (self.s.world.monsters or {}).get(int(num)) if num else None
        if m:
            return (m.get("name") or "").lower()
        mm = re.match(r"^kill the (.+)$", step.get("how") or "")
        return mm.group(1).lower() if mm else ""

    PARTY_CHECK_SECS = 40.0   # a party run: members' MudPilots tell us their new flag up to this long after the ask

    def _still_waiting(self, r, now) -> bool:
        """Wait for the flags to come back before choosing the next step. 12-24 (sunstone run): one member's 1 → 2
        landed 27 s after their ask — the run had moved on at 14 s, re-did the step for them, handed them a second
        saracen head and went off to farm another. A party run waits for every member it did the step for (or 40 s);
        the first check waits for every member's flags to be known (or 10 s)."""
        age = now - r["asked"]
        if r["phase"] == "check":
            if age < 4.0:
                return True
            unknown = [n for n, v in self.flags(r["ab"]).items() if v is None] if r.get("party") else []
            return bool(unknown) and age < 10.0
        if not r.get("party"):
            return age < CHECK_SECS and not self._moved(r)
        before, now_ = r.get("before") or {}, self.flags(r["ab"])
        who = {n.lower() for n in (r.get("who") or before.keys())}
        left = [n for n, v in before.items() if n.lower() in who and not ((now_.get(n) or 0) > (v or 0))]
        if not left:
            return False
        # (members' MudPilots only report a flag that changed — no answer can mean "slow", so the whole 40 s)
        return age < self.PARTY_CHECK_SECS

    def _moved(self, r) -> bool:
        before = r.get("before") or {}
        now_ = self.flags(r["ab"])
        return any((now_.get(n) or 0) > (v or 0) for n, v in before.items() if now_.get(n) is not None)

    def _flag_note(self, ab) -> str:
        return ", ".join(f"{n} {v if v is not None else '?'}" for n, v in self.flags(ab).items())
