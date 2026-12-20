"""Monsters that split into more monsters when killed — fought after the ones that don't (a player's report, 12-13:
stitched zombies). "The zombie splits into a seperate torso and waist!", "The waist is sliced in half, splitting its
legs!", "The torso falls apart into other pieces!" — killing the big ones first filled the room with legs, arms and
heads all swinging at once; clearing the pieces that don't split first keeps it to a few at a time.

Learned from those lines (by monster family: 'small stitched zombie' → 'stitched zombie') and kept per board in
<data root>\\shared\\boards\\<board>\\splitters.json, so every character on the board knows. Your own Attack order
(Game Data → Monsters: First / Last) always wins."""
from __future__ import annotations

import json
import os
import re

from . import config
from .spelltune import family

# what it splits into isn't "falls to pieces on the ground" (that's a death)
SPLIT_RE = re.compile(r"^the ([a-z][a-z' -]*?) (?:splits into|falls apart into|breaks apart into|"
                      r"is sliced in half, splitting)\b", re.I)
KNOWN = {"stitched zombie", "severed waist", "severed torso", "gibbering horror"}
# (Dan, 12-20: "A gibbering horror crawls out of the large gibbering horror's corpse!" — large → two gibbering horrors
#  → two small ones each. Killing the big ones first had 15 in the room instead of 5)
CRAWL_RE = re.compile(r"^an? [a-z][a-z' -]*? (?:crawls|climbs|bursts|springs|slithers) out of the ([a-z][a-z' -]*?)'s "
                      r"(?:corpse|body|remains)\b", re.I)


def _path(cfg) -> str:
    return os.path.join(config.shared_board_dir(getattr(cfg, "board", "") or config.DEFAULT_BOARD), "splitters.json")


_cache = {}


def learned(cfg) -> set:
    p = _path(cfg)
    try:
        mt = os.path.getmtime(p)
    except OSError:
        return set(KNOWN)
    c = _cache.get(p)
    if c and c[0] == mt:
        return c[1]
    try:
        with open(p, encoding="utf-8") as f:
            names = set(str(x) for x in json.load(f).get("splitters") or [])
    except (OSError, ValueError, AttributeError, TypeError):    # (wrong-shaped file: bug hunt 12-20)
        names = set()
    out = names | KNOWN
    _cache[p] = (mt, out)
    return out


def is_splitter(cfg, name: str) -> bool:
    return family(name or "") in learned(cfg)


def note(cfg, line: str, room_names) -> str:
    """A split line: the monster in the room it was (by its last word: 'the waist' → 'severed waist'), learned.
    Returns the family learned, or ""."""
    m = SPLIT_RE.match((line or "").strip())
    mc = None if m else CRAWL_RE.match((line or "").strip())
    if not m and not mc:
        return ""
    if mc:
        fams = [family(mc.group(1).strip().lower())]   # (the parent's dead: it isn't in the room any more)
    else:
        word = m.group(1).strip().lower().split()[-1]
        fams = [family(n) for n in (room_names or []) if (n or "").lower().split()[-1:] == [word]]
    if not fams:
        return ""
    fam = fams[0]
    have = learned(cfg)
    if fam in have:
        return ""
    p = _path(cfg)
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        try:
            with open(p, encoding="utf-8") as f:
                cur = set(str(x) for x in json.load(f).get("splitters") or [])
        except (OSError, ValueError, AttributeError, TypeError):
            cur = set()
        cur.add(fam)
        tmp = f"{p}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"splitters": sorted(cur)}, f, indent=1)
        os.replace(tmp, p)
        _cache.pop(p, None)
    except OSError:
        return ""
    return fam
