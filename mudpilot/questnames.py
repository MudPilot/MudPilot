"""Quest names for the Quest guide and the tracker panel (Dan, 12-24: "show the names of the quest rather than the
questflag — Sunstone quest, flag 134"). A few well-known ones by name, checked against the flag's own steps so another
board's flag 134 isn't mislabelled; the rest named from MME's own data: the reward item, else who you talk to, else the
room command. The game's own ability name (abil) is kept alongside when it has one."""
from __future__ import annotations

import re

# flag → (name, test on the steps' text — lower-case 'how' lines and reward item names)
KNOWN = {
    126: ("Good quest", lambda t: "wounded messenger" in t),
    127: ("Neutral quest", lambda t: "jorah" in t),
    128: ("Evil quest", lambda t: "annora" in t and "small black mushrooms" in t),
    133: ("Feather quest (phoenix feather)", lambda t: "phoenix feather" in t),
    134: ("Sunstone wristband quest", lambda t: "sunstone wristband" in t),
    186: ("Master assassin (perfect stealth)", lambda t: "master assassin" in t),
    50: ("Witchunter quest (Magebane sword)", lambda t: "witchunter" in t),
}
TALK_RE = re.compile(r"^talk to (.+?) about ", re.I)


def _class_names(world, classes) -> str:
    names = []
    for c in sorted(classes):
        nm = ""
        try:
            nm = (getattr(world, "classes", {}) or {}).get(c, {}).get("Name") or ""
        except Exception:
            nm = ""
        names.append(nm or f"class {c}")
    return ", ".join(names)


def title(world, ab, abil_name: str = "") -> str:
    """'Sunstone wristband quest (flag 134)'."""
    ab = int(ab)
    steps = (getattr(world, "quest_steps", {}) or {}).get(ab) or []
    rewards, classes = [], set()
    for s_ in steps:
        q = s_.get("req") or {}
        rewards += list(q.get("give_items") or [])
        classes |= set(q.get("classes") or [])
    rnames = [world.item_name(i) for i in dict.fromkeys(rewards)]
    text = " ".join([(s_.get("how") or "").lower() for s_ in steps] + [(n or "").lower() for n in rnames])
    name = ""
    k = KNOWN.get(ab)
    if k and k[1](text):
        name = k[0]
    if not name:
        final = [s_ for s_ in steps if not s_.get("add")]
        top = max((s_.get("value") or 0 for s_ in final), default=0)
        last_rewards = [i for s_ in final if (s_.get("value") or 0) == top
                        for i in ((s_.get("req") or {}).get("give_items") or [])]
        pick = (last_rewards or rewards)
        if pick:
            name = f"{world.item_name(pick[-1])} quest"
        else:
            m = next((TALK_RE.match(s_.get("how") or "") for s_ in steps if TALK_RE.match(s_.get("how") or "")), None)
            if m:
                who = m.group(1)
                name = f"{who[0].upper() + who[1:]}'s quest"
            elif steps:
                how = steps[0].get("how") or ""
                wh = steps[0].get("where") or []
                r = world.room(tuple(wh[0])) if wh else None
                name = how.strip("'") + (f" ({r.name})" if r else "")
        if name and classes and len(classes) <= 4:
            name += f" — {_class_names(world, classes)}"
    name = name or "quest"
    name = name[0].upper() + name[1:]
    an = (abil_name or "").strip()
    if an and an.lower() not in name.lower() and not an.lower().startswith("quest flag"):
        return f"{name} ({an}, flag {ab})"
    return f"{name} (flag {ab})"


ALIGN_QUEST = {"Good quest": "good", "Neutral quest": "neutral", "Evil quest": "evil"}
GOOD = {"saint", "good", "lawful"}
EVIL = {"seedy", "outlaw", "criminal", "villain", "fiend", "evil"}


def side(alignment: str) -> str:
    a = (alignment or "").strip().lower()
    if not a:
        return ""
    return "good" if a in GOOD else "evil" if a in EVIL else "neutral"


def for_alignment(world, ab, alignment: str) -> bool:
    """The good / neutral / evil quest shows for your own side only ('who' says which); not known yet: all show."""
    me = side(alignment)
    if not me:
        return True
    k = KNOWN.get(int(ab))
    if not k or k[0] not in ALIGN_QUEST:
        return True
    want = ALIGN_QUEST[k[0]]
    steps = (getattr(world, "quest_steps", {}) or {}).get(int(ab)) or []
    text = " ".join((s_.get("how") or "").lower() for s_ in steps)
    if not k[1](text + " " + " ".join((world.item_name(i) or "").lower() for s_ in steps
                                      for i in ((s_.get("req") or {}).get("give_items") or []))):
        return True                                   # another board's flag: not ours to judge
    return want == me
