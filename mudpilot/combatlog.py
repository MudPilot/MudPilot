"""Combat summary, monster drops and item history (pMUD's Combat Summary, Monster Stats and Item History windows).

Per monster: your hits / misses / crits / backstabs, damage per hit and per round, each spell's damage and
how often it lands; what it did to you (hits, misses, damage) — and the last 10 rounds (done, taken, HP).
Drops: what showed up in the room right after a kill, counted per monster, next to MME's drop %.
Item history: everything picked up, dropped, sold, given or stashed, with the time and room.

All of it is for this session except the drop counts, which are kept per board (drops.json)."""
from __future__ import annotations

import json
import os
import re
import time
from collections import Counter, deque

from . import config

_ART = r"(?:the |an? |some )?"
# "You slash the orc for 12 damage!" · "You critically slash…" · "You surprise the orc and stab it for 300 damage!"
MY_HIT_RE = re.compile(r"^You (critically |surprise )?(?!gain\b|lose\b)([a-z][a-z'-]*(?: at)?) " + _ART +
                       r"(.+?)(?: (?:with|and) [^!]*?)? for (\d+) damage!", re.I)
# "You loose an arrow and strike deranged priest for 27 damage!" (a bow: the target follows 'and <verb>')
AND_HIT_RE = re.compile(r"^You (?:critically |surprise )?[a-z'-]+ (?:an? |the |some )?[a-z' -]+? and [a-z'-]+ " + _ART +
                        r"(.+?) for \d+ damage!", re.I)
# "Your flaming magma blast strikes large giant scorpion for 64 damage!"
MY_SPELL_RE = re.compile(r"^Your (.+?) (?:strikes|hits|burns|blasts|engulfs|freezes|shocks|sears|smites|"
                         r"envelops|lashes|crushes|pierces|batters|withers|rends|scorches|"
                         r"[a-z]+s) " + _ART + r"(.+?) for (\d+) damage!", re.I)
# "You swing at the orc!" / "You lunge at the kobold, but miss!" (a swing with no damage = a miss)
MY_MISS_RE = re.compile(r"^You (?:swing|lunge|slash|stab|thrust|punch|kick|lash|strike|hack|chop|whip|fire|"
                        r"shoot|throw|bash|smash|cut|claw|bite|jab|chop|club|pummel|hit)s? at " + _ART +
                        r"(.+?)(?:,? but miss(?:es)?)?[!.]$", re.I)
# "The orc smashes you for 120 damage!" · "The guardsman lunges at you with his halberd for 12 damage!"
MON_SPELL_RE = re.compile(r"^(?:The |An? )(.+?) casts? (.+?) (?:on|at|upon) you for (\d+) damage!", re.I)
MON_HIT_RE = re.compile(r"^(?:The |An? )((?:(?!\bcasts?\b).)+?) (?!casts\b)(?:[a-z]+ly )?[a-z'-]+ (?:at )?you(?: [a-z]+ly)?(?: with [^!]*?)?"
                        r" for (\d+) damage!", re.I)      # adverb before or after: "savagely rips you" / "rips you savagely"
# "The large giant scorpion lunges at you!" · "The orc swings at you with a club!"
MON_MISS_RE = re.compile(r"^(?:The |An? )(.+?) (?:[a-z]+ly )?(?:swings|lunges|lashes|strikes|snaps|claws|bites|"
                         r"stabs|slashes|thrusts|punches|kicks|whips|hacks|chops|smashes|swipes|charges|"
                         r"shoots|fires|throws|jabs|pummels|stings|gores|butts|rakes|tears)"
                         r" at you(?: with [^!.]*)?(?:,? but (?:it )?miss(?:es)?)?[!.]$", re.I)
GOT_RE = re.compile(r"^You (?:took|picked up|get|receive[sd]?) (?:(\d+) )?(.+?)\.?$", re.I)
LOST_RE = re.compile(r"^You (dropped|drop|gave|give|sold|sell|hid|deposited|deposit|put) (?:(\d+) )?(?!in the shadows)"
                     r"(.+?)(?: (?:to|in|into) (.+?))?(?: for .+)?\.?$", re.I)
COIN_WORDS = ("copper", "silver", "gold crown", "platinum", "runic")
ROUND_GAP = 2.5


def _base(name):
    return re.sub(r"^(?:the|an?|some)\s+", "", (name or "").strip().lower())


