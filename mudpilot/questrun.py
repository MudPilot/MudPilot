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
            for n in self.members():
                v = (q.get(n.lower()) or {}).get(str(ab))
                out[n] = int(v) if v is not None else None
        return out

    # ------------------------------------------------------------ steps
    def steps(self, ab) -> list:
        """MME's steps for this flag that move it to a set value, for your class: [{from, to, how, cmd, kill,
        where, req}] in order."""
        w = self.s.world
        my_cls = (w.char or {}).get("class") if getattr(w, "char", None) else None
        out, seen = [], set()
        for s_ in (getattr(w, "quest_steps", {}) or {}).get(int(ab)) or []:
            if s_.get("add"):
                continue
            q = s_["req"]
            if q.get("classes") and my_cls is not None and my_cls not in q["classes"]:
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
            return "MME has no steps for that quest flag for your class"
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
    def tick(self):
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
            if now - r["asked"] < (4.0 if ph == "check" else CHECK_SECS) and not self._moved(r):
                return
            if ph == "verify":
                key = (r["step"]["from"], r["step"]["to"]) if r.get("step") else None
                if self._moved(r):
                    s.log(f"Quest run: {r['step']['how']} — done ({self._flag_note(ab)})")
                elif key:
                    n = r["tries"].get(key, 0) + 1
                    r["tries"][key] = n
                    if n >= TRIES:
                        return self._fail(f"'{r['step']['how']}' didn't move anyone's flag after {n} tries")
                    s.log(f"Quest run: {r['step']['how']} — no flag moved yet; again ({n}/{TRIES})")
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
            items = list(step["req"].get("items") or [])
            if items and r["party"]:
                todo = self._members_items(r, step, items, have, now)
                if todo is True:
                    return                          # asking / handing over
                if todo:
                    num, member = todo
                    if num in have:
                        return
                    # nobody spare: get one more (for them) — then round again to hand it over
                    if not r.get("fetched_for") == (num, member):
                        from types import SimpleNamespace
                        where = step["where"]
                        mp = SimpleNamespace(title=f"Go to {where[0]}/{where[1]}", steps=[])
                        b._goto_target = where
                        ok, why = b.errands.plan(mp, False, [num])
                        r["fetched_for"] = (num, member)
                        if not ok:
                            return self._fail(f"'{step['how']}' needs a {s.world.item_name(num)} for {member} — {why}")
                        s.log(f"Quest run: getting a {s.world.item_name(num)} for {member}")
                        r.update(phase="walking", t=now, target=where, idle=None, back="items")
                        self._changed()
                    return
            missing = [i for i in items if i not in have]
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
                if r.pop("back", None) == "items":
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
                if r.get("target") and st.room and tuple(st.room) != r["target"]:
                    r.update(phase="go", t=now)       # (an errand finished somewhere else: on to the step's room)
                    r["idle"] = None
                    r["regos"] = r.get("regos", 0) + 1
                    if r["regos"] > 3:
                        return self._fail(f"couldn't get to the step ({(b.status or 'not walking')[:80]})")
                    return
                return self._fail(f"the Go to stopped short ({(b.status or 'not walking')[:80]})")
            return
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
                s.send(step["cmd"])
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
        if i in have:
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

    def _moved(self, r) -> bool:
        before = r.get("before") or {}
        now_ = self.flags(r["ab"])
        return any((now_.get(n) or 0) > (v or 0) for n, v in before.items() if now_.get(n) is not None)

    def _flag_note(self, ab) -> str:
        return ", ".join(f"{n} {v if v is not None else '?'}" for n, v in self.flags(ab).items())
