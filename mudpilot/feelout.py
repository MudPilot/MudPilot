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
CORNER_PREF = {"S": 0, "SW": 1, "SE": 1, "W": 2, "E": 3}
BACK = {"N": "S", "S": "N", "E": "W", "W": "E", "NE": "SW", "SW": "NE", "NW": "SE", "SE": "NW", "U": "D", "D": "U"}


class FeelOut:
    # (Dan, 12-24, Tank lost in the slums again: "I'd like that to be bulletproof, it should be able to just freely
    #  walk around until it finds a room") — 10 rooms / 4 min → 40 rooms / 15 min, and a room whose every way out
    #  looks deadly waits for things to move and looks again instead of stopping
    MAX_STEPS = 40        # (Dan, 12-23: "if 3 steps isn't enough i dont care if it walks 10")
    PEEK_SECS = 4          # a peek the game didn't answer: count that way as unknown
    SETTLE_SECS = 6        # after a step: time for the room display / 'pro' answer
    GIVE_UP_SECS = 900
    BLOCKED_WAIT = 20      # every way out looks deadly: look again this much later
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
        self.job = {"target": target, "args": (target, then, ask), "t": time.time(), "steps": 0, "phase": "map",
                    "peeked": {}, "asked": None, "asked_t": 0.0, "came": None, "moved_t": 0.0, "seq": st.view_seq}
        b.log(f"Go to {target[0]}/{target[1]}: can't tell which room this is — looking around and walking a room or "
              f"two to find out (never into a room that looks deadly)")
        b.status = "Finding out where we are — looking around"
        return True

    def stop(self, why=""):
        j = self.job
        if j and why:
            self.b.log(why)
        self.job = None
        if j and j.get("drift") and why:
            try:                                 # (started by the drift policy: never just stand there after it)
                self.b._drift_feel_failed(j["drift"])
            except Exception:
                pass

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
        if j["phase"] == "map":
            # (Dan, 12-23: "Most places that allow goto's also have sys map" — the board's own picture of the rooms
            #  round us tells look-alikes apart without walking; tried once a board, remembered: sysmap.py)
            sm = getattr(getattr(b, "s", None), "sysmap", None)
            if sm is None or not sm.usable():
                j["phase"] = "peek"
            elif not j.get("map_sent"):
                j["map_sent"], j["map_t"], j["map_done"] = True, now, False

                def done(key, j=j):
                    j["map_done"] = True
                    if key and self.job is j:
                        st.fix_room(key)
                if sm.ask(done):
                    b.status = "Finding out where we are — reading the board's map"
                    return True
                j["phase"] = "peek"
            else:
                sm.tick()
                if not j["map_done"] and now - j["map_t"] < sm.WAIT + 1:
                    return True
                j["phase"] = "peek"
                if st.room:
                    return True                  # (the map placed us: the next tick goes on to the target)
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
            j.update(phase="map", peeked={}, asked=None, map_sent=False)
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
        if now < j.get("blocked_until", 0):
            return True
        d, why = self._pick(ways, j)
        if not d:
            if now - j["t"] + self.BLOCKED_WAIT < self.GIVE_UP_SECS:
                j["blocked_until"] = now + self.BLOCKED_WAIT
                j["peeked"] = {}
                b.status = f"Finding out where we are — every way out looks dangerous ({why}); looking again shortly"
                if now - j.get("blocked_said", 0) > 60:
                    j["blocked_said"] = now
                    b.log(f"Every way out looks dangerous ({why}) — waiting for it to move, then looking again")
                return True
            self.stop(f"Can't tell which room this is, and every way out looks dangerous ({why}) — not walking "
                      f"blind. Walk a room yourself, then Go to again.")
            return False
        j["steps"] += 1
        j.setdefault("visited", set()).add(self._sig(v))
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
            # (Dan, 12-31: "running between 2 rooms repeatedly isn't a good option … it needs to walk 4 or 5 rooms in
            #  all directions to figure out where its at" — a room we've already stood in comes after any new one)
            seen = 1 if self._sig(j["peeked"].get(d)) in j.get("visited", ()) else 0
            # (Dan, 12-31: in a block of look-alike rooms — the Orc Barracks is "just a big square" — head for the
            #  southwest / southeast corner: the edges and corners have the fewest look-alikes, so south first, then
            #  west, then east, among ways that look as safe as each other)
            pref = CORNER_PREF.get(d, 9)
            scored.append((rank, seen, back, pref, i, d, why))
        scored.sort()
        if not scored or scored[0][0] >= 9:
            return None, "; ".join(f"{DIR_WORDS.get(s[5], s[5])}: {s[6]}" for s in scored) or "no way out"
        return scored[0][5], scored[0][6]

    @staticmethod
    def _sig(view):
        """A room as far as we can tell it apart from here: its name and ways out."""
        if view is None:
            return None
        return ((view.name or "").lower(), frozenset(norm_dir(e) or e for e in (view.exits or ())))