class CombatLog:
    def __init__(self, session):
        self.s = session
        self.mobs: dict = {}            # monster name -> stats dict
        self.spells: dict = {}          # spell name -> {"casts", "dmg", "min", "max"}
        self.rounds = deque(maxlen=10)  # last rounds: {t, mon, done, taken, hp0, hp1}
        self._round = None
        self._note_round = None     # last closed round, until round_note has shown it
        self.items = deque(maxlen=500)  # item history: (t, what, qty, item, room, note)
        self._pending_drop = None
        self.drops: dict = {}           # monster name -> {"kills": n, "items": {item: [count, last_t]}}
        self._drops_loaded_for = None
        self.reset_t = time.time()
        self.fight_dmg: dict = {}       # monster name -> damage we've done to it this fight (overkill: HP left)
        self.fight_party: dict = {}     # monster name -> the party's other members' damage to it this fight
        self._tot_snap: dict = {}       # monster name -> (yours, party's) as last seen — the kill's round line needs it
        self._fight_room = None

    # ------------------------------------------------------------------ storage (drops only)
    @property
    def file(self):
        return os.path.join(config.board_dir(self.s.settings.board), "drops.json")

    def _load(self):
        if self._drops_loaded_for == self.s.settings.board:
            return
        self._drops_loaded_for = self.s.settings.board
        try:
            with open(self.file, encoding="utf-8") as f:
                self.drops = json.load(f)
        except (OSError, ValueError):
            self.drops = {}
        if not isinstance(self.drops, dict):
            self.drops = {}                      # (wrong-shaped file — bug hunt 12-20)

    def _save(self):
        if os.environ.get("MUDPILOT_NO_RECORD") and not os.environ.get("MUDPILOT_DROPS_SAVE"):
            return                                    # tests never write the board's files
        try:
            os.makedirs(os.path.dirname(self.file), exist_ok=True)
            tmp = self.file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.drops, f, indent=0)
            os.replace(tmp, self.file)
        except OSError:
            pass

    def reset(self):
        self.mobs.clear()
        self.spells.clear()
        self.rounds.clear()
        self._round = None
        self._note_round = None
        self.reset_t = time.time()

    # ------------------------------------------------------------------ lines
    def _mob(self, name):
        key = _base(name)
        rec = self.s.world.identify_monster(key) if getattr(self.s.world, "loaded", True) else None
        if rec:
            key = rec["name"].lower()
        return self.mobs.setdefault(key, {"hits": 0, "misses": 0, "crits": 0, "bs": 0, "dmg": 0, "min": None,
                                          "max": 0, "spell_hits": 0, "spell_dmg": 0, "taken_hits": 0,
                                          "taken_miss": 0, "taken": 0, "taken_max": 0, "kills": 0, "rounds": 0,
                                          "round_dmg": 0})

    def _tick_round(self, mon, done=0, taken=0):
        now = time.time()
        st = self.s.state
        r = self._round
        if r is None or now - r["last"] > ROUND_GAP:
            if r is not None:
                self._close_round()
            r = self._round = {"t": now, "last": now, "mon": mon, "done": 0, "taken": 0, "hp0": st.hp, "hp1": st.hp,
                               "hits": 0, "crits": 0, "misses": 0, "noted": None}
        r["last"] = now
        r["done"] += done
        r["taken"] += taken
        r["hp1"] = st.hp
        if mon and not r.get("mon"):
            r["mon"] = mon

    def _close_round(self):
        r = self._round
        self._round = None
        if not r:
            return
        self._note_round = r            # (12-12: the killing round ends in *Combat Off* — round_note still owes its line)
        self.rounds.append(r)
        if r["done"] > 0 or r.get("taken", 0) > 0:     # (0.8.225, #17: a round you missed in counts too)
            # 0.8.224 (Dan): what you really do a round, for danger.my_dpr — a melee character was guessed at 60 a round
            # whatever their gear (a key's dropper "too strong" for an L60 warrior as much as an L30 thief)
            n = self.my_rounds = getattr(self, "my_rounds", 0) + 1
            a = getattr(self, "my_round_avg", 0.0) or 0.0
            self.my_round_avg = a + (r["done"] - a) / min(n, 50)
        if r.get("mon") and r["done"]:
            m = self._mob(r["mon"])
            m["rounds"] += 1
            m["round_dmg"] += r["done"]

    NOTE_AFTER = 0.5         # a round's lines come in one burst: half a second after the last one, it's over

    def round_note(self, now=None):
        """The '» Round: …' line for Settings → Combat → 'Show my damage at the end of each round' — once per round,
        half a second after its last line (None = nothing to show yet)."""
        r = self._round
        now = time.time() if now is None else now
        if r is None:
            # a round closed by *Combat Off* (the one where the monster died) before its half second was up
            r = getattr(self, "_note_round", None)
            if r is not None and now - r["last"] > ROUND_GAP:
                self._note_round = r = None     # long gone (setting was off, or already past): don't show it late
        if not r or (now - r["last"] < self.NOTE_AFTER and r is not getattr(self, "_note_round", None)):
            return None                     # (a round *Combat Off* closed is over now: no half-second wait — 12-12
            #  report: the killing round's line came several lines late, after the look and the gold pickup)
        sig = (r["done"], r["taken"], r.get("hits", 0), r.get("misses", 0))
        if r.get("noted") == sig or not (r["done"] or r.get("hits") or r.get("misses")):
            return None                     # (only monsters swinging at you: not your round)
        r["noted"] = sig
        bits = []
        h, c, mi = r.get("hits", 0), r.get("crits", 0), r.get("misses", 0)
        if h:
            bits.append(f"{h} hit{'s' if h != 1 else ''}" + (f" ({c} crit{'s' if c != 1 else ''})" if c else ""))
        if mi:
            bits.append(f"{mi} miss{'es' if mi != 1 else ''}")
        out = f"» Round: {r['done']} damage" + (" · " + ", ".join(bits) if bits else "")
        if r["taken"]:
            out += f" · took {r['taken']}"
        return out + self._total_note(r.get("mon"), r)

    def _total_note(self, mon, r=None) -> str:
        """(A player's ask, 12-14 — as MegaMUD's summary: "can see how close a boss is to dead after a few rounds")
        the whole fight's damage to this monster, the party's too when their hits show, and of its HP if MME knows it."""
        if not mon:
            return ""
        k = self._key(mon)
        if k in getattr(self, "_dead_snap", ()) and not (r is not None and r.get("killed") == k):
            self._tot_snap.pop(k, None)             # (the dead one's total — this is a fresh one, not hit yet)
            self._dead_snap.discard(k)
        mine, party = self._tot_snap.get(k, (0, 0))
        tot = mine + party
        if tot <= 0:
            return ""
        rec = self.s.world.identify_monster(k) if getattr(self.s.world, "loaded", True) else None
        hp = int((rec or {}).get("hp") or 0)
        nm = (rec or {}).get("name") or mon
        if r is not None and r.get("killed") == k:
            # (0.8.254, player report: "477 / 800 (60%)" on the line where it died — it had been hurt before we came
            #  in, or MME's HP is high. Dead is dead: no percentage)
            s = f" · {tot:,} total to {nm} — dead"
            return s + (f" (yours {mine:,})" if party else "")
        s = f" · {tot:,}" + (f" / {hp:,} ({min(100, round(100 * tot / hp))}%)" if hp > 0 else "") + f" total to {nm}"
        if party:
            s += f" (yours {mine:,})"
        return s

    def feed_line(self, text: str):
        t = (text or "").strip()
        if not t or t.startswith("["):
            return
        st = self.s.state
        m = MY_SPELL_RE.match(t)
        if m:
            sp, mon, dmg = m.group(1).lower(), m.group(2), int(m.group(3))
            d = self.spells.setdefault(sp, {"hits": 0, "dmg": 0, "min": None, "max": 0, "casts": 0})
            d["hits"] += 1
            d["dmg"] += dmg
            d["min"] = dmg if d["min"] is None else min(d["min"], dmg)
            d["max"] = max(d["max"], dmg)
            mm = self._mob(mon)
            self._dealt(mon, dmg)
            mm["spell_hits"] += 1
            mm["spell_dmg"] += dmg
            self._tick_round(_base(mon), done=dmg)
            self._round["hits"] += 1
            return
        m = MY_HIT_RE.match(t)
        if m and not t.lower().startswith(("you gain", "you lose", "you cast")):
            mon, dmg = m.group(3), int(m.group(4))
            ma = AND_HIT_RE.match(t)
            if ma and not re.match(r"(?:it|him|her|them)$", ma.group(1), re.I):
                mon = ma.group(1)       # "You loose an arrow and strike deranged priest" — the priest, not "arrow"
            mm = self._mob(mon)
            self._dealt(mon, dmg)
            mm["hits"] += 1
            mm["dmg"] += dmg
            mm["min"] = dmg if mm["min"] is None else min(mm["min"], dmg)
            mm["max"] = max(mm["max"], dmg)
            kind = (m.group(1) or "").strip().lower()
            if kind == "critically":
                mm["crits"] += 1
            elif kind == "surprise":
                mm["bs"] += 1
            self._tick_round(_base(mon), done=dmg)
            self._round["hits"] += 1
            self._round["crits"] += kind == "critically"
            return
        m = MY_MISS_RE.match(t)
        if m and "damage" not in t.lower():
            self._mob(m.group(1))["misses"] += 1
            self._tick_round(_base(m.group(1)))
            self._round["misses"] += 1
            return
        ms = MON_SPELL_RE.match(t)
        m = MON_HIT_RE.match(t) if not ms else None
        if ms or m:
            mm = self._mob((ms or m).group(1))
            dmg = int(ms.group(3) if ms else m.group(2))
            mm["taken_hits"] += 1
            mm["taken"] += dmg
            mm["taken_max"] = max(mm["taken_max"], dmg)
            self._tick_round(None, taken=dmg)
            return
        m = MON_MISS_RE.match(t)
        if m and "damage" not in t.lower():
            self._mob(m.group(1))["taken_miss"] += 1
            self._tick_round(None)
            return
        if " damage!" in t and self._party_hit(t):
            return
        if "*combat off*" in t.lower():
            self._close_round()
        self._items_line(t)

    # ------------------------------------------------------------------ overkill (Grimor, 12-02)
    def _key(self, name):
        key = _base(name)
        rec = self.s.world.identify_monster(key) if getattr(self.s.world, "loaded", True) else None
        return rec["name"].lower() if rec else key

    def _dealt(self, mon, dmg):
        k = self._key(mon)
        self.fight_dmg[k] = self.fight_dmg.get(k, 0) + dmg
        self._snap(k)

    def _snap(self, k):
        self._tot_snap[k] = (self.fight_dmg.get(k, 0), self.fight_party.get(k, 0))
        self.__dict__.setdefault("_dead_snap", set()).discard(k)

    PARTY_HIT_RE = re.compile(r"^([A-Z][a-z]+)(?:'s)? (.+) for (\d+) damage!$")

    def _party_hit(self, t) -> bool:
        """'Tommy punches necromancer for 14 damage!' — a party member's hit on a monster in this room counts toward
        the fight's total (never one on a player, and never a line with 'you' in it)."""
        m = self.PARTY_HIT_RE.match(t)
        st = self.s.state
        if not m or not st.party:
            return False
        who = m.group(1).lower()
        me = (self.s.settings.my_name or "").lower()
        if who == me or who not in {n.lower() for n in st.party} or re.search(r"\byou(?:r)?\b", m.group(2), re.I):
            return False
        mid = " " + m.group(2).lower() + " "
        best = None
        for sh, rec in (st.view.monsters if st.view else []):
            for nm in {(rec or {}).get("name") or "", _base(sh)}:
                nm = nm.lower()
                if nm and re.search(r"\s(?:the |an? )?" + re.escape(nm) + r"(?:\s|$)", mid) and \
                        (best is None or len(nm) > len(best[0])):
                    best = (nm, rec)
        if not best:
            return False
        k = (best[1] or {}).get("name", "").lower() or self._key(best[0])
        self.fight_party[k] = self.fight_party.get(k, 0) + int(m.group(3))
        self._snap(k)
        return True

    def hp_left(self, rec) -> int | None:
        """About how much HP the monster has left: its MME HP less the damage we've done to it since it was last
        killed / since we came into the room. None = no hits on it yet, or MME doesn't know its HP. Our own hits
        only (a party member's damage isn't counted), so it errs on the side of more HP left."""
        if not rec:
            return None
        hp = int(rec.get("hp") or 0)
        done = self.fight_dmg.get((rec.get("name") or "").lower(), 0)
        if hp <= 0 or done <= 0:
            return None
        return max(0, hp - done)

    def note_cast(self, spell_name):
        d = self.spells.setdefault((spell_name or "").lower(), {"hits": 0, "dmg": 0, "min": None, "max": 0, "casts": 0})
        d["casts"] += 1

    # ------------------------------------------------------------------ kills / drops
    def on_exp(self, n):
        if n <= 0:
            return
        self.fight_dmg.clear()          # it died: the next one starts at full HP
        self.fight_party.clear()
        # (player report 12-25: "shows 138 damage to mob that hasn't been hit yet, carried over from previous dead mob"
        #  — the snapshot is kept for the kill's own round line only; marked so the next one of that name starts at 0)
        self.__dict__.setdefault("_dead_snap", set()).update(self._tot_snap.keys())
        st = self.s.state
        name = getattr(st, "last_kill_name", None) or (self._round or {}).get("mon")
        if not name and st.view and st.view.monsters:
            sh, rec = st.view.monsters[0]
            name = rec["name"] if rec else sh
        if not name:
            return
        name = _base(name)
        rec = self.s.world.identify_monster(name)
        if rec:
            name = rec["name"].lower()
        self._mob(name)["kills"] += 1
        r_ = self._round or self._note_round
        if r_ is not None:
            r_["killed"] = name          # its round line says dead, not a share of MME's HP
        self._load()
        d = self.drops.setdefault(name, {"kills": 0, "items": {}})
        d["kills"] += 1
        before = Counter()
        for q, it in (st.view.items if st.view else []):
            before[it.lower()] += q
        self._pending_drop = {"mon": name, "t": time.time(), "room": st.room, "before": before}

    def on_room(self, state):
        if self.fight_dmg or self.fight_party:
            # another room, or the monster isn't here any more (fled / a fresh one of the same name may come in)
            here = {(r["name"] if r else _base(sh)).lower() for sh, r in (state.view.monsters if state.view else [])}
            if state.room != self._fight_room:
                self.fight_dmg.clear()
                self.fight_party.clear()
            else:
                for d_ in (self.fight_dmg, self.fight_party):
                    for k in [k for k in d_ if k not in here]:
                        d_.pop(k, None)
        self._fight_room = state.room
        pd = self._pending_drop
        if not pd:
            return
        if time.time() - pd["t"] > 10 or (pd["room"] and state.room and state.room != pd["room"]):
            self._pending_drop = None
            return
        now_items = Counter()
        for q, it in (state.view.items if state.view else []):
            now_items[it.lower()] += q
        new = now_items - pd["before"]
        if not new:
            return
        d = self.drops.setdefault(pd["mon"], {"kills": 0, "items": {}})
        for it, q in new.items():
            e = d["items"].setdefault(it, [0, 0])
            e[0] += q
            e[1] = time.time()
        pd["before"] = now_items
        self._save()

    def mme_drops(self, rec) -> list:
        """MME's drop list for a monster: [(item name, pct)] (from each item's 'Obtained From')."""
        w = self.s.world
        idx = getattr(w, "_drop_index", None)
        if idx is None:
            idx = {}
            for num, g in (getattr(w, "gear", None) or {}).items():
                for mm in re.finditer(r"Monster #(\d+)(?:\(([\d.]+)%\))?", g.get("obtained") or ""):
                    idx.setdefault(int(mm.group(1)), []).append((w.item_name(num), float(mm.group(2) or 0)))
            w._drop_index = idx
        return sorted(idx.get(int(rec["num"]), []), key=lambda x: -x[1]) if rec else []

    def seen_drops(self, name) -> tuple[int, dict]:
        self._load()
        d = self.drops.get((name or "").lower()) or {}
        return d.get("kills", 0), d.get("items", {})

    # ------------------------------------------------------------------ item history
    def _items_line(self, t):
        st = self.s.state
        room = st.room
        m = GOT_RE.match(t)
        if m and not t.lower().startswith(("you get the feeling", "you get a sense")):
            it = m.group(2)
            self.items.append((time.time(), "got", int(m.group(1) or 1), it, room, ""))
            return
        m = LOST_RE.match(t)
        if m:
            verb = m.group(1).lower()
            if verb == "put" and not m.group(4):
                return                                # 'You put on the ring' — wearing, not putting it away
            what = {"dropped": "dropped", "drop": "dropped", "gave": "gave", "give": "gave", "sold": "sold",
                    "sell": "sold", "hid": "stashed", "hide": "stashed", "put": "put", "deposited": "deposited",
                    "deposit": "deposited"}[verb]
            it = m.group(3)
            self.items.append((time.time(), what, int(m.group(2) or 1), it, room, m.group(4) or ""))

    def stashed(self) -> dict:
        """Coins left on the floor or hidden this session (stash runs), by kind, and their copper value."""
        from .gamestate import COIN_VALUE
        out = {}
        for _t, what, q, it, _room, _note in self.items:
            if what not in ("dropped", "stashed"):
                continue
            low = it.lower()
            for kind in COIN_VALUE:
                if kind.split()[0] in low:
                    out[kind] = out.get(kind, 0) + q
        return out
