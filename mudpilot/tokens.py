"""Token routing (0.8.201, Dan): let Go to 'use' a teleport token you carry when it saves a lot of walking.

On the PVE realm there are no recall items, just the town tokens (token of Silvermere, of Rhudaur, of Khazarad…):
5 uses a day, a spell that takes a round, and only with no monsters in the room and not in combat. MME has the
whole story in the item: Ability 43 casts the token's spell, whose textblock reads

    nomonsters 3509:minlevel 25 3507:failroomitem 3391:price 200000 4146:…:cast 310:teleport 1813 1:…

so the landing room (1/1813, the Pier), the level it needs and the cash it wants come from the data. A token MME
has no landing room for can be given one by hand (Settings → route_token_dest: {"token of x": "map/room"}).

The rules:
  * Settings → Other → Routing → 'Use teleport tokens I carry…' (off by default), solo only — a token takes only
    you, a party would be left behind;
  * only a token you carry (the 'i' list), your level and cash allow, and that hasn't failed lately;
  * only when it saves at least route_token_min_save rooms (a use costs about TOKEN_ROOMS rooms: a spell round
    and the look where you land);
  * planned from the room you're in, used only with the room clear and out of combat, never in the same round
    as a spell; monsters there → walk instead;
  * it didn't take you anywhere (out of uses, a no-token room, short of cash…) → that token is left alone for
    FAIL_MINS and the Go to walks.
Only the new Go to walker (pilot.py) plans with tokens; loops and imported paths never do.
"""
from __future__ import annotations

import re
import time

from .megamud_files import Step

# 'sys goto X' landings seen on Omni (Dan's traces 2026-12-08): a room name; the rest are learned the first time one's used
SYS_GOTO_KNOWN = {"sil": "Temple, Halls of the Dead", "newh": "Newhaven, Arena", "kha": "Khazarad, Entry Arch"}


def sys_same(a, b) -> bool:
    """'kha' and 'khaz' are the same sys goto: the game takes any abbreviation (12-14: the profile listed 'khaz',
    the player typed 'sys goto kha' — its landing was learned under 'kha' and never planned with)."""
    a, b = (a or "").lower(), (b or "").lower()
    return a == b or (min(len(a), len(b)) >= 3 and (a.startswith(b) or b.startswith(a)))


def sys_known(cmd):
    """The landing room's name for a sys goto (by abbreviation too), or None."""
    return next((nm for k, nm in SYS_GOTO_KNOWN.items() if sys_same(k, cmd)), None)
SYS_GOTO_RE = re.compile(r"^sys goto (\w+)\s*$", re.I)
SYS_REFUSED_RE = re.compile(r"command invalid|not allowed|may not do that|while in combat", re.I)
DARK_LINE_RE = re.compile(r"too dark to see|very dark.*can'?t see|pitch black", re.I)


def _realm(cfg) -> str:
    return f"{(getattr(cfg, 'host', '') or '').strip().lower()}:{getattr(cfg, 'port', 23)}"


def _realms_file():
    import os
    from . import config
    return os.path.join(config.DATA_DIR, "sys_goto_realms.json")


_REALMS = None


def proven_realms() -> set:
    global _REALMS
    if _REALMS is None:
        import json
        try:
            with open(_realms_file(), encoding="utf-8") as f:
                v = json.load(f)
            _REALMS = {str(x) for x in v} if isinstance(v, list) else set()
        except (OSError, ValueError, TypeError):
            _REALMS = set()
    return _REALMS


