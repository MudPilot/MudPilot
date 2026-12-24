"""'sys map' — a board's own picture of the rooms round you (Dan, 12-23: "Most places that allow goto's also have sys
map, not opposed to mudpilot trying it once on a goto board and remembering for future reference if it works or not.
Would likely eliminate the need to walk around and find itself").

The game draws a grid centred on you ('X'): a room every 3 columns / 3 rows, '--' east-west links, '|' north-south,
'\\' and '/' the diagonals. MudPilot lays out the MME map the same way round each room it could be in and keeps the
one that fits. Whether the board has it is remembered per board (sysmap.json in the board folder)."""
import json
import os
import re
import time

MAP_LINE_RE = re.compile(r"^[ *\-|/\\A-Z#@+&$%?!o0]*$")
STEP = 3
DIRS = {"N": (0, -1), "S": (0, 1), "E": (1, 0), "W": (-1, 0),
        "NE": (1, -1), "NW": (-1, -1), "SE": (1, 1), "SW": (-1, 1)}
NO_CMD_RE = re.compile(r"^(?:Huh\?|Unknown command|That is not a valid|Invalid command|There is no such command|"
                       r"Your command had no effect)", re.I)


def parse(lines):
    """Map lines → ({(dx, dy): char}, {frozenset((a, b))}) with you at (0, 0); None when there's no 'X'."""
    grid = [ln.rstrip("\r\n") for ln in lines]
    at = None
    for r, ln in enumerate(grid):
        c = ln.find("X")
        if c >= 0:
            at = (c, r)
            break
    if not at:
        return None
    cx, cy = at

    def ch(c, r):
        if 0 <= r < len(grid) and 0 <= c < len(grid[r]):
            return grid[r][c]
        return " "

    nodes = {}
    for r, ln in enumerate(grid):
        for c, x in enumerate(ln):
            if x not in " -|/\\" and (c - cx) % STEP == 0 and (r - cy) % STEP == 0:
                nodes[((c - cx) // STEP, (r - cy) // STEP)] = x
    edges = set()
    for (dx, dy) in nodes:
        c, r = cx + dx * STEP, cy + dy * STEP
        if ch(c + 1, r) == "-" and ch(c + 2, r) == "-" and (dx + 1, dy) in nodes:
            edges.add(frozenset(((dx, dy), (dx + 1, dy))))
        if ch(c, r + 1) == "|" and (dx, dy + 1) in nodes:
            edges.add(frozenset(((dx, dy), (dx, dy + 1))))
        if ch(c + 1, r + 1) == "\\" and (dx + 1, dy + 1) in nodes:
            edges.add(frozenset(((dx, dy), (dx + 1, dy + 1))))
        if ch(c - 1, r + 1) == "/" and (dx - 1, dy + 1) in nodes:
            edges.add(frozenset(((dx, dy), (dx - 1, dy + 1))))
    xs = [d[0] for d in nodes] or [0]
    ys = [d[1] for d in nodes] or [0]
    box = (min(xs), max(xs), min(ys), max(ys))
    return {"nodes": nodes, "edges": edges, "box": box}


def layout(world, key, box):
    """The MME rooms round `key` laid out like the game's map (flat compass exits only), inside `box`."""
    x0, x1, y0, y1 = box
    pos = {key: (0, 0)}
    at = {(0, 0): key}
    edges = set()
    todo = [key]
    while todo:
        k = todo.pop(0)
        r = world.rooms.get(k)
        if not r:
            continue
        p = pos[k]
        for d, e in (r.exits or {}).items():
            v = DIRS.get(d)
            if not v or getattr(e, "kind", "") in ("text", "action", "trap", "cast", "item", "toll", "other"):
                continue
            q = (p[0] + v[0], p[1] + v[1])
            if not (x0 <= q[0] <= x1 and y0 <= q[1] <= y1):
                continue
            to = tuple(e.to)
            if to in pos:
                if pos[to] == q:
                    edges.add(frozenset((p, q)))
                continue
            if q in at:
                continue                       # (MME rooms that overlap on a flat grid: the first one there keeps it)
            pos[to], at[q] = q, to
            edges.add(frozenset((p, q)))
            todo.append(to)
    return {"nodes": set(at), "edges": edges, "rooms": at}


def score(seen, mine, world=None):
    sn, mn = set(seen["nodes"]), mine["nodes"]
    se, me_ = seen["edges"], mine["edges"]
    s = 2 * len(se & me_) + len(sn & mn) - 2 * len(se ^ me_) - len(sn ^ mn)
    if world is not None:
        # 'L' on the game's map = a lair room (checked against Omni 12-23: every L was an MME lair)
        for p, c in seen["nodes"].items():
            k = mine["rooms"].get(p)
            r = world.rooms.get(k) if k else None
            if r is not None and c in ("L", "*"):
                s += 1 if (c == "L") == bool(r.lair) else -1
    return s


def match(world, seen, candidates):
    """The one room of `candidates` whose surroundings fit the map clearly best, else None."""
    if not seen or not candidates:
        return None
    rated = sorted(((score(seen, layout(world, tuple(k), seen["box"]), world), tuple(k)) for k in candidates),
                   reverse=True)
    best = rated[0]
    if len(seen["edges"]) < 5:
        return None                            # (a corridor or two: too little to tell rooms apart)
    need = len(seen["edges"]) + len(seen["nodes"]) // 2     # (most of what the game drew has to be there)
    if best[0] < need:
        return None
    if len(rated) > 1 and rated[1][0] >= best[0] - 4:
        return None                            # two rooms fit about as well: not sure
    return best[1]


class SysMap:
    """Asks 'sys map' (where the board has it), reads the picture, says which room this is."""
    WAIT = 4.0
    EVERY = 15.0

    def __init__(self, session):
        self.s = session
        self.want = None          # {"t": sent at, "buf": [...], "on": started, "done": cb}
        self._said = False

    # ---- per board: has 'sys map'?
    def _file(self):
        from . import config as _c
        return os.path.join(_c.board_dir(self.s.settings.board), "sysmap.json")

    def known(self):
        """True / False once tried on this board, None not yet."""
        try:
            with open(self._file(), encoding="utf-8") as f:
                return json.load(f).get("works")
        except Exception:
            return None

    def _remember(self, works):
        try:
            os.makedirs(os.path.dirname(self._file()), exist_ok=True)
            with open(self._file(), "w", encoding="utf-8") as f:
                json.dump({"works": bool(works), "t": time.time()}, f)
        except Exception:
            pass

    def usable(self):
        return self.known() is not False and getattr(self.s.settings, "use_sys_map", True)

    # ---- ask
    def ask(self, done):
        """Send 'sys map'; `done(room_or_None)` once the picture's in (or it isn't coming)."""
        now = time.time()
        if not self.usable() or (self.want and now - self.want["t"] < self.WAIT):
            return False
        if getattr(self, "_last", 0) and now - self._last < self.EVERY:
            return False
        self._last = now
        self.want = {"t": now, "buf": [], "on": False, "done": done}
        self.s.send("sys map")
        return True

    def feed(self, text) -> bool:
        """Every game line (prompt stripped). True: it was part of the map."""
        w = self.want
        if not w:
            return False
        if time.time() - w["t"] > self.WAIT:
            self._finish(None, timeout=True)
            return False
        if not w["on"] and NO_CMD_RE.match(text.strip()):
            self._remember(False)
            self.s.log("This board has no 'sys map' — remembered; finding out where we are by walking instead")
            self._finish(None)
            return False
        is_map = bool(MAP_LINE_RE.match(text)) and text.strip().lower() != "sys map"
        if is_map:
            w["on"] = True
            w["buf"].append(text)
            return True
        if w["on"]:
            if any("X" in ln for ln in w["buf"]):
                self._done_map()
            else:
                w["buf"], w["on"] = [], False
        return False

    def tick(self):
        w = self.want
        if w and time.time() - w["t"] > self.WAIT:
            if w["on"] and any("X" in ln for ln in w["buf"]):
                self._done_map()
            else:
                self._finish(None, timeout=True)

    def _done_map(self):
        w = self.want
        seen = parse(w["buf"])
        if seen is None:
            self._finish(None)
            return
        if self.known() is not True:
            self._remember(True)
            self.s.log("This board has 'sys map' — remembered; MudPilot reads it to tell look-alike rooms apart")
        st = self.s.state
        cands = list(st.candidates or [])
        if not cands and st.view:
            cands = list(self.s.world.by_name.get((st.view.name or "").lower(), ()))
        key = None
        try:
            key = match(self.s.world, seen, cands)
            if key is None and len(cands) != len(self.s.world.rooms):
                key = match(self.s.world, seen, list(self.s.world.rooms))   # (~1 s: the whole map)
            if key:
                self.s.log(f"sys map: this is {key[0]}/{key[1]} ({self.s.world.rooms[key].name})")
        except Exception as e:
            self.s.log(f"sys map: {e}")
        self._finish(key)

    def _finish(self, key, timeout=False):
        w, self.want = self.want, None
        if not w:
            return
        if timeout and not w["on"] and self.known() is None:
            pass                                  # (no answer at all: not remembered either way — try another time)
        try:
            w["done"](key)
        except Exception:
            pass
