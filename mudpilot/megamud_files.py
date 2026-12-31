"""Read/write MegaMUD path (.mp) and room (Rooms.md) files, and resolve path steps
to exact MME map/room numbers.

.mp layout (as written by MegaMUD / MME):
    [Path or Loop Name][Author]
    [CODE:Group:From Room Name]
    [CODE:Group:To Room Name]            (omitted for loops)
    STARTHASH:ENDHASH:nSteps:-1:0:Needed Item::
    ROOMHASH:FLAGS:DIR[pre-cmd,pre-cmd]  (one line per step; hash = room the step starts in)

Rooms.md line:  HASH8:FLAGS:0:0:0:CODE:Group:Room Name
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

from .worlddb import DIRS, NOT_MOVES, WorldDB, clean_move, norm_dir

STEPF = {
    "DARK": 0x1, "REST": 0x2, "DONTREST": 0x4, "NOLIGHT": 0x8, "STASH": 0x10,
    "NOATTACK": 0x40, "RELEARN": 0x80, "SUSPECT": 0x100, "DISARM": 0x200,
    "CANPICK": 0x400, "CYCLED": 0x8000,
}
ANY_ROOM = "FFFFFFFF"     # MegaMUD's hash for a step done wherever you are (a RELEARN command step)


@dataclass
class Step:
    hash: str             # MegaMUD hash of the room the step starts in
    flags: int
    move: str             # "N" / "SW" … or a raw command (text exits like "go path")
    pre: list = field(default_factory=list)   # commands to send before moving
    room: tuple | None = None                 # resolved MME room where the step starts
    dest: tuple | None = None                 # resolved MME room after the step

    @property
    def dir(self) -> str | None:
        return self.move if self.move in DIRS else None

    def flag(self, name: str) -> bool:
        return bool(self.flags & STEPF[name])

    def to_line(self) -> str:
        pre = ("[" + ",".join(self.pre) + "]") if self.pre else ""
        return f"{self.hash}:{self.flags:04X}:{self.move}{pre}"


def step_exit(world, stp):
    """The MME exit a path step takes, or None. (0.8.201, walk check: a room-command step holds the command —
    'dig grave' — and the exit is stored under '@dig grave', so looking it up by stp.dir found nothing: the shovel
    it needs, its toll, trap or quest flag were never seen, and Go to walked there and spammed 'dig grave'.)"""
    r = world.room(stp.room) if getattr(stp, "room", None) else None
    if r is None:
        return None
    if stp.dir:
        return r.exits.get(stp.dir)
    mv = _own_move(stp.move)
    if not mv:
        return None
    hits = [e for e in r.exits.values() if e.accepts(mv)]
    if len(hits) > 1 and stp.dest:
        hits = [e for e in hits if tuple(e.to) == tuple(stp.dest)] or hits
    return hits[0] if hits else None


@dataclass
class MPath:
    name: str
    author: str
    start_hash: str
    end_hash: str
    start_label: str = ""
    end_label: str = ""
    start_code: str = ""
    end_code: str = ""
    needed_item: str = ""
    start_group: str = ""      # MegaMUD area folder ("Terra Fuego")
    end_group: str = ""
    steps: list = field(default_factory=list)
    filename: str = ""
    resolved: bool = False
    resolve_note: str = ""
    room_start: str = ""       # MME's names for its first / last room (resolve_path) — only for the title
    room_end: str = ""

    @property
    def is_loop(self) -> bool:
        return self.start_hash == self.end_hash

    @property
    def title(self) -> str:
        if self.name:
            return self.name
        # (report 2026-12-03, Ajp: MegaMUD paths written as '[][Author]' with no [code:area:room] lines had the
        #  title ' → ', so the Paths list showed no names — 126 of 4,510 in a real paths folder. MME's room names
        #  when the path matched the map, else its file name; the file's own labels still win)
        s = self.start_label or self.room_start
        e = self.end_label or self.room_end
        if self.is_loop:
            if s:
                return f"Loop @ {s}"
        elif s or e:
            return f"{s or '?'} → {e or '?'}"
        base = os.path.splitext(os.path.basename(self.filename or ""))[0]
        return base or ("loop" if self.is_loop else "path")

    def rooms(self) -> list:
        return [s.room for s in self.steps if s.room]


def _parse_step(line: str) -> Step | None:
    parts = line.strip().split(":", 2)
    if len(parts) < 3 or not re.fullmatch(r"[0-9A-Fa-f]{8}", parts[0]):
        return None
    try:
        flags = int(parts[1], 16)
    except ValueError:
        flags = 0
    body = re.sub(r"[\x00-\x1f\x7f]", "", parts[2]).strip()   # (a stray control byte, 'N\x05': loopsC LC1b)
    pre = []
    m = re.match(r"^([^\[]*)\[(.*)\]\s*$", body)
    if m:
        body = m.group(1).strip()
        pre = [c.strip() for c in m.group(2).split(",") if c.strip()]
    d = norm_dir(body)
    return Step(parts[0].upper(), flags, d if d else body, pre)


def read_mp(path: str) -> MPath:
    with open(path, "r", encoding="latin-1", errors="replace") as f:
        lines = [l.rstrip("\r\n") for l in f if l.strip()]
    if not lines:
        raise ValueError("empty path file")
    head = re.findall(r"\[([^\]]*)\]", lines[0])
    name = head[0] if head else ""
    author = head[1] if len(head) > 1 else ""
    labels, idx = [], 1
    while idx < len(lines) and lines[idx].startswith("["):
        labels.append(lines[idx].strip()[1:-1])
        idx += 1
    if idx >= len(lines):
        raise ValueError("missing path header line")
    if not name and not author and labels and "][" in labels[0] and ":" not in labels[0]:
        # (bug hunt 12-20, megamud_import: the stock Dhelloop.mp is '[][]' then '[Dhelvanen, Trade Loop][Kitty &
        #  Wulfman]' — read as its start room, the loop was 'Loop @ Dhelvanen, Trade Loop][Kitty & Wulfman')
        name, author = (re.findall(r"\[([^\]]*)\]", "[" + labels.pop(0) + "]") + ["", ""])[:2]
    hdr = lines[idx].split(":")
    idx += 1
    mp = MPath(name, author, hdr[0].upper(), (hdr[1] if len(hdr) > 1 else hdr[0]).upper(),
               needed_item=hdr[5] if len(hdr) > 5 else "", filename=path)

    def label(l):
        p = l.split(":", 2)                     # [CODE:Area:Room name]
        return (p[0], p[1] if len(p) > 2 else "", p[2] if len(p) > 2 else l)

    if labels:
        mp.start_code, mp.start_group, mp.start_label = label(labels[0])
    if len(labels) > 1:
        mp.end_code, mp.end_group, mp.end_label = label(labels[1])
    elif mp.is_loop:
        mp.end_code, mp.end_group, mp.end_label = mp.start_code, mp.start_group, mp.start_label
    for l in lines[idx:]:
        s = _parse_step(l)
        if s:
            mp.steps.append(s)
    if not mp.steps:
        raise ValueError("no steps found")
    return mp


def write_mp(mp: MPath, path: str):
    out = [f"[{mp.name if mp.is_loop else ''}][{mp.author or 'MudPilot'}]"]
    out.append(f"[{mp.start_code or 'FFFF'}:{mp.start_group or 'MudPilot'}:{mp.start_label}]")
    if not mp.is_loop:
        out.append(f"[{mp.end_code or 'FFFE'}:{mp.end_group or 'MudPilot'}:{mp.end_label}]")
    out.append(f"{mp.start_hash}:{mp.end_hash}:{len(mp.steps)}:-1:0:{mp.needed_item}::")
    out += [s.to_line() for s in mp.steps]
    # (bug hunt 2026-12-06, path_import_sweep: a name with a character latin-1 hasn't got — 'Tidepool – full', a pasted
    #  dash — raised after the file was opened, leaving it empty. Encoded first; such a character becomes '?')
    data = ("\r\n".join(out) + "\r\n").encode("latin-1", "replace")
    from .jsonfile import write_bytes
    write_bytes(path, data)       # (bug hunt 12-20: a crash / full disk mid-write left the path or loop cut short)


def read_rooms_md(path: str) -> list[dict]:
    rows = []
    with open(path, "r", encoding="latin-1", errors="replace") as f:
        for line in f:
            p = line.rstrip("\r\n").split(":")
            if len(p) >= 8 and re.fullmatch(r"[0-9A-Fa-f]{8}", p[0]):
                rows.append({"hash": p[0].upper(), "code": p[5], "group": p[6], "name": ":".join(p[7:])})
    return rows


def find_mp_files(folder: str) -> list[str]:
    out = []
    for root, _dirs, files in os.walk(folder):
        out += [os.path.join(root, f) for f in files if f.lower().endswith(".mp")]
    return sorted(out)


# ---------------------------------------------------------------- resolving
def _own_move(move) -> str:
    """The room command inside a party step: '@party go portal' → 'go portal' (the @party part is for the followers;
    the walker sends both). (bug hunt 2026-12-06, path_import_sweep: matched as written, no MME exit took it, so 16 NPP
    '@party go portal' paths didn't match at all and 32 others only by a guessed bridge.) A direction stays as written:
    in all 3 library files with one ('@party w', '.@party e') the recorded leader stood still — only the party moved."""
    mv = (move or "").strip()
    if mv.lstrip(".").lower().startswith(("@party ", "@do ")):
        inner = clean_move(mv)
        return mv if norm_dir(inner) else inner
    return mv


def _advance(world: WorldDB, room, step: Step):
    if step.dir:
        return world.neighbor(room, step.dir)
    mv = _own_move(step.move)
    # raw command: find a text/action exit whose command matches
    r = world.room(room)
    if not r or not mv:
        return None
    cmd = mv.lower()
    for ex in r.exits.values():
        if ex.accepts(cmd):
            return ex.to
        # (2026-11-29 bug hunt: no substring test on the exit's type — 'i' / 'l' matched '(Hidden…)' / '(Door…)' /
        #  'go portal' and inventory 'walked' ELGRLOO2's last step through 7/21's hidden NE)
    return None


_MAX_SLIPS = 2      # steps whose recorded hash is another room's, but MME's exit for the move is there


def _unmoved_any_room(world, cur, step, nxt, want) -> bool:
    """An 'any room' (FFFFFFFF) direction step whose recording didn't move: the next step's hash is this room's own
    and not the hash of where the move leads. (report 12-31, Stock board, HCWSLOOP 'Orc Barracks (easy)': step 42 is
    'FFFFFFFF:e' between two 's' steps in the same column of look-alike Orc Barracks rooms. Taken as a real move it
    put the path one column east — same room name, so it passed as 'slips' — and the walk stopped at step 70 every
    lap in a corner with no east exit.)"""
    if not step.dir or nxt is None or not want or want.upper() == ANY_ROOM:
        return False
    here, there = world.room(cur), world.room(nxt)
    return bool(here and here.mega_hash == want and (not there or there.mega_hash != want))


def _renamed(world, cur, h, step) -> bool:
    """The room was renamed since the path was recorded: the hash's exits part (its last 5 digits) is the same and MME
    has the step's move. (bug hunt 12-20, megamud_import: Paradigm renamed whole stretches — 'Misty Swamp Path' →
    'Misty Bog', 'Marshland' → 'Overgrown Path', the Dragon's Fang tunnels — and every step there counted as a slip:
    20 library paths — SMLGLOOP, STONLOO2, BLMOLOOP, DTE3LOOP… — never matched: no walking to them, no re-anchor)"""
    return bool(h and len(h) == 8 and h[3:] == step.hash[3:] and _advance(world, cur, step) is not None)


def resolve_path(world: WorldDB, mp: MPath, hint=None) -> bool:
    """Walk the path through the MME exit graph from every room whose hash matches the
    start; keep the start that stays consistent with every step's hash. Fills step.room
    / step.dest with exact map/room numbers."""
    starts = list(world.by_hash.get(mp.steps[0].hash, []))
    if not starts and mp.steps[0].hash.upper() == ANY_ROOM:
        starts = list(world.by_hash.get(mp.start_hash, []))
    # (report 12-25, Stock board: the shared 'Newhaven Arena' loops were recorded where 1/2150 has a down exit too —
    #  hash ABC50002; Stock MME's arena is ABC10002. Steps after the first already let the exits part differ, the
    #  start didn't: the whole loop came out unmatched and stopped 6 s after starting IN the arena. A start whose
    #  name part matches and that takes step 1's move is tried when no room has the exact hash — no bridges, and at
    #  least half the steps exact, so a same-named stranger can't win)
    fuzzy = not starts and _near_starts(world, mp.steps[0])
    if fuzzy:
        starts = fuzzy
    tied = False
    if hint and hint in starts:
        starts.remove(hint)
        starts.insert(0, hint)
    best, best_score, best_bridges, best_end = None, -1, [], False
    best_stays, best_drops = [], []
    for st in starts:
        cur, rooms, score, bridges, slips, stays, drops = st, [], 0, [], 0, [], []
        for i, s in enumerate(mp.steps):
            if cur is None:
                break
            h = world.room(cur).mega_hash if world.room(cur) else None
            # (0.8.201, walk check: MegaMUD writes 'FFFFFFFF' for a step done wherever you are — 'hide 500 gold' in
            #  the Lower Bristlewood and Dark-elf Royal Guards loops. Compared as a real hash it broke the whole path)
            any_room = s.hash.upper() == ANY_ROOM
            if h == s.hash or any_room:
                score += 1
            elif not s.flag("DARK"):
                # tolerate hidden-exit differences: name part must still match
                if not h or h[:3] != s.hash[:3] and not _renamed(world, cur, h, s):
                    # (0.8.227.23, Grimor's Graveyard small loop: MegaMUD wrote the Tomb Entrance's hash on the step
                    #  out of the room east of it — one slip, every other of the 44 steps lines up — and the whole
                    #  loop was unmatched, so Rego stopped the moment it was knocked off. A slip or two is a recording
                    #  glitch when MME's exit for that move is there; the clean start still wins on score)
                    if i == 0 or slips >= min(_MAX_SLIPS, len(mp.steps) // 10) or _advance(world, cur, s) is None:
                        break
                    slips += 1
            nxt = _advance(world, cur, s)
            nxt = _scatter_to(world, cur, s, mp.steps[i + 1].hash if i + 1 < len(mp.steps) else mp.end_hash, nxt)
            if any_room and _unmoved_any_room(world, cur, s, nxt,
                                              mp.steps[i + 1].hash if i + 1 < len(mp.steps) else mp.end_hash):
                nxt = cur                                # recorded without moving: skipped (never sent)
                drops.append(i)
            word = (_own_move(s.move).lower().split() or [""])[0]   # ('@party eq phoenix feather': '' — a command)
            if nxt is None and not s.dir and (any_room or not word or word in NOT_MOVES):
                nxt = cur                                # a command, not a move: still here (no bridge spent)
            if nxt is None and not s.dir and h and word not in _GO_WORDS and \
                    h == (mp.steps[i + 1].hash if i + 1 < len(mp.steps) else mp.end_hash):
                # (Dan 12-13, the stock Tomb Loop: eight 'pull lever' steps, each followed by a step from the same
                #  room — a command done where you stand. Bridged as moves they used up the 6 bridges and the
                #  whole loop came out unmatched, so it couldn't be walked to or got back onto)
                nxt = cur
                stays.append(i)
                #  (2026-11-29: also 'i' / 'l' / 'look' — MegaMUD paths end with them; never bridged anywhere)
            if nxt is None and len(bridges) < 6:
                # MME has no exit for this move ('enter pyramid', a portal MME forgot) — the path knows
                # better: bridge to the room the next step starts in (or the path's end)
                nxt = _bridge(world, cur, mp, i)
                if nxt is not None:
                    # (2026-11-29 bug hunt: was this room the step's own room, by its whole hash? A name-only match
                    #  is a same-named twin — 13/530 SW, 10/179 NE… were learned that way and stopped walks)
                    bridges.append((cur, s.move, nxt, h == s.hash or any_room))
            rooms.append((cur, nxt))
            cur = nxt
        # (bug hunt 2026-12-06, path_import_sweep: look-alike starts that match every step — the NPP's portal rooms,
        #  all DCF55500, each portal going somewhere else — were told apart by nothing: the first won, and NPPVMPNP
        #  'went' to 1/2685, not its end room 16/9504. The one that ends in a room with the path's end hash wins)
        last = rooms[-1][1] if rooms else None
        end_ok = bool(last and world.room(last) and world.room(last).mega_hash == mp.end_hash)
        if fuzzy and (bridges or score * 2 < len(mp.steps)):
            continue
        if fuzzy and len(rooms) == len(mp.steps) and best and \
                (score, end_ok, -len(bridges)) == (best_score, best_end, -len(best_bridges)):
            tied = True                            # two near starts walk it equally well: can't tell which
        if len(rooms) == len(mp.steps) and (score, end_ok, -len(bridges)) > (best_score, best_end, -len(best_bridges)):
            tied = False
            best, best_score, best_bridges, best_end = rooms, score, bridges, end_ok
            best_stays, best_drops = stays, drops
            if score == len(mp.steps) and not bridges and end_ok:
                break
    if not best or tied:
        mp.resolved = False
        mp.resolve_note = f"start hash {mp.steps[0].hash} not found in MME data" if not starts or fuzzy \
            else "steps don't line up with MME exits"
        return False
    for s, (r, d) in zip(mp.steps, best):
        s.room, s.dest = r, d
    for i in best_stays:
        # done where you stand: a step of commands only (the walker sends them, waits for the game, goes on)
        s = mp.steps[i]
        s._was_move = s.move                       # (the match cache keeps which steps these are: Session)
        s.pre, s.move = list(s.pre or []) + [s.move], ""
    for i in best_drops:
        drop_step(mp.steps[i])
    if not getattr(mp, "rush", None):
        mp.rush = _loop_gates(world, mp)
    mp.resolved = True
    a, b = world.room(best[0][0]), world.room(best[-1][1] or best[-1][0])
    mp.room_start, mp.room_end = (a.name if a else ""), (b.name if b else "")
    mp.bridges = [b[:3] for b in best_bridges]
    mp.guessed_bridges = [b[:3] for b in best_bridges if not b[3]]
    for src, move, dst, exact in best_bridges:
        if not exact:
            continue                               # walked from a look-alike twin: fine for this path, not a map fact
        if src[0] != dst[0] or _room_action(world, src, move):
            # (0.8.201, walk check: a guess onto another map, or an action that opens one of the room's own exits —
            #  3/817 'raise idol' was learned as a teleport into 13/3812's swamp. Fine for walking this path, never
            #  saved as an exit for routes)
            continue
        world.add_learned(src, move, dst)          # now routes can use it too
    mp.resolve_note = f"{best_score}/{len(mp.steps)} steps exact" + (
        f", {len(best_bridges)} move(s) MME doesn't have" if best_bridges else "") + (
        ", start room's exits differ from MME's" if fuzzy else "")
    return True


def drop_step(s):
    """An any-room move the recording never made (_unmoved_any_room): the walker skips it."""
    s._was_move, s._dropped = s.move, True
    s.move = ""


def _near_starts(world, step) -> list:
    """Rooms whose hash has the step's name part (first 3 digits) but other exits, and that take the step's move —
    the start room as recorded on a board / game version with an exit more or less."""
    h = (step.hash or "").upper()
    if len(h) != 8 or h == ANY_ROOM:
        return []
    idx = getattr(world, "_by_name_hash", None)
    if idx is None or idx[0] is not world.by_hash or idx[1] != len(world.by_hash):
        d = {}
        for k, rooms in world.by_hash.items():
            if k and len(k) == 8:
                d.setdefault(k[:3].upper(), []).extend(rooms)
        idx = (world.by_hash, len(world.by_hash), d)
        try:
            world._by_name_hash = idx
        except AttributeError:
            pass
    return [r for r in idx[2].get(h[:3], []) if _advance(world, r, step) is not None]


# a text exit's first word: a real move even when both rooms look alike (the pyramid, portals between twins)
_GO_WORDS = {"go", "enter", "climb", "walk", "jump", "swim", "crawl", "step", "leave", "exit", "board", "ride",
             "run", "dive", "slide", "squeeze", "descend", "ascend", "follow", "wade", "sail", "row", "drop",
             "fall", "teleport", "touch", "use", "pass", "through",
             # (sweep 12-13: these take you somewhere that can look just like where you were — 'ask sphinx fire' in the
             #  pyramid, 'say travel' to the Gypsy Spirit, 'rub bloodstone orb')
             "ask", "say", "rub", "pray", "read", "chant", "speak", "tell", "knock", "kneel", "ring", "yell",
             "whisper", "sing", "kiss", "blow", "open", "unlock", "light", "drink", "eat", "wave", "invoke"}


def _loop_gates(world, mp) -> list:
    """An imported path that pulls a lever in one room and then walks through the hidden exit it opens a few rooms on
    (the stock Tomb Loop: 6/889's lever opens 6/878 west): if that exit isn't open when we get there, go back to the
    lever and pull it again (Bot._rush_retry). No hurrying on the way, unlike a timed gate on a Go to — the party
    fights as usual ('hurry': False)."""
    out = []
    steps = mp.steps
    for i, s in enumerate(steps):
        if not s.dir or not s.room:
            continue
        r = world.room(s.room)
        ex = r.exits.get(s.dir) if r else None
        if not ex or not getattr(ex, "actions", None):
            continue
        for a in ex.actions:
            at, cmds = a.get("at"), [c.lower() for c in (a.get("cmds") or [])]
            if not at or not cmds:
                continue
            j = next((j for j in range(i - 1, max(-1, i - 40), -1)
                      if steps[j].room == tuple(at) and not steps[j].move
                      and any((c or "").strip().lower() in cmds for c in steps[j].pre or [])), None)
            if j is not None:
                out.append({"begin": j, "first": j, "gate": i, "room": s.room, "dir": s.dir, "hurry": False})
                break
    return out


def _scatter_to(world, cur, step, want, nxt):
    """A move that drops you somewhere random in a range (the asylum's n/s/e/w, 9/1291's portal with a low ability):
    MME's one fixed exit is only one of the rooms it can land in. The room in that range with the next step's hash —
    (path_import_sweep 2026-12-06: APORSPST was recorded landing in 9/1310; MME's 'go portal' is 9/1424)."""
    if nxt is not None and world.room(nxt) and world.room(nxt).mega_hash == want:
        return nxt
    sc = (getattr(world, "scatter", None) or {}).get(cur) or ()
    if not sc or want == ANY_ROOM:
        return nxt
    mv = _own_move(step.move)
    d = step.dir or norm_dir(mv)
    for e, _gate in sc:
        if (e.dir == d if d else e.accepts(mv)) and world.room(e.to) and world.room(e.to).mega_hash == want:
            return e.to
    return nxt


def _room_action(world: WorldDB, room, move) -> bool:
    """`move` is the action of one of this room's exits ('raise idol' opens 3/817's hidden north)."""
    r = world.room(room)
    m = (move or "").strip().lower()
    if not r or not m:
        return False
    for ex in r.exits.values():
        try:
            if m in [c.lower() for c in ex.action_cmds()] or any(
                    m == (c or "").strip().lower() for a in ex.actions for c in (a.get("cmds") or [])):
                return True
        except Exception:
            continue
    return False


def _bridge(world: WorldDB, cur, mp: MPath, i):
    """The room after step i when MME has no exit for it: one that has the next step's hash (or the end's),
    on the same map, whose own next move lines up with the path; the nearest room number if several do."""
    want = mp.steps[i + 1].hash if i + 1 < len(mp.steps) else mp.end_hash
    cands = list(world.by_hash.get(want, []))
    if not cands:
        return None
    same = [c for c in cands if c[0] == cur[0]] or cands
    if i + 2 <= len(mp.steps) - 1 and len(same) > 1:
        nxt_step = mp.steps[i + 1]
        after = mp.steps[i + 2].hash
        fit = []
        for c in same:
            n2 = _advance(world, c, nxt_step)
            if n2 and world.room(n2) and world.room(n2).mega_hash[:3] == after[:3]:
                fit.append(c)
        same = fit or same
    if len(same) > 12:
        return None                                  # far too ambiguous to guess
    return min(same, key=lambda c: abs(c[1] - cur[1]))


def path_from_route(world: WorldDB, start, exits: list, name: str = "", author: str = "MudPilot") -> MPath:
    """Build a MegaMUD-compatible path from a BFS route (list of Exit)."""
    steps, cur, rush = [], start, []
    for ex in exits:
        at = world.action_at(ex) if hasattr(world, "action_at") else None
        if at and at != cur and at in world.rooms:
            # the exit is opened from other rooms ('push block' in 12/1808 opens 12/1811's north wall; the mummy's
            # gate 1/1056 N needs the levers in 1/1038 and 1/1044): walk to each, do it, come back, go through
            tour = _lever_tour(world, cur, ex)
            if tour:
                sub, gate_pre, first = tour
                begin = len(steps)
                steps.extend(sub)
                steps.append(Step(world.room(cur).mega_hash, 0, ex.dir, gate_pre, cur, ex.to))
                for s in steps[begin + first:]:
                    s.flags |= STEPF["NOATTACK"]      # (Dan: the gate's on a timer — run, don't fight)
                rush.append({"begin": begin, "first": begin + first, "gate": len(steps) - 1, "room": cur,
                             "dir": ex.dir})
                cur = ex.to
                continue
        pre, move, flags = [], ex.dir, 0
        if ex.kind == "hidden" and "search" in ex.etype.lower():
            pre = [f"search {ex.dir.lower()}"]
        elif ex.kind in ("hidden", "door") and ex.action_cmds() and not (at and at != cur):
            pre = ex.action_cmds()                 # e.g. 'pull lever' opens it
        elif ex.kind == "text" and ex.text_command:
            move = ex.text_command
        elif ex.kind == "trap":
            flags |= STEPF["DISARM"]
        if getattr(world, "segments", None):
            from .board_fixes import pre_for
            pre = pre_for(world, cur, ex) + list(pre)
        steps.append(Step(world.room(cur).mega_hash, flags, move, pre, cur, ex.to))
        if getattr(ex, "scatter", None):
            steps[-1]._scatter = ex.scatter          # a random drop (the asylum): it may land elsewhere in range
        cur = ex.to
    s_room, e_room = world.room(start), world.room(cur)
    mp = MPath(name, author, s_room.mega_hash, e_room.mega_hash,
               start_label=s_room.name, end_label=e_room.name, steps=steps, resolved=True,
               resolve_note="built from MME")
    mp.rush = rush                                   # lever gates on this path (Bot._rush_retry)
    return mp


def _lever_tour(world, gate, ex):
    """The walk round an exit's levers: (steps, the gate step's own commands, index of the first lever step) or
    None. Each action is done in its room ('at', else the gate room), in order, then back to the gate."""
    acts = ex.steps_needed() if hasattr(ex, "steps_needed") else (getattr(ex, "actions", None) or [])
    if not acts:
        return None
    steps, pos, pending, first = [], gate, [], None
    for a in acts + [None]:
        to = gate if a is None else (tuple(a["at"]) if a.get("at") else gate)
        if to != pos:
            # (never through the gate itself on the way to its levers — 0.8.213: the Darkened Tunnels' 15/477 N, whose
            #  lever at 15/604 is closest through 15/478, gave no tour at all)
            leg = world.route(pos, to, max_nodes=20000, avoid={ex.to} if to != ex.to else None)
            if leg is None or any(world.action_at(x) for x in leg):
                return None
            sub = path_from_route(world, pos, leg).steps
            if not sub:
                return None
            if pending:
                sub[0].pre = pending + list(sub[0].pre or [])
                if first is None:
                    first = len(steps)
                pending = []
            steps.extend(sub)
            pos = to
        if a is not None:
            pending.append((a.get("cmds") or ["pull lever"])[0])
    if not steps or first is None:
        return None
    return steps, pending, first


def anchor_path(world: WorldDB, mp: MPath, j: int, room) -> bool:
    """Re-resolve the path assuming step j starts in `room` (your real position).
    Walks forward (wrapping for loops) checking each step's hash. Returns success."""
    n = len(mp.steps)
    order = list(range(j, n)) + (list(range(0, j)) if mp.is_loop else [])
    cur, assigned, slips = room, [], 0
    for i in order:
        s = mp.steps[i]
        r = world.room(cur) if cur else None
        any_room = s.hash.upper() == ANY_ROOM        # (bug hunt 2026-11-29, coverage: as resolve_path — a 'hide gold'
        if not r:                                    #  step broke every re-anchor of its loop)
            return False
        if not any_room and r.mega_hash != s.hash and r.mega_hash[:3] != s.hash[:3] and not s.flag("DARK") \
                and not _renamed(world, cur, r.mega_hash, s):
            # (bug hunt 2026-12-06: as resolve_path — a recording slip or two where MME's exit is there)
            if i == j or slips >= min(_MAX_SLIPS, n // 10) or _advance(world, cur, s) is None:
                return False
            slips += 1
        nxt = _advance(world, cur, s)
        if any_room and _unmoved_any_room(world, cur, s, nxt, mp.steps[(i + 1) % n].hash if i + 1 < n or mp.is_loop
                                          else mp.end_hash):
            nxt = cur                                # (report 12-31: as resolve_path)
        word = (_own_move(s.move).lower().split() or [""])[0]
        if nxt is None and not s.dir and (any_room or not word or word in NOT_MOVES):
            nxt = cur                                # a command, not a move: still here
            # (bug hunt 2026-12-06: as resolve_path — 'hide 500 gold' / 'stat' / 'i' with the room's own hash broke
            #  every re-anchor of 20 library loops: WSPRLOOP, SPCWLOO2, CTL1LOOP, ELGRLOO2…)
        elif s.room and tuple(s.room) == tuple(cur) and s.dest and nxt != s.dest:
            # (path_import_sweep 2026-12-06: also a random drop resolve_path placed — the asylum, 9/1291's portal)
            nxt = s.dest                             # a move MME hasn't got, already bridged by resolve_path from here
        assigned.append((i, cur, nxt))
        cur = nxt
    for i, a, b in assigned:
        mp.steps[i].room, mp.steps[i].dest = a, b
    mp.resolved = True
    return True