def sys_enabled(cfg) -> bool:
    """Go to plans with sys goto's: the setting's on, or one has worked on this realm before (Dan, 12-22: Hog walked
    140 rooms to Gnome Village where 'sys goto kha' lands 17 away — the box was off). The low-HP escape and @sys
    still go by the setting only."""
    if getattr(cfg, "sys_gotos", False):
        return True
    if not getattr(cfg, "host", ""):
        return False
    if _realm(cfg) in proven_realms():
        return True
    global _OLD_CHECKED
    if not _OLD_CHECKED:
        # landings learned before this (sys_gotos.json in this character's folder): a sys goto has worked here
        _OLD_CHECKED = True
        import json, os
        from . import config
        try:
            with open(os.path.join(config.DATA_DIR, "sys_gotos.json"), encoding="utf-8") as f:
                old = json.load(f)
            if isinstance(old, dict) and old:
                note_proven(cfg)
                return True
        except (OSError, ValueError, TypeError):
            pass
    return False


_OLD_CHECKED = False


def note_proven(cfg) -> bool:
    """A sys goto just took us somewhere: this realm has them. True the first time."""
    if not getattr(cfg, "host", ""):
        return False
    rs = proven_realms()
    k = _realm(cfg)
    if k in rs:
        return False
    rs.add(k)
    try:
        from . import jsonfile
        jsonfile.save(_realms_file(), sorted(rs))
    except OSError:
        pass
    return True
SYS_ROOMS = 2            # a sys goto is instant (no spell round): about a look's worth
TOKEN_ROOMS = 5          # what one use costs, in rooms of walking (a spell round + the look where you land)
FAIL_MINS = 30           # a token that didn't work is left alone this long
BLOCK_SECS = 90          # monsters in the room: walk instead, and don't plan that token from here for this long
ROUND_SECS = 5.0         # a token is a spell: not in the same round as one you cast
RETRY_MAX = 2            # 'already cast this round'-type answers: try again this many times
# what the game says when a use doesn't go (MME keeps the messages out of its data, so these are the usual words)
FAIL_RE = re.compile(r"\b(?:you (?:can(?:no|')t|cannot|may not|are unable|must|don'?t have)|nothing happens|"
                     r"not (?:enough|while|here|now)|no (?:more )?(?:charges|uses)|too (?:many|soon)|"
                     r"has no effect|had no effect|is (?:drained|exhausted|depleted)|monsters? (?:here|nearby|present))",
                     re.I)
RETRY_RE = re.compile(r"\b(?:already|this round|wait (?:a|until)|still recovering)\b", re.I)


def token_table(w) -> dict:
    """{item number: {"name", "to": (map, room), "level", "price" (copper), "nomonsters"}} — every limited-use item
    whose spell teleports you to one room (not a random drop). Cached on the world."""
    gear = getattr(w, "gear", None) or {}
    c = getattr(w, "_token_table", None)
    if c is not None and c[0] is gear and c[1] == len(gear):
        return c[2]
    from . import mmetext
    out = {}
    tbs = getattr(w, "textblocks", None) or {}
    for num, g in gear.items():
        try:
            uses = int(g.get("UseCount") or 0)
        except (TypeError, ValueError):
            continue
        if not (1 < uses < 9999) or not g.get("name"):
            continue                                 # (a one-shot — the levitation potion — isn't a token)
        ab = g.get("abils") or {}
        sp = int(ab.get(43) or ab.get("43") or 0)
        spell = (getattr(w, "spells", None) or {}).get(sp) if sp else None
        if not spell:
            continue
        sab = {int(a[0]): a[1] for a in spell.get("abils") or [] if len(a) >= 2 and a[0] is not None}
        found = None
        if int(sab.get(148) or 0):
            for segs in mmetext.block_lines(tbs, int(sab[148])):
                if segs and mmetext.is_trigger(segs[0]):
                    continue
                for req, chance, to, _op in mmetext.run(tbs, w.spells, segs, 0):
                    if to and not chance and tuple(to) in w.rooms:
                        found = (tuple(to), req)
                        break
                if found:
                    break
        elif int(sab.get(140) or 0) and int(sab.get(141) or 0):
            found = ((int(sab[141]), int(sab[140])), mmetext.new_req())
        if not found or found[0] not in w.rooms:
            continue
        to, req = found
        out[int(num)] = {"name": g["name"], "to": to, "level": int(req.get("level") or 0),
                         "price": int(req.get("price") or 0), "nomonsters": bool(req.get("nomonsters")), "uses": uses}
    w._token_table = (gear, len(gear), out)
    return out


