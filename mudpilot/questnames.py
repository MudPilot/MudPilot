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

# MME's own ability names for quest flags, made readable (Dan 12-24: "ice sorceress… the alignment quests, the spell
# quests, friendlier labels"). Any other '…Quest' name is split at its capitals.
QUEST_WORDS = {"IceSorcQuest": "Ice sorceress quest", "DarkDruidQuest": "Dark druid quest",
               "BloodChampQuest": "Blood champion quest", "SheDragonQuest": "She-dragon quest",
               "WereratQuest": "Wererat quest", "Volums Quest": "Volum's quest", "Mandos Quest": "Mandos quest",
               "DreadWraith": "Dread wraith quest", "GrizzledRanger": "Grizzled ranger quest",
               "AmazonHuntress": "Amazon huntress quest", "EtherealWatcher": "Ethereal watcher quest",
               "NagaQuest": "Naga quest"}
NOT_QUESTS = {"GoodCheck", "NeutralCheck", "Rune", "Witchy Badges"}
# low-numbered abilities are character stats: a 'quest' on one is a reward step (Chancellor Annora raising your AC,
# max mana or spellcasting at the end of the alignment quests)
STAT_WORDS = {"AC": "AC", "MaxDamage": "Max damage", "Accuracy": "Accuracy", "Stealth": "Stealth", "Smash": "Smash",
              "Dodge": "Dodge", "Strength": "Strength", "Crits": "Crits", "MaxMana": "Max mana",
              "Spellcasting": "Spellcasting", "MaxHP": "Max HP", "Encum%": "Carry weight", "BsMinDmg":
              "Backstab damage (min)", "BsMaxDmg": "Backstab damage (max)", "ManaRgn": "Mana regen",
              "Meditate": "Meditate", "HPRegen": "HP regen", "Perception": "Perception", "Tracking": "Tracking",
              "Picklocks": "Picklocks", "Traps": "Traps", "M.R.": "Magic resist", "Intellect": "Intellect",
              "Wisdom": "Wisdom", "Agility": "Agility", "Health": "Health", "Charm": "Charm"}


def _abil_name(ab) -> str:
    try:
        from .gearcalc import ABIL_NAMES
        return ABIL_NAMES.get(int(ab), "") or ""
    except Exception:
        return ""


def _quest_word(an: str) -> str:
    if an in QUEST_WORDS:
        return QUEST_WORDS[an]
    if an in NOT_QUESTS or not re.search(r"quest$", an, re.I):
        return ""
    words = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", re.sub(r"\s*quest$", "", an, flags=re.I)).strip()
    return (words[:1].upper() + words[1:].lower() + " quest") if words else ""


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
    mme = _abil_name(ab)
    if not name and mme:
        qw = _quest_word(mme)
        stat = STAT_WORDS.get(mme)
        if qw and (mme in QUEST_WORDS or not rnames):
            name = qw
        elif stat:
            whos = {TALK_RE.match(s_.get("how") or "").group(1) for s_ in steps if TALK_RE.match(s_.get("how") or "")}
            who = next(iter(sorted(whos)), "")
            if whos & set(ALIGN_NPCS):
                # (Dan 12-24: Annora for good, the Grey Lord for neutral, Balthazar for evil — the reward each class
                #  gets at the end of an alignment quest part)
                name = f"{stat} reward (alignment quests)"
            else:
                name = f"{stat} reward" + (f" from {who}" if who else "")
            if rnames:
                name += f" ({rnames[-1]})"
        if name and classes and len(classes) <= 4:
            name += f" — {_class_names(world, classes)}"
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
    from_mme = bool(mme) and (name.startswith(_quest_word(mme) or "\0") or name.startswith(STAT_WORDS.get(mme, "\0")))
    if an and ((an == mme and from_mme) or an.lower() in name.replace(" ", "").lower()):
        an = ""                                       # (the same MME name, already said in words)
    if an and an.lower() not in name.lower() and not an.lower().startswith("quest flag"):
        return f"{name} ({an}, flag {ab})"
    return f"{name} (flag {ab})"


ALIGN_QUEST = {"Good quest": "good", "Neutral quest": "neutral", "Evil quest": "evil"}
ALIGN_NPCS = ("Chancellor Annora", "The Grey Lord", "Balthazar")


def parts(world, ab) -> list:
    """The good / neutral / evil quest in its parts (Dan 12-24: "level 10 restricted is the first quest, 20 the 2nd,
    30 the 3rd, 40 the 4th, 50 the 5th"): [(level, first flag value of that part)], from the steps MME gates on a
    level. [] for any other quest."""
    k = KNOWN.get(int(ab))
    if not k or k[0] not in ALIGN_QUEST:
        return []
    starts = {}
    for s_ in (getattr(world, "quest_steps", {}) or {}).get(int(ab)) or []:
        lv = int((s_.get("req") or {}).get("level") or 0)
        if lv and not s_.get("add"):
            v = int(s_.get("value") or 0)
            starts[lv] = min(starts.get(lv, v), v)
    if not starts:
        return []
    out, first = [], min(starts)
    out.append((first, 1))
    for lv in sorted(starts):
        if lv != first:
            out.append((lv, starts[lv]))
    return out


def part_of(world, ab, value) -> str:
    """'Part 2 (level 20)' for a step that moves the flag to `value`, '' outside the alignment quests."""
    ps = parts(world, ab)
    if not ps:
        return ""
    got = None
    for i, (lv, frm) in enumerate(ps):
        if int(value) >= frm:
            got = (i + 1, lv)
    return f"Part {max(1, got[1] // 10)} (level {got[1]}+)" if got else ""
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


def fits_party(world, req) -> bool:
    """A quest step's class / race lock lets you or someone in your party do it (Dan 12-25: "a character that's already
    quested should be able to lead a smaller character through a quest" — a step for the small one's class or race
    is still on the list when the leader isn't that class or race). Unknown class/race: it fits."""
    c = getattr(world, "char", None) or {}
    for key, mine, party in (("classes", c.get("class"), c.get("party_classes")),
                             ("races", c.get("race"), c.get("party_races"))):
        allowed = (req or {}).get(key)
        if not allowed:
            continue
        whos = [mine] + list(party or [])
        if any(x in allowed for x in whos if x is not None):
            continue                                  # you, or someone in the party, may do it
        if all(x is not None for x in whos):
            return False                              # nobody here is that class / race
    return True


def party_alignments(world) -> list:
    """Your alignment and the party's, as the map knows them (Game Data → Players / 'who')."""
    c = getattr(world, "char", None) or {}
    return [a for a in [c.get("align")] + list(c.get("party_aligns") or []) if a]


def align_warning(world, ab, alignment: str) -> str:
    """'too good for the neutral quest — get back to neutral first' when your alignment won't let its steps work
    (Dan 12-25: "a warning message, too good to complete … on the neutral quest if he's good, on the evil quest if
    he's neutral"); '' when it fits, it's not an alignment quest, or the alignment isn't known."""
    me = side(alignment)
    k = KNOWN.get(int(ab))
    if not me or not k or k[0] not in ALIGN_QUEST or for_alignment(world, ab, alignment):
        return ""
    want = ALIGN_QUEST[k[0]]
    if want == "neutral":
        why = f"too {me} for the neutral quest"
    else:
        why = f"not {want} enough for the {want} quest"
    return f"⚠ {why} (you're {alignment}) — get back to {want} first; its steps won't work till then"
