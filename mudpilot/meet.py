"""'@baba' typed in your own command line: ask Baba '@where', then Go to the room he answers with (Dan, 12-22: "just
@baba or @hog and have mudpilot find his room and meet him there"). Only works when the other character lets you
@where it — MudPilot (map and room number) or MegaMUD (name and exits, the nearest room that fits). No answer in
20 s = say so and do nothing."""
from __future__ import annotations

import time

ANSWER_SECS = 20


class Meet:
    def __init__(self, session):
        self.s = session
        self.asked = None          # {"name", "t"}

    # ---------------------------------------------------------------- who
    def _names(self, close_only=False) -> list:
        """Party sync peers and party members (close_only), plus everyone on the Players list."""
        s = self.s
        out = []
        for n in (getattr(getattr(s, "partysync", None), "peers", None) or {}):
            out.append(str(n))
        for p in (getattr(s.state, "party", None) or {}):
            out.append(str(p))
        if not close_only:
            for p in (getattr(getattr(s, "players", None), "data", None) or {}).values():
                if isinstance(p, dict) and p.get("name"):
                    out.append(p["name"])
        me = (s.settings.my_name or "").lower()
        seen, res = set(), []
        for n in out:
            k = n.split()[0].strip(".,").lower() if n.split() else ""
            if k and k != me and k not in seen:
                seen.add(k)
                res.append(n.split()[0].strip(".,"))
        return res

    def resolve(self, word) -> str | None:
        """A player we know by that name (or the one name it starts): 'bab' → Baba. None = not a player."""
        w = (word or "").strip().lower()
        if len(w) < 2:
            return None
        exact = [n for n in self._names() if n.lower() == w]
        if exact:
            return exact[0]
        # a short form only for the party / party sync: never a stranger off the Players list telepathed by mistake
        pre = [n for n in self._names(close_only=True) if n.lower().startswith(w)]
        return pre[0] if len(pre) == 1 else None

    # ---------------------------------------------------------------- typed
    def typed(self, c) -> bool:
        """'@name' on its own: handled (True) when it's a player and not one of MudPilot's own @ commands."""
        parts = (c or "").strip().split()
        if len(parts) != 1 or not parts[0].startswith("@") or len(parts[0]) < 3:
            return False
        word = parts[0][1:]
        from .remote import COMMANDS
        if "@" + word.lower() in COMMANDS:
            return False
        name = self.resolve(word)
        if not name:
            return False
        self.start(name)
        return True

    def start(self, name):
        self.asked = {"name": name, "t": time.time()}
        self.s.log(f"Meet {name}: asking where they are (@where) — then going there")
        self.s.send(f"/{name} @where", from_bot=True)

    # ---------------------------------------------------------------- answer
    def answer(self, sender, msg) -> bool:
        a = self.asked
        if not a or (sender or "").lower() != a["name"].lower():
            return False
        if time.time() - a["t"] > ANSWER_SECS * 3:
            self.asked = None
            return False
        from .comeback import WHERE_RE
        m = WHERE_RE.search(msg)
        room = (int(m.group(1) or m.group(3)), int(m.group(2) or m.group(4))) if m else None
        w = self.s.world
        name = a["name"]
        if not room or not w.room(room):
            room, why = self._megamud_room(msg)
            if room is None and why is None:
                return False                     # (not a @where answer)
            if room is None:
                self.asked = None
                self.s.log(f"Meet {name}: {why} — not going (Dan, 12-22: only when it's sure of the room)")
                return True
        self.asked = None
        if self.s.state.room and tuple(self.s.state.room) == tuple(room):
            self.s.log(f"Meet {name}: they're here already ({room[0]}/{room[1]})")
            return True
        r = w.room(room)
        self.s.log(f"Meet {name}: at {r.name if r else '?'} ({room[0]}/{room[1]}) — going there")
        b = self.s.bot
        try:
            b.goto_bg(room, _by="meet.you")      # (yours: sys goto's may be used, like a Go to you pick)
        except Exception as ex:
            self.s.log(f"Meet {name}: couldn't start the Go to ({ex})")
        return True

    def _megamud_room(self, msg):
        """A MegaMUD answer ('{Eastern Road (Exits: N,NW)}') names the room, not its number: go only when that's one
        room — the only room with that name and exits, or the only one of them in your Rooms.md. (room, None), or
        (None, why) when unsure, or (None, None) when it isn't a @where answer at all."""
        from .comeback import Comeback
        m = Comeback.MM_WHERE_RE.match((msg or "").strip())
        if not m:
            return None, None
        w = self.s.world
        rname = m.group(1).strip().strip("{").strip()
        exits = {x.strip().upper() for x in m.group(2).split(",") if x.strip()}
        try:
            cands = list(w.candidates(rname, exits) or [])
        except Exception:
            cands = []
        cands = sorted({tuple(c) for c in cands})
        if len(cands) == 1:
            return cands[0], None
        if not cands:
            return None, f"no room called '{rname}' with exits {','.join(sorted(exits)) or '-'} on the map"
        try:
            known = {tuple(k) for _a, _n, k in self.s.known_rooms() if k}
        except Exception:
            known = set()
        ks = [c for c in cands if c in known]
        if len(ks) == 1:
            return ks[0], None
        return None, f"'{rname}' could be any of {len(cands)} rooms"

    def tick(self):
        a = self.asked
        if a and time.time() - a["t"] > ANSWER_SECS:
            self.asked = None
            self.s.log(f"Meet {a['name']}: no answer to @where in {ANSWER_SECS} s — they may not let you @where them "
                       "(their remote commands), or aren't on")