def parse_room(text):
    m = re.match(r"^\s*(\d+)\s*/\s*(\d+)\s*$", str(text or ""))
    return (int(m.group(1)), int(m.group(2))) if m else None


def router(bot) -> "TokenRouter":
    r = bot.__dict__.get("_token_router")
    if r is None:
        r = bot.__dict__["_token_router"] = TokenRouter(bot)
    return r


class TokenRouter:
    def __init__(self, bot):
        self.a = bot
        self.failed: dict = {}        # token item -> until (didn't work: out of uses, a no-token room, no cash…)
        self.blocked: dict = {}       # (token item, room) -> until (monsters there when it was its turn)
        self.sent = None              # {num, room, t, retries}: a use that went out, waiting for where it lands
        self.uses: dict = {}          # token item -> [when it took us somewhere] (5 a day)
        self.spent_inv: dict = {}     # token item -> the 'i' list it was used under (gone until 'i' shows it again)

    # ------------------------------------------------------------ what you carry
    def _names(self) -> set:
        from .gamestate import parse_item_list
        st = self.a.st
        out = set()
        for _q, n in parse_item_list(st.carrying or ""):
            n = re.sub(r"\s*\([^)]*\)\s*$", "", n).strip().lower()
            if n:
                out.add(n)
        return out

    # ------------------------------------------------------------ sys goto's (realms that have them)
    def _sys_file(self):
        import os
        from . import config
        return os.path.join(config.DATA_DIR, "sys_gotos.json")

    def sys_dests(self) -> dict:
        """{'sil': (map, room)} — learned landings, else the known room names when they're one room on this map."""
        import json
        a = self.a
        if getattr(self, "_sys_loaded", None) is None:
            try:
                with open(self._sys_file(), encoding="utf-8") as f:
                    self._sys_loaded = {k: tuple(v) for k, v in (json.load(f) or {}).items()}
            except (OSError, ValueError, TypeError, AttributeError):    # (a list in the file — 12-20)
                self._sys_loaded = {}
        w = a.s.world
        if not getattr(self, "_sys_healed", False):
            # (12-14: followers learned the room their leader walked them into a moment later — Temple Healer for
            #  'sil', Mithril Way for 'kha'. A landing whose name is known and doesn't match is dropped)
            self._sys_healed = True
            bad = []
            for k, v in list(self._sys_loaded.items()):
                nm, r = sys_known(k), w.room(tuple(v))
                if nm and r is not None and r.name != nm and any(x.name == nm for x in w.rooms.values()):
                    bad.append(k)
            for k in bad:
                v = self._sys_loaded.pop(k)
                a.log(f"Go to: forgot 'sys goto {k}' landing at {v[0]}/{v[1]} — that isn't where it goes")
            if bad:
                self._sys_save()
        out = {}
        listed = [c.strip().lower() for c in re.split(r"[,\s]+", getattr(a.cfg, "sys_goto_cmds", "") or "")
                  if c.strip()]
        for c in listed:
            # a landing learned under an abbreviation of it ('kha' for 'khaz') counts; send the one that worked
            got = next(((k, v) for k, v in self._sys_loaded.items() if sys_same(k, c) and tuple(v) in w.rooms), None)
            if got:
                out[got[0]] = tuple(got[1])
                continue
            nm = sys_known(c)
            hits = [k for k, r in w.rooms.items() if nm and r.name == nm] if nm else []
            if len(hits) == 1:
                out[c] = tuple(hits[0])
        for k, v in self._sys_loaded.items():
            # one you typed that isn't in the list: it went somewhere real — plan with it too
            if k not in out and not any(sys_same(k, c) for c in out) and tuple(v) in w.rooms:
                out[k] = tuple(v)
        return out

    def _sys_save(self):
        import json
        try:
            from . import jsonfile                # (atomic — bug hunt 12-20)
            jsonfile.save(self._sys_file(), {k: list(v) for k, v in self._sys_loaded.items()})
        except OSError:
            pass

    def _sys_learn(self, cmd, room):
        self.sys_dests()
        r = self.a.s.world.room(tuple(room))
        nm = sys_known(cmd)
        if nm and r is not None and r.name != nm:
            return                                   # not where it goes (a room we moved on to)
        if note_proven(self.a.cfg) and not getattr(self.a.cfg, "sys_gotos", False):
            self.a.log("Go to: this realm has sys goto's — Go to will use them when they save a long walk "
                       "(Settings → This realm has goto's turns on the low-HP escape too)")
        for k in [k for k in self._sys_loaded if sys_same(k, cmd) and k != cmd]:
            self._sys_loaded.pop(k)                  # ('khaz' learned again as 'kha': one entry)
        if self._sys_loaded.get(cmd) == tuple(room):
            return
        self._sys_loaded[cmd] = tuple(room)
        self._sys_save()
        self.a.log(f"Go to: 'sys goto {cmd}' lands at {r.name if r else '?'} ({room[0]}/{room[1]}) — remembered")

    def _sys_dark_landing(self) -> bool:
        """Dan, 12-29 (Omni, after the lady of the dark): '@party sys goto sil' went for everyone, but the Silvermere
        temple was pitch black. "The room is pitch black - you can't see anything" matched FAIL_RE's "you can't", so
        the leader called the sys goto failed, tried 'sys goto new' (which went — to another town) and left the
        whole party behind; nobody's tracker knew where it stood and they wandered apart for 50 minutes. A sys goto
        answers a failure out loud ("{command invalid or not allowed}", "not while in combat"); a dark room after it
        is the landing: put us there."""
        p, a = getattr(self, "_sys_pending", None), self.a
        if not p or p.get("refused") or time.time() - p["t"] > 8:
            return False
        self._sys_pending = None
        s = self.sent
        if s and str(s.get("num", "")).startswith("sys:"):
            self.sent = None                         # (our own step: not a failure, not a retry)
        to = next((tuple(v) for k, v in self.sys_dests().items() if sys_same(k, p["cmd"])), None)
        st = a.st
        if not to or a.s.world.room(to) is None:
            return True
        if st.room and tuple(st.room) == to:
            return True
        from .gamestate import RoomView
        st.view = RoomView("(dark)", None, t=time.time())
        st.view_seq += 1
        st.set_room(to)
        self._sys_placed = {"t": time.time(), "from": p.get("from"), "cmd": p["cmd"]}
        r = a.s.world.room(to)
        a.log(f"'sys goto {p['cmd']}' landed in the dark — placed at {r.name} ({to[0]}/{to[1]}), where it goes")
        return True

    def _sys_watch(self):
        """A 'sys goto X' just went (you or us): the room we land in is where it goes."""
        p, st = getattr(self, "_sys_pending", None), self.a.st
        if not p:
            return
        if time.time() - p["t"] > 8:
            self._sys_pending = None
        elif st.view_seq != p["seq"] and st.room and tuple(st.room) != p["from"]:
            self._sys_pending = None
            self._sys_learn(p["cmd"], st.room)

    def carried(self) -> list:
        """[(item number or name, info)] the tokens you carry that know where they land (and the realm's sys goto's)."""
        a = self.a
        w = a.s.world
        tab = token_table(w)
        held = a.held_items() or set()
        out = [(n, tab[n]) for n in sorted(held) if n in tab]
        if sys_enabled(a.cfg):
            for c, to in self.sys_dests().items():
                out.append((f"sys:{c}", {"name": f"sys goto {c}", "cmd": f"sys goto {c}", "to": to, "level": 0,
                                         "price": 0, "uses": 0, "nomonsters": False, "sys": True}))
        manual = getattr(a.cfg, "route_token_dest", None) or {}
        if manual:
            names = self._names()
            for nm, where in manual.items():
                to = parse_room(where)
                if not to or to not in w.rooms or (nm or "").strip().lower() not in names:
                    continue
                low = nm.strip().lower()
                num = next((n for n, it in w.items.items() if (it.get("name") or "").lower() == low), low)
                info = dict(tab.get(num) or {"name": nm.strip(), "level": 0, "price": 0, "nomonsters": True, "uses": 0})
                info["to"] = to                       # (yours wins: you've seen where it really lands)
                out = [x for x in out if x[0] != num] + [(num, info)]
        return out

    # ------------------------------------------------------------ may it go now / from here
    def _solo(self) -> bool:
        st, me = self.a.st, (self.a.cfg.my_name or "").lower()
        return not any(n.lower() != me for n in (st.party or {}))

    def _leading(self) -> bool:
        try:
            return bool(self.a.x.leading())
        except Exception:
            return False

    def room_clear(self) -> bool:
        st = self.a.st
        return not st.in_combat and not (st.view and st.view.monsters)

    def _settle(self):
        """A use that went out and a new room came in somewhere else: it worked — count it."""
        s, st = self.sent, self.a.st
        if not s or st.view_seq == s.get("seq") or not st.room or tuple(st.room) == s["room"]:
            return
        self.sent = None
        now = time.time()
        self.uses[s["num"]] = [t for t in self.uses.get(s["num"], []) if now - t < 86400] + [now]
        self.spent_inv[s["num"]] = getattr(st, "inv_seq", None)

    def spent(self, num, info) -> bool:
        """Used up as far as we know: its uses today are gone, or it was used and 'i' hasn't shown it since."""
        if info.get("sys"):
            return False                              # (a sys goto never runs out)
        now = time.time()
        n = len([t for t in self.uses.get(num, []) if now - t < 86400])
        if info.get("uses") and n >= int(info["uses"]):
            return True
        return num in self.spent_inv and self.spent_inv[num] == getattr(self.a.st, "inv_seq", None)

    def usable(self, here) -> list:
        a, now = self.a, time.time()
        self._settle()
        if not (getattr(a.cfg, "route_tokens", False) or sys_enabled(a.cfg)) or not here:
            return []
        solo = self._solo()
        if not solo and not self._leading():
            return []        # (a follower never plans its own way: the leader does)
        st = a.st
        lvl = st.level or a.cfg.char_level or 0
        cash = st.wealth
        out = []
        for num, info in self.carried():
            if not info.get("sys") and not getattr(a.cfg, "route_tokens", False):
                continue
            if not solo and not info.get("sys"):
                continue     # (Dan 12-14: a leading party may 'sys goto' — '@party sys goto kha', then regroup at the
            #                  landing — but not a token: everyone would need one)
            if self.failed.get(num, 0) > now or self.blocked.get((num, here), 0) > now:
                continue
            if info["to"] == tuple(here) or self.spent(num, info):
                continue
            if info.get("level") and lvl and lvl < info["level"]:
                continue
            if info.get("price") and (cash is None or cash < info["price"]):
                continue                             # it wants cash you haven't got (or we don't know yet)
            out.append((num, info))
        return out

    # ------------------------------------------------------------ planning
    def shortcut(self, here, target, walk):
        """(token, info, route on from where it lands) when a token beats walking `walk` (list of exits, or None
        = no walking way) by at least route_token_min_save rooms; else None."""
        a = self.a
        if not here or not target or isinstance(target, (set, frozenset)) or tuple(here) == tuple(target):
            return None
        toks = self.usable(here)
        if toks and getattr(a, "_goto_auto", None):
            # (Dan, 12-17: "This should never happen automatically" — a member's @comeback took the party off a boss
            #  by sys goto, a day's wait for it again) only a Go to you started yourself uses a sys goto
            toks = [x for x in toks if not x[1].get("sys")]
        if toks and not self.room_clear():
            toks = [x for x in toks if x[1].get("sys")]       # (a sys goto doesn't care what's in the room)
        if not toks:
            return None
        w = a.s.world
        save = max(1, int(getattr(a.cfg, "route_token_min_save", 40) or 40))
        walking = len(walk) if walk is not None else 1 << 30
        try:
            lvl = a.route_level()
        except Exception:
            lvl = None
        have = a.held_items() or set()
        try:
            avoid = a.avoid_for(target) or None
        except Exception:
            avoid = None
        best = None
        walk_needs = self._unheld_carry(tuple(here), walk, have) if walk else set()
        for num, info in toks:
            to = info["to"]
            rest = [] if to == tuple(target) else w.route(to, tuple(target), level=lvl, have=have, avoid=avoid)
            if rest is None:
                continue
            if walk is not None and self._unheld_carry(tuple(to), rest, have) - walk_needs:
                # (Dan, 12-23: Tank's Multi Go to 9/717 → 9/497 took 'sys goto rhu' — the way on from where it
                #  lands swims the Silver River, the walking way didn't, and the raft check had only seen the walk:
                #  25 river rooms with no raft, hung up at 83 HP) a raft the walk doesn't need: walk instead
                continue
            cost = len(rest) + (SYS_ROOMS if info.get("sys") else TOKEN_ROOMS)
            if walking - cost < save:
                continue
            if best is None or cost < best[0]:
                best = (cost, num, info, rest)
        if best is None:
            return None
        cost, num, info, rest = best
        if a.ready("token_plan_note", 30):
            r = w.room(info["to"])
            a.log(f"Go to: using the {info['name']} — lands at {r.name if r else '?'} ({info['to'][0]}/{info['to'][1]}), "
                  f"{len(rest)} rooms from there instead of "
                  + (f"{walking} rooms of walking" if walk is not None else "no walking way at all")
                  + (f" (it costs {info['price']:,} copper)" if info.get("price") else ""))
        return num, info, rest

    def _unheld_carry(self, start, exits, have) -> set:
        """{frozenset} items a walk of these exits from `start` must carry (a raft for a river) that you don't hold."""
        w, prev, out = self.a.s.world, start, set()
        try:
            for ex in exits or ():
                for c in w.carry_needs([(prev, ex)]):
                    if not (set(c) & set(have or ())):
                        out.add(frozenset(c))
                prev = ex.to
        except Exception:
            return set()
        return out

    def step(self, here, num, info) -> Step:
        w = self.a.s.world
        r = w.room(here)
        s = Step(r.mega_hash if r else "", 0, info.get("cmd") or f"use {info['name'].lower()}", [], tuple(here),
                 tuple(info["to"]))
        s._token = num
        return s

    # ------------------------------------------------------------ using it
    def hold(self, step, here) -> str:
        """Before a token step goes out: '' = go; 'wait' = not this tick (a spell this round); 'walk' = monsters /
        a fight here — walk instead (that token not from here for a while)."""
        a, now = self.a, time.time()
        num = getattr(step, "_token", None)
        if num is None:
            return ""
        if str(num).startswith("sys:"):
            self.sent = {"num": num, "room": tuple(here), "t": now, "retries": 0, "retry": False,
                         "seq": a.st.view_seq}
            return ""                                 # (instant, any time: no clear room or spell round needed)
        if not self.room_clear():
            self.blocked[(num, tuple(here))] = now + BLOCK_SECS
            who = ", ".join(sorted({sh for sh, _r in ((a.st.view.monsters if a.st.view else None) or [])}))[:60]
            a.log("Go to: not using the token here — " + (f"{who} in the room" if who else "in combat")
                  + " (it only works with the room clear); walking instead")
            return "walk"
        if now - (getattr(a, "_cast_sent_at", 0) or 0) < ROUND_SECS:
            a.status = "Waiting a round before using the token"
            return "wait"
        sent = self.sent
        if not sent or sent["num"] != num or sent["room"] != tuple(here) or now - sent["t"] > 60:
            self.sent = {"num": num, "room": tuple(here), "t": now, "retries": 0, "retry": False,
                         "seq": a.st.view_seq}
        else:
            sent["t"], sent["seq"] = now, a.st.view_seq
        return ""

    def no_move(self, step, here) -> str:
        """The token step didn't take us anywhere: 'retry' (the round was busy) or 'walk' (that token's out)."""
        num = getattr(step, "_token", None)
        sent = self.sent
        if sent and sent["num"] == num and sent.get("retry") and sent["retries"] < RETRY_MAX:
            sent["retries"] += 1
            sent["retry"] = False
            return "retry"
        self.fail(num, "it didn't take us anywhere")
        return "walk"

    def fail(self, num, why):
        if num is None:
            return
        first = self.failed.get(num, 0) <= time.time()
        self.failed[num] = time.time() + FAIL_MINS * 60
        self.sent = None
        if first:
            info = dict(self.carried()).get(num) or token_table(self.a.s.world).get(num) or {"name": str(num)}
            self.a.log(f"Go to: the {info['name']} didn't work ({why}) — walking; leaving it alone for {FAIL_MINS} min")
        try:
            self.a.s.world.forget_routes()
        except Exception:
            pass

    def note_line(self, text):
        """The game's answer to a token use that didn't go: fall back to walking at once (not after the step times
        out)."""
        if "following your party leader" in (text or "").lower() or "you are now following" in (text or "").lower():
            self._sys_pending = None                 # (the leader walked us on: the next room isn't the landing)
        m = SYS_GOTO_RE.match((text or "").strip())
        if m:
            st = self.a.st
            self._sys_pending = {"cmd": m.group(1).lower(), "t": time.time(), "seq": st.view_seq,
                                 "from": tuple(st.room) if st.room else None}
        elif SYS_REFUSED_RE.search(text or ""):
            if getattr(self, "_sys_pending", None):
                self._sys_pending["refused"] = True  # ("{command invalid or not allowed}": it didn't go)
            pl = getattr(self, "_sys_placed", None)
            if pl and time.time() - pl["t"] < 8 and pl.get("from"):
                # (placed by a dark line that was an older look's answer, then the refusal: back where we were)
                self._sys_placed = None
                self.a.st.set_room(pl["from"])
                self.a.log(f"'sys goto {pl['cmd']}' was refused after all — still at {pl['from'][0]}/{pl['from'][1]}")
        if DARK_LINE_RE.search(text or "") and self._sys_dark_landing():
            return
        self._sys_watch()
        s = self.sent
        if not s or time.time() - s["t"] > 6:
            return
        if self.a.st.view_seq != s.get("seq"):
            return                                   # a room came in: it went (or something else moved us)
        line = (text or "").strip()
        if DARK_LINE_RE.search(line):
            return                                   # (a dark room is never the token failing — see _sys_dark_landing)
        if not line or line.startswith("[") or ":" in line or len(line) > 160:
            return                                   # (a prompt, chat — 'Bob gossips: you can't…' — or a long line)
        if RETRY_RE.search(line):
            s["retry"] = True
        elif not (FAIL_RE.search(line) or (str(s["num"]).startswith("sys:") and SYS_REFUSED_RE.search(line))):
            return
        a = self.a
        a.st.pending.clear()
        a._expect_seq = None                         # the walk needn't wait out the step timeout for a room
        if not s["retry"]:
            self.fail(s["num"], f"'{line[:80]}'")
