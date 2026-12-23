"""Feel out where we are (Dan, 12-23: "I want mudpilot to walk a room or two and figure out what room its in...
maybe even just look the different directions make sure its not walking into death").

A Go to that looked and still can't tell which room this is (a look-alike, no 'pro' answer) used to give up with
"Walk a room or two, then Go to again." Now MudPilot does that itself: it peeks every open way out ('l n', 'l e' …),
steps into the safest-looking room — empty first, never into a boss, a monster that attacks on sight or a fight
that could all but kill you — looks / asks 'pro' there, and goes once the room is known. At most MAX_STEPS steps;
if every way out looks deadly it stops and says so."""
import time

from .gamestate import norm_dir

DIR_WORDS = {"N": "north", "S": "south", "E": "east", "W": "west", "NE": "northeast", "NW": "northwest",
             "SE": "southeast", "SW": "southwest", "U": "up", "D": "down"}
BACK = {"N": "S", "S": "N", "E": "W", "W": "E", "NE": "SW", "SW": "NE", "NW": "SE", "SE": "NW", "U": "D", "D": "U"}


class FeelOut:
    MAX_STEPS = 10        # (Dan, 12-23: "if 3 steps isn't enough i dont care if it walks 10")
    PEEK_SECS = 4          # a peek the game didn't answer: count that way as unknown
    SETTLE_SECS = 6        # after a step: time for the room display / 'pro' answer
    GIVE_UP_SECS = 240
    CHAOS = 5              # this many monsters in one room: not stepping in, whatever they are

    def __init__(self, bot):
        self.b = bot
        self.job = None
        bot.st.on_peek.append(self._peeked)

    # ------------------------------------------------------------------ start / stop
    def start(self, target, then=None, ask=True) -> bool:
        b, st = self.b, self.b.st
        v = st.view
        if getattr(b.cfg, "hands_off", False) or st.in_combat or not v or not self._ways(v):
            return False
        self.job = {"target": target, "args": (target, then, ask), "t": time.time(), "steps": 0, "phase": "peek",
                    "peeked": {}, "asked": None, "asked_t": 0.0, "came": None, "moved_t": 0.0, "seq": st.view_seq}
        b.log(f"Go to {target[0]}/{target[1]}: can't tell which room this is — looking around and walking a room or "
              f"two to find out (never into a room that looks deadly)")
        b.status = "Finding out where we are — looking around"
        return True

    def stop(self, why=""):
        if self.job and why:
            self.b.log(why)
        self.job = None

    @property
    def active(self) -> bool:
        return self.job is not None

    # ------------------------------------------------------------------ the game's answers
    def _peeked(self, view):
        j = self.job
        if j and j["asked"] and j["phase"] == "peek":
            j["peeked"][j["asked"]] = view
            j["asked"] = None

    # ------------------------------------------------------------------ every tick
    def tick(self, now=None) -> bool:
        """True while it's busy (the bot's tick should leave the walk alone)."""
        j = self.job
        if not j:
            return False
        b, st = self.b, self.b.st
        now = now or time.time()
        if b.walking:
            self.job = None                      # something else is walking now (you, a Rego): that wins
            return False
        if st.room and not getattr(st, "_title_guess", False):
            self.job = None
            tg, th, ak = j["args"]
            b.log(f"Found it: this is {st.room[0]}/{st.room[1]} — going on to {tg[0]}/{tg[1]}")
            b.replan(tg, th, ak, retry=False, looked=True)
            return True
        if now - j["t"] > self.GIVE_UP_SECS:
            self.stop("Couldn't work out which room this is — walk a room or two yourself, then Go to again.")
            return False
        if st.in_combat:
            return True                          # the fight's handled as usual; carry on after it
        if j["phase"] == "settle":
            if not j.get("located") and now - j["moved_t"] > 1.5:
                j["located"] = True
                b._locate_at = 0
                b.locate_now("feeling out where we are")     # ('pro' where the board has it)
            if now - j["moved_t"] < self.SETTLE_SECS and st.view_seq == j["seq"]:
                return True
            if now - j["moved_t"] < 3:
                return True                      # (a moment for the 'pro' answer behind the room display)
            if j["steps"] >= self.MAX_STEPS:
                self.stop(f"Walked {j['steps']} rooms and still can't tell which room this is — walk a bit yourself, "
                          f"then Go to again.")
                return False
            j.update(phase="peek", peeked={}, asked=None)
            return True
        v = st.view
        ways = self._ways(v) if v else []
        if j["asked"] and now - j["asked_t"] > self.PEEK_SECS:
            j["peeked"][j["asked"]] = None       # no answer: unknown
            j["asked"] = None
        if j["asked"]:
            return True
        todo = [d for d in ways if d not in j["peeked"]]
        if todo:
            d = todo[0]
            j["asked"], j["asked_t"] = d, now
            b.status = f"Finding out where we are — looking {DIR_WORDS.get(d, d)}"
            b.send(f"l {DIR_WORDS.get(d, d.lower())}")
            return True
        d, why = self._pick(ways, j)
        if not d:
            self.stop(f"Can't tell which room this is, and every way out looks dangerous ({why}) — not walking "
                      f"blind. Walk a room yourself, then Go to again.")
            return False
        j["steps"] += 1
        j["came"] = BACK.get(d)
        j["phase"], j["moved_t"], j["seq"] = "settle", now, st.view_seq
        b.log(f"Finding out where we are: stepping {DIR_WORDS.get(d, d)} ({why})")
        b.status = f"Finding out where we are — stepping {DIR_WORDS.get(d, d)}"
        b.send(DIR_WORDS.get(d, d.lower()))
        j["located"] = False
        return True

    # ------------------------------------------------------------------ choosing a way
    def _ways(self, v):
        closed = {norm_dir(c) or c for c in (getattr(v, "closed", None) or ())}
        out = []
        for e in sorted(v.exits or ()):
            d = norm_dir(e) or e
            if d in DIR_WORDS and d not in closed:
                out.append(d)
        return out

    def _risk(self, view):
        """(rank, why): 0 empty, 1 can't see in, 2 monsters we can take, 9 deadly."""
        if view is None:
            return 1, "couldn't see in"
        if view.name in ("(dark)", "(blind)"):
            return 1, "dark"
        mobs = list(view.monsters or [])
        if not mobs:
            return 0, "nothing there"
        b = self.b
        recs = [r for _s, r in mobs if r]
        names = ", ".join(s for s, _r in mobs[:3])
        if len(mobs) >= self.CHAOS:
            return 9, f"{len(mobs)} monsters ({names}…)"        # (Dan: "not walking into absolute chaos")
        if any(r.get("boss") for r in recs):
            return 9, f"a boss: {names}"
        for s, r in mobs:
            try:
                if r and b.is_aggressive(r, s):
                    return 9, f"{s} attacks on sight"
            except Exception:
                pass
        try:
            if recs and b._fight_too_strong(recs, here=False):
                return 9, f"{names} could all but kill you"
        except Exception:
            pass
        return 2, f"{names} (beatable)"

    def _pick(self, ways, j):
        scored = []
        for i, d in enumerate(ways):
            rank, why = self._risk(j["peeked"].get(d))
            back = 1 if d == j.get("came") else 0     # (somewhere new tells us more than where we just were)
            scored.append((rank, back, i, d, why))
        scored.sort()
        if not scored or scored[0][0] >= 9:
            return None, "; ".join(f"{DIR_WORDS.get(s[3], s[3])}: {s[4]}" for s in scored) or "no way out"
        return scored[0][3], scored[0][4]
