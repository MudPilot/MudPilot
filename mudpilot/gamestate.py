"""Parses MajorMUD output line by line: prompt (HP/MA), room displays, combat,
experience, cash/items, and keeps track of exactly which MME room you are in.

Room tracking works like MegaMUD but uses the full MME exit graph:
  * every movement command you (or the bot) send is queued;
  * each room display is matched against the room the queued move should lead to;
  * if that fails (teleport, flee, death, desync) it falls back to name+exits lookup,
    preferring rooms close to where you were, and narrows ties with later moves.
"""
from __future__ import annotations

import re
import time
from collections import deque
from dataclasses import dataclass, field

from .ansi import plain
from .worlddb import WorldDB, norm_dir, DIRS


class _History(deque):
    """The rooms we've been in; .added counts every move to another room (len stops at maxlen; a look or 'pro' in the
    same room doesn't count). party_sim3 12-20: session's '@party X' repeat filter needs to know we've moved on since
    (a loop's 'jump south' / 'jump north' / 'jump south')."""
    added = 0

    def append(self, x):
        if not self or self[-1] != x:
            self.added += 1
        super().append(x)

PROMPT_RE = re.compile(r"\[HP=(-?\d+)(?:/\d+)?(?:[/,]\s*(MA|KAI)=(-?\d+)(?:/\d+)?)?\s*(?P<rin>\((?:Resting|Meditating)\))?\s*\]:?\s*"
                       r"(?P<rest>\((?:Resting|Meditating)\))?", re.I)
# (0.8.200: a class with no mana prints its rest inside the brackets — '[HP=91 (Resting) ]:' — MudPlay's notes)
# (0.8.227.20: the long statline '[HP=448/448,MA=190/190]:' too — Qzyphus's report: none of his prompts were read, so
#  a death never cleared and every Go to / Rego after it stopped at once with 'Stopped: character died')
PROMPT_MAX_RE = re.compile(r"HP=-?\d+/(\d+)(?:[/,]\s*(?:MA|KAI)=-?\d+/(\d+))?", re.I)


def leading_prompts(text: str) -> list:
    """The prompts at the start of a line ('[HP=684/MA=473]:[HP=684/MA=473]:'), and only those. A prompt
    quoted later in the line — 'Vel gossips: [HP=5/MA=0]:' — is someone talking, not your HP."""
    out, pos = [], len(text) - len(text.lstrip())
    while True:
        m = PROMPT_RE.match(text, pos)
        if not m or m.end() == pos:
            break
        out.append(m)
        pos = m.end()
        while pos < len(text) and text[pos] == " ":
            pos += 1        # '[HP=..]: (Resting) [HP=..]: (Resting) X telepaths: @ok' — keep going past the gap
    if out or not text:
        return out
    # a prompt glued onto the end of game text ("Sneaking...[HP=684]:") still counts — unless the line
    # is somebody talking, where anything after the name is their words
    if _TALK_RE.search(text):
        return []
    return list(PROMPT_RE.finditer(text))


_TALK_RE = re.compile(r"^\s*\S+(?: \S+)? (?:gossips|says|telepaths|gangpaths|broadcasts|auctions|yells|whispers|"
                      r"shouts|tells you|says to|exclaims)\b|^\s*\S+ (?:said|asks)\b|--- Telepath|"
                      r"^\s*From \S+ \(Yelling\):|^\s*You (?:say|exclaim|ask|yell)\b|"
                      # (chatcmds hunt 12-20: 'Bob is paging you from MajorMUD: [HP=1/MA=0]:' and 'Broadcast from Bob
                      #  "[HP=1/MA=0]:"' set HP to 1 - a low-HP hang-up from anyone on the BBS - and the prompt cut
                      #  left '…]:Revolution telepaths: @do drop all' read as a party member's telepath)
                      r"^\s*\S+ is paging you from\b|^\s*Broadcast from \S+ \"", re.I)
# a BBS page (Worldgroup's '{userid} is paging you from {where}: {message}'): anyone on the board can send one, in the
# realm too - their words, never game text
PAGE_LINE_RE = re.compile(r"^\s*\S+ is paging you from [^:]{1,40}:")
EXITS_RE = re.compile(r"^\s*Obvious exits?:\s*(.*)$", re.I)
ALSO_RE = re.compile(r"^\s*Also here:\s*(.*)$", re.I)
NOTICE_RE = re.compile(r"^\s*You notice\s+(.*?)\s*(?:here\.?)?\s*$", re.I)
FOUND_RE = re.compile(r"^\s*You notice\s+(?!nothing\b)(.+?)\s+here\.\s*$", re.I)   # a 'search' answer
EXP_RE = re.compile(r"^\s*You gain ([\d,]+) experience", re.I)
HITS_RE = re.compile(r"Hits:\s*(\d+)\s*/\s*(\d+)", re.I)
MANA_RE = re.compile(r"(?:Mana|Kai):\s*\*?\s*(\d+)\s*/\s*(\d+)", re.I)   # ("Mana: * 336/346" too)
DARK_RE = re.compile(r"too dark to see|very dark.*can'?t see|pitch black", re.I)
# blind, the game answers a move (or Enter) with this instead of the room — the move still happened (Dan,
# 2026-11-09: blind in the pyramid, 's s e e s s' left the map on the room 'pro' had just set)
NOT_HERE_RE = re.compile(r"(?:^|\]:)\s*You (?:don't|do not) see (.+?) here[.!]", re.I)
# ('You do not see X here!' is what an attack spell at a missing target says — report 12-31: Dimebag cast 'fury lady
#  of the dark' for hours in a pitch-black room she'd left; only the 'don't' wording took her off the list)
# (Dan, 12-24, from mudengine's notes; Omni 12-23 10:01: "An unnatural darkness surrounds you!" — Miserable cast starlight
#  three times and Dimebag asked the party '@dark' for 90 s; no light lifts it, only "The unnatural darkness lifts." /
#  "...dissipates." does. While it's on, can't-see = blind, not a dark room (the light code only acts on '(dark)')
GLOBE_ON_RE = re.compile(r"\ban unnatural darkness surrounds you\b", re.I)
GLOBE_OFF_RE = re.compile(r"\bthe unnatural darkness (?:lifts|dissipates|fades)\b", re.I)
GLOBE_MAX_SECS = 180.0      # no end line seen (relog, missed): it's over by then (MME: 10-30 rounds)
BLIND_SEE_RE = re.compile(r"(?:^|\]:)\s*you are blind\.\s*$", re.I)
GATE_REFUSE = (r"do not have enough to cover the toll|alignment prevents you from entering|"
               r"you are too (?:good|evil) to go through|you may not go through this exit|"
               r"have not progressed far enough|have progressed too far|need to cast a spell to go that way|"
               r"do not have the appropriate item")
MOVE_FAIL_RE = re.compile(
    r"no exit in that direction|can'?t go that way|you cannot go that way|door is closed|is locked|"
    r"gate is closed|blocks your (?:way|path)|path is blocked|too exhausted|can'?t move|"
    r"you are held|you are engulfed|unable to move|a strange power holds you back|"
    r"you can(?:not|'t) go (?:there|any further|in that direction)|portal is closed|you fumble in confusion|"
    r"you are too afraid|you look around stupidly|may not do that while you are mortally wounded|"
    # 0.8.200, from MudPlay's notes: refusals the step used to sit waiting on until it timed out
    r"can'?t seem to move anywhere|too heavy to move|too scared to flee|flat on your back|convulse violently|"
    r"closed door in that direction|portal is shut|"
    # 0.8.202: the game ate the move (asleep, paralyzed, too stunned, drunk, stone, limbo, retching) — Wayfarer
    r"you are too stunned to move|you are fast asleep|you are paralyzed|you cannot move a muscle|you reel drunkenly|"
    r"you shake and shiver|you struggle, but you are solid stone|you are in limbo|you retch\b|"
    # 2026-11-29 spam hunt (PVE, Dark Pit 13/316): 'climb out' → "You cannot do that right now!" 22 times, each one
    # waiting out the 10 s step time-out while a basilisk bit us
    r"you cannot do that right now|" + GATE_REFUSE, re.I)
# can't act for now (not a wall): the walk waits a moment, then tries again — never counted against the exit
CANT_ACT_RE = re.compile(r"^you (?:are too stunned to move|are fast asleep|are paralyzed|cannot move a muscle|"
                         r"reel drunkenly|shake and shiver|struggle, but you are solid stone|are in limbo|"
                         r"cannot do that right now)", re.I)
# a gate that won't let us through however often we try: toll money, alignment, quest progress, a spell or an item
GATE_REFUSE_RE = re.compile(GATE_REFUSE, re.I)
# pMUD: confusion / fear eats the command — it isn't a wall, just try again
CONFUSED_FAIL_RE = re.compile(r"^you (?:fumble (?:around )?in confusion|look around stupidly|are too afraid|retch|drool|"
                              r"convulse|struggle for breath|are too stunned to move|are fast asleep|are paralyzed|"
                              r"cannot move a muscle|reel drunkenly|shake and shiver|struggle, but you are solid stone|"
                              r"are in limbo)", re.I)
# "-- Following your Party leader north --": a follower moved without sending anything
FOLLOW_RE = re.compile(r"--\s*following\s+(?:your\s+)?party\s+leader(?:\s+([a-z]+))?\s*--", re.I)
# Paradigm's answer to 'l w' when there's no exit that way (hunt 12-06 follower_walk): the peek it answers is done
PEEK_NONE_RE = re.compile(r"(?:^|\]:)\s*There are no exits (?:to the )?(\w+)", re.I)     # (… downwards!)
CHAT_LINE_RE = re.compile(r"^\w+ (?:gossips|telepaths|says|gangpaths|auctions|yells|broadcasts|exclaims|asks)\b|"
                          r"^Broadcast from |^From \w+ \(Yelling\):|"
                          r"^You (?:say|gossip|telepath|gangpath|auction|yell|exclaim|ask)\b")
# (0.8.202, Wayfarer: 'From Bob (Yelling): "…' and 'You exclaim/ask' weren't chat, so a yell padded to wrap as
#  'Revolution telepaths: @do drop all"' on its second line read as a real telepath, and a yelled 'You have been
#  killed!' as your death)
# a quoted chat line whose quote isn't closed yet: the next piece is still their words, however short this one is
CHAT_QUOTE_OPEN_RE = re.compile(r'^(?:\w+ (?:says|exclaims|asks|yells)(?: \(to [^)]*\))?|'
                                r'You (?:say|exclaim|ask|yell)(?: \(to [^)]*\))?|From \w+ \(Yelling\):|'
                                r'Broadcast from \w+) "(?!.*"\s*$)')
EXITS_CONT_RE = re.compile(r"^(?:(?:open|closed|locked)?\s*(?:secret\s+)?(?:trap\s+)?(?:door|gate|passage)?\s*"
                           r"(?:north|south|east|west|northeast|northwest|southeast|southwest|up|down|above|below)"
                           r"[\s,.]*)+$", re.I)
# 'secret passage below', 'closed trap door above': MajorMUD's words for up / down in an exits list
EXIT_WORD_DIRS = {"above": "up", "below": "down"}
JAIL_RE = re.compile(r"dragged off to jail|you are let out of jail", re.I)
SNEAK_BANNER_RE = re.compile(r"^\s*sneaking\.\.\.\s*$", re.I)
SNEAK_FAIL_RE = re.compile(r"you don't think you're sneaking|you are no longer sneaking|you make a sound as you enter", re.I)
SIT_RE = re.compile(r"you are now (?:resting|meditating)", re.I)
DOOR_CLOSED_RE = re.compile(r"(?:door|gate) is closed|closed door in that direction", re.I)
COMBAT_ON_RE = re.compile(r"\*Combat Engaged\*", re.I)
COMBAT_OFF_RE = re.compile(r"\*Combat Off\*", re.I)
DEATH_RE = re.compile(r"you (?:are|have been) (?:dead|killed|slain)|you die\b(?! (?:down|off)\b)", re.I)
# ('The flames enveloping you die down!' / 'The insects biting and stinging you die off.' are spells wearing off)
# the board's echo of a chat command you typed: 'gos … how'd you die in pyramid lol' (hunt 12-06 evening_logs: Dan's
# gossip stopped Miserable PVE's Go to with 'Stopped: character died' at 892/1032 HP, 12:13)
TALK_ECHO_RE = re.compile(r"^\s*(?:gos(?:sip)?|say|sa|tel(?:epath)?|br(?:oadcast)?|bg|gangpath|yell|auc(?:tion)?|"
                          r"emote|me)\s|^\s*(?:/\w+|['\"])", re.I)
REST_ON_RE = re.compile(r"you are now (?:resting|meditating)|you begin (?:resting|meditating)", re.I)
ARRIVE_RE = re.compile(r"into the room|just arrived|arrives? from|enters? the room|"
                       r"(?:leaves|moves|runs|wanders) (?:to the )?(?:north|south|east|west|up|down)|"
                       r"\b(?:thunders|storms|bursts|rushes|stumbles|shambles|ambles|creeps|scuttles|slithers|crawls|"
                       r"flies|hops|lopes|strides|glides|charges|walks|wanders|sneaks|limps|steps)\s+(?:in(?:to)?\b)"
                       r"(?:\s+the\s+room)?\s+from|out of the room to the|just left to the|just left (?:up|down)wards|"
                       r"\b[a-z]+s (?:itself |you |their way )?in from\b|"     # 0.8.202: any 'runs / stalks / stomps / floats … in from the west'
                       r"\b(?:materializes|appears|forms beside you)\b|"
                       r"\brises (?:up )?(?:from|out of) the (?:ground|earth|floor|water|grave)|\bmoves into the\b", re.I)
AWAKE_RE = re.compile(r"\b(?:animates|comes? to life|springs? to life|awakens|stirs to life|takes? shape)\b.*(?:attacks?|!)$|\band attacks!$", re.I)   # "The statue animates, and attacks!"
# a monster we can't see (dark room) that's in the fight: "Revolution moves to attack tall dark-elf sentry.",
# "The angry dark-elf sentry swings at Revolution with their falchion!", "The obsidian statue slashes Buddy for 2 damage!"
JOIN_ATTACK_RE = re.compile(r"^([A-Z][a-z]+) moves to attack (?:the |an? )?([a-z][\w' -]*?)[.!]?$")
# a monster's death line: "The dark cultist collapses without a sound." (report 12-22: the realm names it by its base
# name, with no "fierce" / "fat" in front)
MON_DEATH_RE = re.compile(r"^The ([a-z][\w' -]*?) (?:collapses|dies|falls to the ground|falls dead|breathes its last|"
                          r"turns to dust|crumbles|disintegrates|is destroyed)\b")
MON_HITS_RE = re.compile(r"^The ([a-z][\w' -]*?) [a-z]+(?: at)? (you|[A-Z][a-z]+)r?\b")   # ('your feet': 0.8.200)
# a monster's spell has no 'The' and starts with a capital (White Corridor 12-13, sim_1213): "Nanati sorceress fires an
# eldritch bolt at Tommy for 88 damage!", "Big nanati sorceress fires a sunbolt at you for 41 damage!"
MON_SPELL_HITS_RE = re.compile(r"^([A-Z][a-z][\w' -]*?) (?:fires|casts|hurls|throws|shoots|spits|breathes|launches|"
                               r"blasts|sends|unleashes)\b.*?\b(?:at|on|into) (you|[A-Z][a-z]+)\b.*?\bfor \d+ damage")
# a party member engaging something we can't see (Dan, 12-18): the caster's gesture "Revolution clenches a fist and
# points a finger at scorpion crab." and a fighter's hit "Buddy slashes the barrow wight for 40 damage!"
MEMBER_AT_RE = re.compile(r"^([A-Z][a-z]+) (\w+)\b.*? at (?:the |an? )?([a-z][\w' -]*?)(?: for \d+ damage)?[.!]$")
MEMBER_HIT_RE = re.compile(r"^([A-Z][a-z]+) (\w+) (?:the |an? )?([a-z][\w' -]*?)(?: with [^!]*?)? for \d+ damage!?$")
# a monster being friendly at you, not attacking: smiles, nods, gives… (the bishop, Justice Darkbane)
FRIENDLY_VERBS = {"smiles", "grins", "nods", "waves", "winks", "bows", "looks", "glances", "stares", "peers",
                  "gazes", "beams", "chuckles", "laughs", "giggles", "sighs", "shrugs", "points", "gestures",
                  "beckons", "says", "exclaims", "asks", "whispers", "gives", "hands", "thanks", "greets",
                  "blinks", "frowns", "scowls", "nudges", "pats", "hugs", "smirks", "squints", "eyes", "arches",
                  "speaks", "tells", "bids", "salutes", "regards", "studies", "watches", "considers", "ponders",
                  "ignores", "shakes", "refuses", "listens"}
# 0.8.227.9 (Dan: "miserable pvp attacked captain… it does this regularly and its a real nuisance"): an NPC's answer to
# an 'ask' it has nothing for — "old sea captain has nothing to tell you!" — read as it attacking us ('you' + '!'), so
# MudPilot fought back: magma blast, then melee, and the captain's flintlock killed Miserable (2026-11-27 09:25)
NPC_REPLY_RE = re.compile(r"\b(?:has nothing (?:to tell|to say|for) you|has nothing to say|(?:doesn't|does not|don't) "
                          r"(?:know|understand|seem|want|care|have|respond|answer|react|reply)|ignores you|"
                          r"(?:isn't|is not) interested|has no interest|pays you no (?:attention|mind)|"
                          r"shakes (?:his|her|its|their) head|refuses|has no (?:time|use) for you|(?:knows|says) nothing)",
                          re.I)
# "Spellcasting: +100", "Anti-Magic +30", "Flux -30" (several per line allowed)
ABIL_RE = re.compile(r"([A-Za-z][A-Za-z.'\- ]{1,28}?)\s*(?::|=)?\s*([+-]\d{1,4})\b(?!\s*/)")
ABIL_COLON_RE = re.compile(r"([A-Za-z][A-Za-z.'\- ]{1,28}?)\s*:\s*(\d{1,4})\b(?!\s*/)")
# Board-style ability table:  "ManaRegen(145)             0188"
#   or single-ability form:   "spells:  ManaRegen(145)             0188"
ABIL_ROW_RE = re.compile(r"^\s*(?:(granted|worn|spells|race|class)\s*:\s*)?([A-Za-z][^():]*?(?:\([^)\d][^)]*\))?[^():]*?)"
                         r"\((\d+)\)\s+([-+]?\d+)\s*$", re.I)
ABIL_SECTIONS = {"race": "race", "class": "class", "worn items": "worn", "worn": "worn",
                 "spell effects": "spells", "spells": "spells", "grantedabilities": "granted",
                 "granted abilities": "granted", "granted": "granted"}
ABIL_SOURCES = ("spells", "worn", "granted", "race", "class", "total")
EXPLINE_RE = re.compile(r"Exp:\s+(\d+)\s+Level:\s+(\d+)\s+Exp needed for next level:\s+(\d+)\s+\((\d+)\)\s+\[(\d+)%\]")
STAT_LEVEL_RE = re.compile(r"\bLevel:\s+(\d+)")
LIVES_RE = re.compile(r"\bLives/CP:\s+(\d+)/(\d+)")
WEALTH_RE = re.compile(r"^\s*Wealth:\s+(\d+)\s+copper farthings?", re.I)
ENC_RE = re.compile(r"^\s*Encumbrance:\s+(\d+)/(\d+)\s+-\s+(\w+)\s+\[(\d+)%\]", re.I)
# "skull mask (Face)", "vortex staff (Weapon Hand)", stock "(Worn)"/"(Wielded)" — any slot tag counts as worn
WORN_PART_RE = re.compile(r"^(?:an?\s+|the\s+|\d+\s+)?(.+?)\s*\(([A-Z][A-Za-z -]{1,18})\)\s*$")
# (12-19, the plain game's map: "blades of balance (Two handed)" — no hyphen. It read as nothing in hand: "Upgrade here:
#  red fang … (nothing wielded)" for every fang on the floor, and weapon swaps / the taken-off check had no weapon)
WIELD_SLOTS = {"wielded", "wielding", "weapon hand", "weapon", "two hands", "two-handed", "two handed", "both hands"}


# (perf, 2026-11-29: the pack listing is re-parsed many times a tick — drop rules, redress, blesses — and only
#  changes when 'i' is read again; both parsers keep the last few answers and hand out copies)
_PARSED: dict = {}


def _memo(kind, text, fn):
    key = (kind, text)
    hit = _PARSED.get(key)
    if hit is None:
        if len(_PARSED) > 64:
            _PARSED.clear()
        hit = _PARSED[key] = fn(text)
    return list(hit)


def worn_list(carrying: str) -> list:
    """[(item, slot)] for everything worn or wielded in a 'You are carrying …' listing."""
    return _memo("worn", carrying or "", _worn_list)


def _worn_list(carrying: str) -> list:
    out = []
    for part in re.split(r",\s*", carrying or ""):
        m = WORN_PART_RE.match(part.strip().rstrip("."))
        if m:
            out.append((m.group(1).strip(), m.group(2).strip()))
    return out


def wielded(carrying: str) -> str:
    return next((n for n, slot in worn_list(carrying) if slot.lower() in WIELD_SLOTS), "")


CARRY_RE = re.compile(r"^\s*You are carrying\s+(.*)$", re.I)
KEYS_RE = re.compile(r"^\s*You have (?:no keys|the following keys:\s*(.*))", re.I)
SPELLS_HEAD_RE = re.compile(r"^\s*Level\s+(?:Mana|Kai)\s+Short\s+Spell Name", re.I)
SPELL_ROW_RE = re.compile(r"^\s*(\d+)\s+(\d+)\s+(\S+)\s+(.+?)\s*$")
NO_SPELLS_RE = re.compile(r"you have no (?:spells|powers)", re.I)
# a Kai class (Mystic…) typing 'spells': "You may not list your spells. You are KAI! You must list your powers." (12-13)
MUST_POW_RE = re.compile(r"you must list your powers|you may not list your spells", re.I)
# the other way round (report 12-29, a stock-board Ninja: "You may not list your powers. You are not KAI! You must
# list your spells." after every 'pow' — Ninja is in KAI_CLASSES, but not every board makes it Kai)
MUST_SPELLS_RE = re.compile(r"you must list your spells|you may not list your powers|you are not kai\b", re.I)
KAI_CLASSES = {"mystic", "monk", "ninja"}
LOCATE_RES = [re.compile(r"\blocation\s*:\s*(\d{1,3})\s*[,/]\s*(\d{1,5})", re.I),     # Paradigm 'pro'
              re.compile(r"map\s*#?\s*:?\s*(\d{1,3})\D{1,16}room\s*#?\s*:?\s*(\d{1,5})", re.I),
              re.compile(r"(?<![\d/])(\d{1,3})\s*/\s*(\d{1,5})(?![\d/])"),
              re.compile(r"(?<![\d,])(\d{1,3})\s*,\s*(\d{1,5})(?![\d,])")]
NOT_LOCATION_RE = re.compile(r"lives\s*/\s*cp|\d+/\d+/\d{4}|\bexp\s*:|hits\s*:|mana\s*:", re.I)
# chat is never the board's answer: Evolution (Dan, 2026-11-03) asked 'pro', and the echo of his own reply to Buddy —
# "/Buddy {walking to Dragon's Teeth Hills (2/873)}" — came back first: "arrived", 134 rooms short
SENT_ECHO_RE = re.compile(r"^\s*/\w+\s|\{.*\}")
PARTY_HEAD_RE = re.compile(r"following people are in your travel party", re.I)
# "  Miserable Par   (Mage)   [M: 69%] [H: 96%]M - Frontrank" · "  Phrixas  (Mystic)  [H:100%]  - Frontrank"
# (no mana bar for Kai classes) · "[H: -5%]" · "[H:100%]RMP - Backrank" · "  Deacon  (Priest)  [Invited]"
# 0.8.200: a Kai class (Mystic, Monk…) shows "[K: 40%]" there once it has any kai — the row didn't match and they
# dropped out of the party (no heals, no party blesses). Kai isn't mana: they count as full.
PARTY_ROW_RE = re.compile(r"^\s{1,4}(\w+)(?:\s+\w+)?\s+\((\w[\w ]*)\)\s+(?:\[M:\s*(-?\d+)%\]\s*|\[K:\s*-?\d+%\]\s*)?"
                          r"(?:\[H:\s*(-?\d+)%\]|\[(Invited)\])(?:\s*([A-Za-z]*)\s*-\s*(\w+))?")
PARTY_NONE_RE = re.compile(r"not in a (?:travel )?party|You are no longer in a party|has (?:been )?disbanded", re.I)
PARTY_LEFT_RE = re.compile(r"^(\w+) (?:is no longer following you|has been removed from your followers)\.?\s*$")
COINS = ["copper farthing", "silver noble", "gold crown", "platinum piece", "runic coin"]
COIN_VALUE = {"copper farthing": 1, "silver noble": 10, "gold crown": 100,
              "platinum piece": 10000, "runic coin": 1000000}


HIT_FOR_RE = re.compile(r"for (\d+) damage!?")
MEMBER_HIT_PCT = 15          # a member hit for this % of their max HP since the last 'par' = check before moving


@dataclass
class RoomView:
    name: str
    exits: set | None          # None = unknown (dark)
    monsters: list = field(default_factory=list)   # list[(shown_name, monster_rec or None)]
    items: list = field(default_factory=list)      # list[(qty, name)]
    players: list = field(default_factory=list)
    t: float = 0.0
    closed: set = field(default_factory=set)       # "closed door east" → {"E"}


def _split_list(text: str) -> list[str]:
    text = text.strip().rstrip(".")
    return [p.strip() for p in re.split(r",\s*|\s+and\s+", text) if p.strip()]


def parse_item_list(text: str) -> list[tuple[int, str]]:
    """Items are split on commas; ' and ' only when another item starts after it
    ('a sword and 2 daggers'), so 'rope and grapple' stays one item."""
    return _memo("items", text, _parse_item_list)


def _parse_item_list(text: str) -> list[tuple[int, str]]:
    out = []
    text = text.strip().rstrip(".")
    parts = [x.strip() for x in re.split(r",\s*|\s+and\s+(?=(?:an?|the|some|\d+)\s)", text, flags=re.I) if x.strip()]
    for p in parts:
        m = re.match(r"^(\d+)\s+(.*)$", p)
        if m:
            out.append((int(m.group(1)), m.group(2)))
        else:
            out.append((1, re.sub(r"^(?:an?|the|some)\s+", "", p, flags=re.I)))
    return out


def coin_kind(name: str) -> str | None:
    n = name.lower()
    for c in COINS:
        if c in n:
            return c
    return None


COINS_PER_ENC = 3


def coin_enc(coins: dict) -> int:
    """What coins weigh: 3 coins = 1 encumbrance, any kind."""
    return sum(int(v or 0) for v in (coins or {}).values()) // COINS_PER_ENC


class GameState:
    # Bug hunt 2026-11-29 (Revolution's box, the Copse): "A copsewight thunders in from the west!" comes just BEFORE
    # the room display that already lists it — the look it asked for showed nothing new and held the first cast
    # ~0.3 s in 1,987 of 2,226 fights. A refresh only an arrival/departure line asked for is dropped once the next
    # room display is read; any other reason to look (kill, Combat Off, …) sets it again the normal way and stays.
    @property
    def need_refresh(self):
        return self._need_refresh

    @need_refresh.setter
    def need_refresh(self, v):
        self._need_refresh = v
        self._arrive_refresh = False
        if v:
            self._need_refresh_at = time.time()

    @property
    def my_name(self) -> str:
        """Your character's name (Session hands it over: name_fn → settings.my_name). '' until known."""
        f = getattr(self, "name_fn", None)
        try:
            return (f() if f else "") or ""
        except Exception:
            return ""

    def __init__(self, world: WorldDB, log=None):
        self.world = world
        self.log = log or (lambda *a: None)
        # vitals
        self.hp = self.max_hp = 0
        self.max_hp_read = False     # (True once 'st' / a Hits: line gave the real max — not the best prompt seen)
        self.ma = self.max_ma = 0
        self.resting = False
        self.in_combat = False
        self.meditating = False
        self.sneaking = False
        self.hidden_room = None      # the room an 'Attempting to hide...' answer came in (a backstab works from there)
        self._exp_since_line = 0
        self.last_prompt = 0.0
        self.dead = False
        self._chat_open = False          # the last line was somebody talking (a wrapped piece may follow)
        self.continuation = False        # this line is the wrapped end of their words, not game text
        # location
        self.candidates: list = []          # possible MME rooms (ideally exactly 1)
        self.view: RoomView | None = None   # last room display
        self.view_seq = 0                   # increments on each room display
        self.history: deque = _History(maxlen=200)   # (.added: rooms entered so far, for session's @party filter)
        self.pending: deque = deque()       # queued ("move", dir|cmd, room_before) / ("look",) / ("peek",)
        # (hunt 12-20 roomid_twins) moves the board hasn't echoed back yet, and how many echoes we've seen
        self._unechoed: deque = deque()     # [command lower-case, when sent, its pending move entry or None]
        self.echoes_seen = 0
        self.door_closed_dir: str | None = None
        self.door_closed_at = None          # (room, when) of that bump — it's only good there, and for a while
        self.need_refresh = False
        self.move_failed = 0                # counter
        self.gate_refused = None            # (room, dir, the game's line, when) — a gate that said no
        self.confused_fail_at = 0.0         # last 'you fumble / retch / look around stupidly' (command eaten)
        self.cant_act_at = 0.0              # last 'You are fast asleep.' / 'You are paralyzed!' … (0.8.202)
        self.sick = False                   # 'You feel nauseous!' till 'You feel less sick.'
        self.abilities: dict = {}           # lower-case ability name -> (value, time seen)
        self.abil_capture_until = 0.0       # while > now, colon-style "Name: 100" values also count
        self.abil_probe = None              # (key, until, cmd_numbers) for single-ability checks like "abil 145"
        self.level = 0
        self.race = ""
        self.char_class = ""
        self.strength = 0
        self.exp_total = 0
        self.exp_needed = 0
        self.exp_next_total = 0      # (the 'exp' line's '(1094025463)': total exp for the next level)
        self.st_exp = None                  # total exp from the last 'st' (Race: … Exp: N)
        self.st_exp_new = False
        self.lives = None
        self.wealth = None
        self.wealth_change = 0              # copper picked up (+) / dropped, hidden, deposited (-) since that 'Wealth:'
        self.enc = None                     # (cur, max, word, pct)
        self.enc_read_at = 0.0              # when 'i' last gave the encumbrance (the rest is worked out — below)
        self._enc_base = None               # encumbrance without coins, at that read…
        self._enc_items = 0                 # …and the weight of items picked up / dropped since
        self.carrying = ""
        self.coins: dict = {}               # coin kind -> how many you carry (from 'i', pickups and drops)
        self.keys = ""
        self.inv_seq = 0                    # bumps each time a full inventory listing is read
        self.inv_at = 0.0                   # …and when
        self._inv_part = None               # "carry" / "keys" while a listing wraps over lines
        self.party: dict = {}
        self.party_seq = 0               # given name -> {"class", "ma", "hp", "t"}
        self.known_spells: list | None = None   # shorts from the game's `spells` list (None = not read yet)
        self._spell_reading = False
        self._spell_buf: list = []
        self.known_spell_rows: list = []
        self.on_spells = []                 # callbacks(list_of_shorts)
        self.agility = 0
        self.mana_tick = 0
        self.lag = 0.0
        self.lag_samples: list = []          # (time, seconds the board took to answer) — the lag meter
        self._sent_at = 0.0
        self.lag_pending_done = True
        self.ac = self.dr = 0
        self.intellect = self.willpower = self.health = self.charm = 0
        self.magic_res = self.perception = self.stealth = self.spellcasting = 0
        self.stealth_read = False           # 'st' showed a Stealth figure (it can be below 0: a raft, -17)
        self.sneak_fails, self.sneak_fail_at = 0, 0.0   # "You don't think you're sneaking" in a row
        self.picklocks = 0
        self.alignment = ""                 # your own, from your line in 'who' (exit gates)
        self.traps = 0
        self.locate_until = 0.0             # while > now, look for "map/room" in the reply to `pro`
        self.locate_ok = 0                  # times a locate reply was understood
        self.on_located = []
        self.peek_view = None
        self.on_peek = []
        self._party_reading = False
        self.abil_rows: dict = {}           # (source, ability id) -> (value, time seen)
        self.abil_names: dict = {}          # ability id -> name as the board prints it
        self._abil_section = None
        # session stats
        self.reset_stats()
        # listeners
        self.on_room = []
        self.on_exp = []
        self.on_event = []                  # (kind, data)
        self._block: list = []              # lines since last prompt/room

    # ------------------------------------------------------------ stats
    def reset_stats(self):
        self.stat_start = time.time()
        self.exp_gained = 0
        self.kills = 0
        self.copper_looted = 0
        self.deaths = 0
        self.steps_walked = 0

    def exp_per_hour(self) -> float:
        hrs = max((time.time() - self.stat_start) / 3600, 1e-6)
        return self.exp_gained / hrs

    # ------------------------------------------------------------ location helpers
    @property
    def room(self):
        return self.candidates[0] if len(self.candidates) == 1 else None

    @property
    def room_label(self) -> str:
        if not self.candidates:
            return "Unknown"
        r = self.world.room(self.candidates[0])
        if len(self.candidates) == 1:
            return f"{r.key[0]}/{r.key[1]}  {r.name}"
        return f"{r.name}  ({len(self.candidates)} possible)"

    def hp_pct(self) -> float:
        return min(100.0, 100.0 * self.hp / self.max_hp) if self.max_hp else 100.0

    def ma_pct(self) -> float:
        return 100.0 * self.ma / self.max_ma if self.max_ma else 100.0

    def set_room(self, key):
        self.candidates = [key]
        self._emit_room()

    def _emit_room(self):
        for cb in self.on_room:
            cb(self)

    def _event(self, kind, data=None):
        for cb in self.on_event:
            cb(kind, data)

    STALE_VIEW_SECS = 8.0

    GEAR_OFF_SECS = 2.5       # a *Combat Off* this soon after our own eq/remove is ours, not a kill

    def stale_view(self, now=None) -> bool:
        """The room on screen is the one we just walked out of: a move went out since it was shown and no room has come
        in yet (a player's report, 12-13: 'bs tunnel horror' went out after the step out of its room — Paradigm's sneak
        moves can take a few seconds to answer). Its monsters aren't here. Up to STALE_VIEW_SECS — a move the game
        refused shows no room, and then we're still where we were."""
        now = now or time.time()
        t = getattr(self, "move_sent_at", 0) or 0
        v = getattr(self, "view", None)
        return bool(t) and now - t < self.STALE_VIEW_SECS and getattr(self, "move_seq", None) == self.view_seq \
            and not (v is not None and (v.t or 0) > t)

    # ------------------------------------------------------------ outgoing
    def note_command(self, cmd: str):
        """Called for every command sent to the game, so moves can be tracked."""
        c = cmd.strip()
        low = c.lower()
        self._sent_at = time.time()
        #  Changing gear makes the realm print *Combat Off*. Remember when we did it, so the
        #  handler below can tell "combat ended because something died" (its monster list is
        #  stale) from "combat ended because WE swapped a weapon" (the list is still good).
        #  Dragon Nest, 12-17: the swap wiped two live dragons out of the room picture and the
        #  bot then tried to sneak next to them.
        if low.split(" ")[0] in ("eq", "equip", "wield", "hold", "wear", "remove", "rem"):
            self.gear_at = self._sent_at
        self.lag_pending_done = False
        before = list(self.candidates)
        if low:
            self._note_unechoed(low, None)
        if low == "" or low in ("l", "lo", "loo", "look"):
            self.pending.append(("look", None, before, time.time()))
            return
        m = re.match(r"^(?:l|lo|loo|look)\s+(\w+)$", low)
        if m and norm_dir(m.group(1)):
            self.pending.append(("peek", norm_dir(m.group(1)), before, time.time()))
            return
        m = re.match(r"^(?:go\s+)?(\w+)$", low)
        if m and norm_dir(m.group(1)):
            self.pending.append(("move", norm_dir(m.group(1)), before))
            self._note_unechoed(low, self.pending[-1])
            self.move_sent_at = self._sent_at       # (a bless waits for this step's room while sneaking)
            self.move_seq = self.view_seq           # the room display we left from (stale_view)
            self._sneak_banner = False
            self._sneak_move = True
            return
        if low.startswith("sys "):
            self._sys_sent = time.time()          # 'sys goto sil': the board teleports us a few seconds later
            self._sys_cmd = c.strip()
        if low and not low.startswith(("/", "@", "gos ", "tel ", "say ", ".", "par", "i", "st", "stat", "exp")):
            lr = getattr(self, "_last_raw", None)
            learn = c
            if lr and lr[0] != c and time.time() - lr[1] < 5 and getattr(self, "_raw_seq", None) == self.view_seq:
                # (pathing_stock 12-20: Stock 'sys goto sil', then 'rest' and 'grhe' before the teleport landed — 'grhe'
                #  was learned as a way from 3/564 to the temple) two commands before any room came back: which one
                #  took us there is a guess — learn neither
                # (review 12-20: only the learning — a known text exit after a bless was queued as a move of '' and
                #  the tracker lost the pyramid's 'jump pit')
                learn = ""
            self._raw_seq = self.view_seq
            self._last_raw = (learn, time.time(), list(self.candidates))   # maybe a way MME doesn't know ('enter pyramid')
        # text exits ("go path", "climb rope") — only queue if MME knows one here
        for key in self.candidates[:50]:                  # any room we might be in (not just the first guess)
            r = self.world.room(key)
            if r:
                for ex in r.exits.values():
                    if ex.accepts(low):
                        self.pending.append(("move", c, before))
                        self._note_unechoed(low, self.pending[-1])
                        self.move_sent_at = self._sent_at
                        self.move_seq = self.view_seq
                        return
        if low in ("rest", "sit"):
            pass

    ECHO_SECS = 3.0

    def _note_unechoed(self, low, entry):
        """Every command sent, until the board echoes it back; a move's pending entry is tied to its own."""
        now = time.time()
        if entry is not None and self._unechoed and self._unechoed[-1][0] == low and self._unechoed[-1][2] is None:
            self._unechoed[-1][2] = entry
            return
        while self._unechoed and now - self._unechoed[0][1] > self.ECHO_SECS:
            self._unechoed.popleft()
        self._unechoed.append([low, now, entry])

    def _take_echo(self, stripped):
        """The board's echo of a move we sent ('se' on a line of its own, or after the prompt)."""
        if not self._unechoed or not stripped or len(stripped) > 40:
            return
        low = stripped.lower()
        for i, u in enumerate(self._unechoed):
            if u[0] == low:
                for _ in range(i + 1):
                    self._unechoed.popleft()      # (older ones the echo skipped won't come now)
                self.echoes_seen += 1
                return

    def _before_echo(self, entry) -> bool:
        """This move went out but the board (one that echoes what we type) hasn't echoed it yet: a room shown now
        was printed before the board even read the move — it can't be the move's answer."""
        if self.echoes_seen < 3 or not entry or entry[0] != "move":
            return False
        now = time.time()
        return any(u[2] is entry and now - u[1] < self.ECHO_SECS for u in self._unechoed)

    # ------------------------------------------------------------ incoming
    @staticmethod
    def strip_prompt(segs):
        """Drop a leading '[HP=..]:' (plus echoed command) the server left on the line."""
        text = plain(segs)
        ms = leading_prompts(text)
        if not ms:
            return segs
        cut = ms[-1].end()
        out, pos = [], 0
        for t, st in segs:
            if pos + len(t) <= cut:
                pos += len(t)
                continue
            out.append((t[max(0, cut - pos):], st))
            pos += len(t)
        return out

    WRAP_AT = 72          # a chat line this long has likely been wrapped by the game (80 columns, word wrap)
    WRAP_SECS = 1.0       # …and its wrapped piece comes with it, not seconds later

    def feed_line(self, segs):
        # A long chat line the game wraps: the second piece is their words, not game text. Padded on purpose it can
        # read 'Evolution telepaths: @do …', 'Zed hits you for 5 damage!' or '[HP=99999]:'. Paradigm tidies the line
        # (ESC[79D ESC[K) before every new message; a wrapped piece has none (ansi.Line.fresh).
        fresh = getattr(segs, "fresh", None)
        if self._chat_open and fresh is False and plain(segs).strip() and \
                time.time() - getattr(self, "_chat_open_at", 0) > self.WRAP_SECS:
            # (sim_regress 12-20: a wrapped piece comes in the same burst as its chat line. A long @where answer
            #  ('Miserable telepaths: {Silver Street, …; exits: …}') ate the dark look answer 3 s later on a board
            #  that sent it without ESC[K — read as a nameless room on another map, the Go to went off from there)
            self._chat_open = False
        if self._chat_open and fresh is False and plain(segs).strip():
            self.continuation = True
            if getattr(self, "_chat_by_len", False) and len(plain(segs).rstrip()) < self.WRAP_AT:
                self._chat_open = False      # opened by length (no ESC[K to end it): a short piece is the last one
            return
        self.continuation = False
        # (0.8.201, bug hunt: a chat line that came without ESC[K — glued after a prompt, another server — left this
        #  False, and its padded second half 'Evolution telepaths: @do …' was read as a real telepath. A chat line
        #  long enough to have wrapped opens it too)
        said = plain(self.strip_prompt(segs)).strip()
        self._chat_open = (bool(fresh) or len(plain(segs).rstrip()) >= self.WRAP_AT or
                           bool(CHAT_QUOTE_OPEN_RE.match(said))) and bool(CHAT_LINE_RE.match(said))
        # (0.8.202: or a quote left open — 'Bob says "…' with no closing quote goes on on the next line)
        self._chat_by_len = self._chat_open and not fresh
        if self._chat_open:
            self._chat_open_at = time.time()
        self._check_prompt(plain(segs))
        segs = self.strip_prompt(segs)
        text = plain(segs)
        stripped = text.strip()
        if self._unechoed:
            self._take_echo(stripped)
        if not stripped and getattr(self, "_exits_hold", None) is None:
            self._block.append((segs, text))
            return
        held = getattr(self, "_exits_hold", None)
        if held is not None:
            self._exits_hold = None
            if stripped and EXITS_CONT_RE.match(stripped):
                self._room_display(held + " " + stripped)    # "…, southeast," / "southwest"
                return
            self._room_display(held)
            if not stripped:
                self._block.append((segs, text))
                return
        if EXITS_RE.match(text):
            if re.search(r"(?:,|\b(?:door|gate|open|closed|locked|passage|trap|secret))\s*$", text.strip(), re.I):
                self._exits_hold = text.rstrip()               # the list goes on on the next line
                return
            self._room_display(text)
            return
        self._block.append((segs, text))
        if len(self._block) > 60:
            self._block = self._block[-60:]
        if CHAT_LINE_RE.match(stripped) or PAGE_LINE_RE.match(stripped):
            return                         # "Bob gossips: you have been killed" isn't your death
        self._scan_misc(text)

    def feed_partial(self, text: str):
        """Prompt usually arrives without a newline."""
        self._check_prompt(text)

    def flush_exits(self):
        held = getattr(self, "_exits_hold", None)
        if held is not None:
            self._exits_hold = None
            self._room_display(held)

    def _check_prompt(self, text: str):
        ms = leading_prompts(text)
        if not ms:
            return
        self.flush_exits()                    # a prompt ends any exits list waiting for its wrapped line
        m = ms[-1]
        now = time.time()
        if self._sent_at and not self.lag_pending_done:
            self.lag = now - self._sent_at
            self.lag_pending_done = True
            if 0 <= self.lag < 60:
                self.lag_samples.append((now, self.lag))
                if len(self.lag_samples) > 4000:
                    del self.lag_samples[:2000]
        self.hp = int(m.group(1))
        if m.group(3):
            new_ma = int(m.group(3))
            d = new_ma - (self.ma or 0)
            # a regen tick: mana went up by a small amount without us casting a heal/regen
            if 0 < d <= max(30, (self.max_ma or 0) // 3) and self.ma:
                self.mana_tick = d
            self.ma = new_ma
        if not (self.max_hp_read and self.max_hp):
            self.max_hp = max(self.max_hp, self.hp)
        # (report 12-31, white dragons: with resist cold over 100, frost breath 'for -7 damage' heals past the max —
        #  the prompt read 507/457 — and that became the max, so a full 454 read as 77% and it rested for hours. Once
        #  'st' has said the max, HP over it is a top-up, not a bigger max; the next 'st' catches a real rise)
        if m.group(3):
            kind = (m.group(2) or "MA").upper()
            if getattr(self, "_ma_kind", kind) != kind:
                self.max_ma = self.ma                # MA ↔ KAI: a different pool, start its max over
            self._ma_kind = kind
            self.max_ma = max(self.max_ma, self.ma)
        elif getattr(self, "_ma_kind", None) == "KAI":
            # a board can drop '/KAI=' from the prompt at 0 kai (as 'par' drops [K:]): no pool shown is 0, not
            # the last value (0.8.201, bug hunt: stale kai)
            self.ma = 0
        mx = PROMPT_MAX_RE.search(m.group(0))
        if mx:                                       # the long statline says the maxes outright
            self.max_hp = int(mx.group(1))
            if mx.group(2) and m.group(3):
                self.max_ma = int(mx.group(2))
        rest_ = m.group("rest") or m.group("rin")
        self.resting = bool(rest_)
        self.meditating = bool(rest_) and "medit" in rest_.lower()
        self.last_prompt = time.time()
        self._abil_section = None
        self._party_reading = False
        if self._spell_reading:
            self._finish_spells(self._spell_buf)
        self.dead = False
        self._note_search_find(self._block)
        self._block = []

    def _note_search_find(self, block):
        """'You notice 356 silver nobles here.' on its own (no room display around it) is what a 'search' turned
        up. The look after it doesn't list it (it's still hidden to everyone else), so loot() takes it from here
        (Grimor, 2026-12-02: search found 356 silver, the re-look showed none, nothing picked it up)."""
        if not block:
            return
        acc = None
        for _segs, text in block:
            t = text.strip()
            if acc is not None and t:
                acc += " " + t
            elif t.lower().startswith("you notice"):
                acc = t
            if acc is not None and acc.endswith("."):
                m = FOUND_RE.match(acc)
                acc = None
                if m:
                    items = parse_item_list(m.group(1))
                    if items:
                        self.search_found = {"room": self.room, "items": items, "t": time.time()}

    def _search_gone(self, text: str):
        """A 'search' find that's been picked up (or the game says isn't there) is off the list (report 12-29: a
        2nd 'search' answered before the 'get' did, and the crowns already picked up were asked for again)."""
        sf = getattr(self, "search_found", None)
        if not sf or not sf.get("items"):
            return
        m = re.match(r"^You (?:picked up|took|don't see) (?:an? |the |\d+ )?(.+?)[.!]?$", text.strip(), re.I)
        if not m:
            return
        gone = m.group(1).strip().lower()
        left = [(q, n) for q, n in sf["items"] if n.lower() != gone]
        if len(left) != len(sf["items"]):
            sf["items"] = left

    def _scan_abil_table(self, text: str) -> bool:
        t = text.strip()
        sec = ABIL_SECTIONS.get(t.lower())
        if sec:
            self._abil_section = sec
            return True
        m = ABIL_ROW_RE.match(text)
        if not m:
            return False
        src = (m.group(1) or self._abil_section or "total").lower()
        aid = int(m.group(3))
        self.abil_names[aid] = m.group(2).strip()
        self.abil_rows[(src, aid)] = (int(m.group(4)), time.time())
        self.abil_seen_at = time.time()          # the board answered an abil check (any row)
        return True

    def abil_id(self, ability) -> int | None:
        a = str(ability).strip()
        m = re.match(r"^\D*?(\d+)\)?$", a)
        if a.isdigit() or (m and "(" in a):
            return int(m.group(1))
        low = a.lower()
        for aid, nm in self.abil_names.items():
            if nm.lower() == low:
                return aid
        return None

    def abil_value(self, ability, source="spells", since: float = 0.0):
        """Value of an ability from the board's ability table. source: spells/worn/granted/
        race/class/total. Rows older than `since` are ignored (count as not present).
        Returns (value, newest_time) or None if nothing seen since then."""
        aid = self.abil_id(ability)
        if aid is None:
            return None
        if source == "total":
            rows = [v for (src, i), v in self.abil_rows.items() if i == aid and v[1] >= since]
            if not rows:
                return None
            return sum(v for v, _t in rows), max(t for _v, t in rows)
        v = self.abil_rows.get((source, aid))
        return v if v and v[1] >= since else None

    def _scan_abilities(self, text: str):
        now = time.time()
        if self._scan_abil_table(text):
            return
        pr = self.abil_probe
        if pr and now < pr[1]:
            body = text.replace(pr[3], " ") if pr[3] and pr[3] in text else text
            nums = [int(n) for n in re.findall(r"(?<![\w/.])[-+]?\d+(?![\w/])", body)]
            nums = [n for n in nums if n not in pr[2]] or nums
            if nums:
                self.abilities[pr[0]] = (nums[-1], now)
                self.abil_probe = None
                return
        elif pr:
            self.abil_probe = None
        found = ABIL_RE.findall(text)
        if now < self.abil_capture_until:
            found += ABIL_COLON_RE.findall(text)
        for name, val in found:
            n = name.strip().lower()
            if n.startswith(("you ", "the ", "a ")) or len(n) < 2:
                continue
            self.abilities[n] = (int(val), now)

    def ability(self, name: str):
        """Latest value for an ability (matches 'ntap' to 'nightmare tap' style prefixes too)."""
        n = name.strip().lower()
        if n in self.abilities:
            return self.abilities[n]
        for k, v in self.abilities.items():
            if k.endswith(n) or n in k:
                return v
        return None

    def _scan_status_lines(self, text: str):
        m = EXPLINE_RE.search(text)
        if m:
            self.exp_total, self.level, self.exp_needed = int(m.group(1)), int(m.group(2)), int(m.group(3))
            self.exp_next_total = int(m.group(4))
            self._exp_since_line = 0
            self.exp_line_at = time.time()          # (0 needed = ready to level, not 'unknown')
            self._exp_line_level = self.level        # ('st' doesn't overwrite it at this level: session._exp_from_st)
            self.exp_line_new = True                 # (the session tells a waiting @level)
        low = text.lower()
        if "attempting to sneak" in low and "don't think you're sneaking" not in low:
            # (12-08, Revolution: 'sn' then a heal in the same breath — the heal broke the sneak, but this answer came
            #  after it and said sneaking; ten follow rooms went unsneaked. A cast/sit/search sent after the 'sn' wins)
            sb, ss = getattr(self, "sneak_broken_at", 0), getattr(self, "sneak_sent_at", 0)
            self.sneaking = not (ss and sb >= ss and time.time() - sb < 5)
            self.sneak_fails = 0
            self._follow_check = False            # (a follow room before this 'sn' says nothing about now)
        elif "attempting to hide" in low:
            self.hidden_room = self.room          # hidden here: a backstab can open from this room
        elif SNEAK_FAIL_RE.search(text) or "*combat engaged*" in low or SIT_RE.search(text) or \
                low.startswith(("you are now holding", "you are now wearing", "you have removed")):
            # (12-12, a ranger's report: 'eq heartseeker' after 'Sneaking...' ends the sneak without a word — every
            #  backstab after it came out as a plain attack. Changing gear = not sneaking any more)
            # (sitting down ends a sneak too — the next move arrives without "Sneaking...": 2026-12-06 rest_heal hunt,
            #  party Miserable's waiting-on-the-party meditates between Sneak by steps, 261 of 270 unsneaked)
            self.sneaking = False
            if "*combat engaged*" in low:
                self.hidden_room = None           # a fight shows us: no backstab until we sneak / hide again
            if "don't think you're sneaking" in low:
                self.sneak_fails += 1
                self.sneak_fail_at = time.time()
        if SNEAK_BANNER_RE.match(text):
            self._sneak_banner = True
            if getattr(self, "_follow_check", False):
                self._follow_banner_got = True
                self._follow_sneak_seen = True    # this board prints "Sneaking..." on follow moves too
        mf = FOLLOW_RE.search(text)
        if mf:
            # a follow move while sneaking shows "Sneaking..." just after its room (Paradigm). The last follow move
            # that didn't = the sneak is gone: say so, and the follower sneaks again (12-08: Revolution followed ten
            # rooms unsneaked till Dan @do sn'd him — only our own moves were checked)
            if getattr(self, "_follow_check", False) and self.sneaking and \
                    not getattr(self, "_follow_banner_got", False) and getattr(self, "_follow_sneak_seen", False):
                self.sneaking = False
            self._follow_check, self._follow_banner_got = True, False
            d = norm_dir(mf.group(1) or "")
            # we were moved by the party leader: the next room shown is one step that way. It goes first in the queue:
            # the game prints the banner and the new room together, so a look/peek still waiting for its answer
            # ('Heard something — looking' = 'l ne', a bare Enter) is answered after it (bug hunt 2026-11-30, Buddy
            # following Evolution 11-27: the follow room was taken as the 'l ne' answer, the 'no exits' reply then
            # dropped the follow move as failed, and every later follow step was placed one display behind)
            e = (("move", d) if d else ("look", None)) + (list(self.candidates), "follow")
            i = 0                                 # (behind earlier follow steps whose room hasn't shown yet)
            while i < len(self.pending) and self.pending[i][3:] == ("follow",):
                i += 1
            self.pending.insert(i, e)
            self._sneak_banner = True             # following moves don't print a sneak banner of their own
        m = LIVES_RE.search(text)
        if m:
            self.lives = int(m.group(1))
            self.stat_new = True                 # (a waiting @lives answers now)
            m2 = STAT_LEVEL_RE.search(text)
            if m2:
                self.level = int(m2.group(1))
        elif "Level:" in text and "Exp needed" not in text and re.search(r"\bName:|\bRace:|\bClass:", text):
            m2 = STAT_LEVEL_RE.search(text)
            if m2:
                self.level = int(m2.group(1))
        m = re.search(r"\bRace:\s+([A-Za-z-]+)", text)
        if m:
            self.race = m.group(1)
            # (Grimor, 2026-12-04: "should get exp data automatically, not wait for me to type exp") 'st' shows your
            # total exp beside Race: — the session works out what's needed for the next level from the exp chart
            m2 = re.search(r"\bRace:[^\n]*?\bExp:\s+(\d+)", text)
            if m2:
                self.st_exp = int(m2.group(1))
                self.st_exp_new = True
        m = re.search(r"\bClass:\s+([A-Za-z-]+)", text)
        if m:
            self.char_class = m.group(1)
        m = re.search(r"\bStrength:\s+(\d+)", text)
        if m:
            self.strength = int(m.group(1))
        m = re.search(r"\bAgility:\s+(\d+)", text)
        if m:
            self.agility = int(m.group(1))
        m = re.search(r"\bArmou?r Class:\s+(-?\d+)\s*/\s*(-?\d+)", text)
        if m:
            self.ac, self.dr = int(m.group(1)), int(m.group(2))
        for k, rx in (("intellect", r"\bIntellect:\s+(\d+)"), ("willpower", r"\bWillpower:\s+(\d+)"),
                      ("health", r"\bHealth:\s+(\d+)"), ("charm", r"\bCharm:\s+(\d+)"),
                      ("magic_res", r"\bMagicRes:\s+(\d+)"), ("perception", r"\bPerception:\s+(\d+)"),
                      ("stealth", r"\bStealth:\s+(-?\d+)"), ("spellcasting", r"\bSpellcasting:\s+(\d+)"),
                      ("picklocks", r"\bPicklocks:\s+(\d+)"), ("traps", r"\bTraps:\s+(\d+)")):
            m = re.search(rx, text)
            if m:
                setattr(self, k, int(m.group(1)))
                if k == "stealth":
                    self.stealth_read = True
                    # (Dan, 12-24: Miserable read Stealth 0 with a skiff in the pack, dropped it, and never sneaked
                    #  again — a boat's stealth is the boat's, not yours: kept apart, and not your best)
                    self.stealth_boat = bool(re.search(r"\b(?:raft|skiff|canoe|punt)s?\b", self.carrying or "", re.I))
                    if not self.stealth_boat or int(m.group(1)) > 0:
                        self.stealth_max = max(int(m.group(1)), getattr(self, "stealth_max", -999))
        # the game's spell list ("spells" command)
        if SPELLS_HEAD_RE.match(text):
            self._spell_reading, self._spell_buf = True, []
            return
        if MUST_POW_RE.search(text):
            self.must_list_powers = True         # a Kai class: 'spells' is refused, 'pow' lists them (automation)
            self.must_list_spells = False
            return
        if MUST_SPELLS_RE.search(text):
            self.must_list_spells = True         # not Kai here: 'pow' is refused, 'spells' it is (automation)
            self.must_list_powers = False
            return
        if NO_SPELLS_RE.search(text):
            self._finish_spells([])
            return
        if self._spell_reading:
            m = SPELL_ROW_RE.match(text)
            if m:
                self._spell_buf.append([m.group(3).lower(), m.group(4).strip().lower(),
                                        int(m.group(1)), int(m.group(2))])
                return
            self._finish_spells(self._spell_buf)
        m = WEALTH_RE.match(text)
        if m:
            self.wealth = int(m.group(1))
            self.wealth_change = 0
        m = ENC_RE.match(text)
        if m:
            self.enc = (int(m.group(1)), int(m.group(2)), m.group(3), int(m.group(4)))
            # the inventory listing is complete: recount the coins you carry
            self.coins, self.coins_at = {}, time.time()
            for qty, name in parse_item_list(self.carrying or ""):
                ck = coin_kind(name)
                if ck:
                    self.coins[ck] = self.coins.get(ck, 0) + qty
            self._enc_base = self.enc[0] - coin_enc(self.coins)
            self._enc_items, self.enc_read_at = 0, time.time()
        self._search_gone(text)
        m = re.match(r"^You (picked up|dropped|hid|stashed|deposited) (\d+) (.+?)\.?$", text.strip(), re.I)
        if m:
            ck = coin_kind(m.group(3))
            if ck:
                n = int(m.group(2)) * (1 if m.group(1).lower() == "picked up" else -1)
                self.coins[ck] = max(0, self.coins.get(ck, 0) + n)
                self.coins_at = time.time()
                self.wealth_change += n * COIN_VALUE.get(ck, 0)
                self._enc_work_out()
                if n > 0:
                    # copper looted counts what the game says you got (0.8.201, bug hunt: it counted the 'get' as
                    # sent — refused and partial pickups too)
                    self.copper_looted += n * COIN_VALUE.get(ck, 0)
        m = CARRY_RE.match(text)
        if m:
            self.carrying, self._inv_part = m.group(1).strip(), "carry"
            return
        m = KEYS_RE.match(text)
        if m:
            self.keys, self._inv_part = (m.group(1) or "").strip(), "keys"
            return
        if self._inv_part and text.strip() and not WEALTH_RE.match(text) and not ENC_RE.match(text) \
                and not PROMPT_RE.search(text):
            if self._inv_part == "carry":
                self.carrying += " " + text.strip()     # long lists wrap onto more lines
            else:
                self.keys += (" " if self.keys else "") + text.strip()
            return
        if WEALTH_RE.match(text) or ENC_RE.match(text):
            self._inv_part = None
        if ENC_RE.match(text):
            self.inv_seq += 1                    # encumbrance closes the listing
            self.inv_at = time.time()
            self.inv_new = True                  # (a waiting @have / @inv answers now)
        if PARTY_HEAD_RE.search(text):
            self.party = {}
            self._party_reading = True
            self.party_read_at = time.time()     # (a fresh 'par' answer — the party-through wait checks it)
            return
        if PARTY_NONE_RE.search(text):
            self.party = {}
            self.party_read_at = time.time()
        ml = PARTY_LEFT_RE.match(text.strip())
        if ml:
            self.party.pop(ml.group(1), None)
        mj = re.match(r"^(\w+) started to follow you\.?\s*$", text.strip())
        if mj and mj.group(1) not in self.party:
            # in the party now — don't wait for the next 'par' (or something invites them again)
            # (HP unknown till a 'par': report 12-15 — a member back in at 12% HP after a low-HP hang-up counted as
            #  100%, the leader stepped on a second later into a nanati sorceress and the member died. "guess" =
            #  the leader's wait check asks 'par' first)
            self.party[mj.group(1)] = {"class": "", "ma": 100, "hp": 100, "rank": "", "t": time.time(), "flags": "",
                                       "guess": True}
            self.party_seq += 1
        if self.party and " damage" in text:
            self._member_hit(text)
        if self._party_reading:
            m = PARTY_ROW_RE.match(text)
            if m:
                if not m.group(5):                         # invited, not in yet
                    self.party[m.group(1)] = {"class": m.group(2).strip(), "ma": int(m.group(3)) if m.group(3) else 100,
                                              "hp": int(m.group(4)), "rank": m.group(7) or "", "t": time.time(),
                                              "flags": m.group(6) or ""}
                    self.party_seq += 1
                    me = ((getattr(self, "my_name", "") or "").split() or [""])[0].lower()
                    if me and m.group(1).lower() == me and int(m.group(4)) >= 100 and 0 < self.hp < self.max_hp:
                        # (12-19, Dan: Dimebag cast minor healing on itself every few seconds at [H:100%] — its max
                        #  HP had dropped from 245 (the last 'st') to 220, so 220/245 read as 89.8%, under the 90%
                        #  heal line. The game's own 100% is the truth: full is what we have now, until 'st' says else)
                        self.max_hp = self.hp
                        self.max_hp_lowered = time.time()
            elif not text.strip() or PROMPT_RE.search(text) or not text.startswith(" "):
                self._party_reading = False                # one odd row doesn't end the list; a blank line does

    def _finish_spells(self, rows):
        """rows: [short, name, level, mana] as the game lists them."""
        self._spell_reading = False
        seen, out = set(), []
        for r in rows:
            if r[0] not in seen:
                seen.add(r[0])
                out.append(r)
        self.known_spells = [r[0] for r in out]
        self.known_spell_rows = out
        for cb in self.on_spells:
            cb(out)

    def _member_hit(self, text: str):
        """A party member hit hard since the last 'par' (Dan, 12-15: 'if the leader sees a party member take substantial
        damage it should check par before moving again'): their entry becomes a guess, so the leader's wait check asks
        'par' before the next step, whatever the par interval."""
        m = HIT_FOR_RE.search(text)
        if not m:
            return
        dmg = int(m.group(1))
        head = text[:m.start()]
        me = (getattr(self, "my_name", "") or "").lower()
        for name, info in self.party.items():
            if name.lower() == me:
                continue
            if not (re.search(rf"\b{re.escape(name)}\s*$", head) or
                    re.match(rf"\s*{re.escape(name)} is (?:struck|hit|burned|blasted|engulfed|shocked)\b", text)):
                continue
            info["hurt"] = info.get("hurt", 0) + dmg
            mx = 0
            fn = getattr(self, "member_max_hp", None)
            try:
                mx = int(fn(name) or 0) if fn else 0
            except Exception:
                mx = 0
            if info["hurt"] >= (mx * MEMBER_HIT_PCT / 100 if mx else 30):
                info["guess"] = True
            return

    def fix_room(self, key) -> bool:
        """The board told us which room this is another way ('sys map', sysmap.py): as good as a 'pro' answer."""
        key = tuple(key)
        if key not in self.world.rooms:
            return False
        self._last_raw = None
        self.located = (key, time.time())
        self.candidates = [key]
        self.history.append(key)
        self.pending.clear()
        for cb in self.on_located:
            cb(key)
        self._emit_room()
        return True

    def _scan_locate(self, text: str) -> bool:
        if time.time() > self.locate_until:
            return False
        # never a number pair off another reply that came back alongside: 'st' ("Lives/CP: 9/5"), the deaths list
        # ("10/21/2026 … 13/323"), regen times
        if CHAT_LINE_RE.search(text.strip()) or SENT_ECHO_RE.search(text):
            return False
        other = NOT_LOCATION_RE.search(text)
        for rx in LOCATE_RES:
            if other and rx is not LOCATE_RES[0]:
                continue
            for m in rx.finditer(text):
                key = (int(m.group(1)), int(m.group(2)))
                if key in self.world.rooms:
                    self.locate_until = 0.0
                    self.locate_ok += 1
                    self._last_raw = None                 # a relocation by 'pro' is never a way to learn
                    self.located = (key, time.time())     # the board said so: nothing guesses over this
                    self.candidates = [key]
                    self.history.append(key)
                    sent = getattr(self, "locate_sent", None)
                    self.locate_sent = None
                    # (room_tracking hunt 12-06: only what was typed before the 'pro' — an Enter sent right after it
                    #  is answered after it; dropped, its room showed as unasked, 2 look-alikes, and a 2nd 'pro')
                    keep = [e for e in self.pending if not any(e is x for x in sent)] if sent is not None else []
                    self.pending.clear()
                    self.pending.extend(keep)
                    for cb in self.on_located:
                        cb(key)
                    self._emit_room()
                    return True
        return False

    def _kill_credit(self) -> str | None:
        """Which monster this exp line was for: the one named in a death line just above it, taken off the
        room list (so an area spell's three kills land on three monsters); else the current target."""
        v = self.view
        mons = list(v.monsters) if v else []
        recent = self._recent[-9:-1]
        for entry in reversed(recent):
            line, used = entry
            low = line.lower()
            if used or ("for " in low and " damage" in low) or EXP_RE.search(line):
                continue
            gone = getattr(self, "_death_gone", None)   # (0.8.307) _member_kill already took this one off the list
            if gone and gone[0] is entry:
                entry[1] = True
                self._death_gone = None
                self.last_kill_rec = gone[2]
                return gone[2]["name"] if gone[2] else gone[1]
            for i, (shown, rec) in enumerate(mons):
                nm = (rec["name"] if rec else shown).lower()
                if shown.lower() in low or nm in low:
                    del v.monsters[i]               # it's dead: not a target any more
                    entry[1] = True                 # each death line pays for one exp line
                    self.last_kill_rec = rec        # the boss tracker needs which one (it's off the list now)
                    return rec["name"] if rec else shown
        return None

    def _member_kill(self, text):
        """Report 12-22 (stock board, a warlock + a priest): the warlock's opening flash fizzled; the priest killed the
        fierce dark cultist meanwhile — "The dark cultist collapses without a sound." The warlock wasn't in the fight,
        so no 'You gain … experience' came to take it off the list (_kill_credit), and its next attack went at the
        dead one twice: "Your command had no effect", a lost round. Out of combat, a monster's death line takes it
        off the room list now: the one named in the latest damage line ('Grimor pounds fierce dark cultist'), or the
        only one the name fits. More than one fits and no hit says which: look again instead."""
        m = MON_DEATH_RE.match(text.strip())
        if not m or '"' in text or self.in_combat:
            return
        v = self.view
        if v is None or not v.monsters:
            return
        dead = m.group(1).lower()
        fits = [i for i, (sh, rec) in enumerate(v.monsters)
                if re.search(rf"\b{re.escape(dead)}\b", sh.lower()) or (rec and (rec.get("name") or "").lower() == dead)]
        self.need_refresh = True
        if not fits:
            return
        pick = fits[0] if len(fits) == 1 else None
        if pick is None:
            for line, _used in reversed(self._recent[-4:-1]):     # (the round's hit, just above it)
                low = line.lower()
                if " damage" not in low or " for " not in low:
                    continue
                hit = [i for i in fits if re.search(rf"\b{re.escape(v.monsters[i][0].lower())}\b", low)]
                if hit:
                    pick = max(hit, key=lambda i: len(v.monsters[i][0]))
                    break
        if pick is None:
            return
        # an exp line may still follow (our own spell's kill out of melee): _kill_credit credits this one
        self._death_gone = (self._recent[-1] if self._recent else None, v.monsters[pick][0], v.monsters[pick][1])
        v.monsters = [x for i, x in enumerate(v.monsters) if i != pick]
        self.view_seq += 1

    INV_GOT_RE = re.compile(r"^You (?:took|picked up|get|receive[sd]?) (?:(\d+) )?(.+?)\.?$", re.I)
    INV_LOST_RE = re.compile(r"^You (?:dropped|drop|gave|give|sold|sell|hid|hide|put) (?:(\d+) )?(.+?)"
                             r"(?: (?:to|in|into|on) .+?)?(?: for .+)?\.?$", re.I)
    INV_WEAR_RE = re.compile(r"^You are now (?:wearing|holding|wielding) (?:an? |the )?(.+?)\.?$", re.I)
    INV_REMOVE_RE = re.compile(r"^You have removed (?:an? |the )?(.+?)\.?$", re.I)

    def wealth_now(self):
        """Copper worth carried now: the last 'Wealth:' plus the coins picked up / dropped since (report 12-29:
        auto-deposit read only the 'Wealth:' from the last 'i' — after a fresh login nothing sent 'i' again, so
        it looped on with 9,000-12,000 copper and the 6,000 deposit level never came up). None = never read."""
        if self.wealth is None:
            return None
        return max(0, self.wealth + int(self.wealth_change or 0))

    def _enc_work_out(self):
        """Encumbrance between 'i's (Dan, 12-29: no 'i' for every coin — work it out, check it now and then): the
        last read's weight without coins + items picked up / dropped since + coins carried now (3 to 1 — from a
        report: 6,812 coins + 2,530 of gear read 4,800/4,800)."""
        if not self.enc or self._enc_base is None:
            return
        cur, mx, word, _pct = self.enc
        new = max(0, min(mx, self._enc_base + self._enc_items + coin_enc(self.coins)))
        if new == cur:
            return
        pct = new * 100 // mx if mx else 0
        if pct >= 67:
            word = "Heavy"
        elif str(word).lower() == "heavy":
            word = "Medium"
        self.enc = (new, mx, word, pct)

    def _item_weight(self, name, qty):
        w = getattr(self, "world", None)
        try:
            g = w.gear_named(re.sub(r"\s*\([^)]*\)\s*$", "", name).strip()) if w else {}
            return int(g.get("Encum") or 0) * max(1, int(qty or 1))
        except Exception:
            return 0

    def _inv_delta(self, text):
        """pMUD: keep 'what you carry' current between 'i's — picked up, dropped, sold, worn, removed."""
        t = text.strip()
        m = self.INV_GOT_RE.match(t) if len(t) <= 120 else None
        if m:
            # (report 12-31: 'You took orc-head.' — the loot's "didn't take" check only saw another orc-head on the
            #  floor, from the next kill, and called it too heavy: when each item last came in)
            got = getattr(self, "got_at", None)
            if got is None:
                got = self.got_at = {}
            got[re.sub(r"^(?:an?|the|some)\s+", "", m.group(2).strip(), flags=re.I).lower()] = time.time()
        if (not self.carrying and not self.inv_at) or len(t) > 120:
            return                               # (carrying nothing after a real 'i': a pickup still counts)
        items = [n for _q, n in [(0, p.strip()) for p in re.split(r",\s*", self.carrying) if p.strip()]]
        m = self.INV_GOT_RE.match(t)
        if m and not re.search(r"\b(?:copper farthings?|silver nobles?|gold crowns?|platinum pieces?|runic coins?)\b",
                               m.group(2), re.I):
            items.append(((m.group(1) + " ") if m.group(1) and m.group(1) != "1" else "") + m.group(2))
            if self._enc_base is not None:
                self._enc_items += self._item_weight(m.group(2), m.group(1))
                self._enc_work_out()
        else:
            m = self.INV_LOST_RE.match(t)
            if m:
                name = m.group(2).lower()
                for i, it in enumerate(items):
                    base = re.sub(r"^\d+\s+|\s*\([^)]*\)\s*$", "", it).lower()
                    if base == name or base.rstrip("s") == name.rstrip("s"):
                        items.pop(i)
                        if self._enc_base is not None:
                            self._enc_items -= self._item_weight(m.group(2), m.group(1))
                            self._enc_work_out()
                        break
                else:
                    return
            else:
                m = self.INV_WEAR_RE.match(t) or self.INV_REMOVE_RE.match(t)
                if not m:
                    return
                name, wearing = m.group(1).lower(), bool(self.INV_WEAR_RE.match(t))
                # 0.8.224.3 (R: logs — PVEREV's divine intervention failed 217 of 221 times): the slot names from the
                # last 'i' are remembered, so a wear line puts "(Off-Hand)" / "(Weapon Hand)" back, not a generic
                # "(Worn)" — item spells, wielded() and gear modes need to know which hand holds what
                so = self.__dict__.setdefault("_slot_of", {})
                for it in items:
                    ms = re.match(r"^(?:\d+\s+)?(.*?)\s*\(([^)]*)\)\s*$", it)
                    if ms and ms.group(2).strip().lower() not in ("worn", ""):
                        so[ms.group(1).strip().lower()] = ms.group(2).strip()
                for i, it in enumerate(items):
                    base = re.sub(r"\s*\([^)]*\)\s*$", "", it)
                    if base.lower().lstrip("anthe ").endswith(name) or base.lower() == name:
                        items[i] = f"{base} ({so.get(base.strip().lower()) or 'Worn'})" if wearing else base
                        break
                else:
                    return
        self.carrying = ", ".join(items)

    def _scan_misc(self, text: str):
        if self._scan_locate(text):
            return
        self._recent = (getattr(self, "_recent", []) + [[text.strip(), False]])[-10:]
        self._scan_abilities(text)
        self._scan_status_lines(text)
        self._inv_delta(text)
        ml = re.match(r"^\s*You lose ([\d,]+) experience", text, re.I)
        if ml:
            self.exp_gained -= int(ml.group(1).replace(",", ""))     # a death or a drain (pMUD)
        if re.match(r"^\s*You don'?t see (?!any|anything|that)\S.* here[.!]?\s*$", text, re.I) and self.view:
            # the target's gone (dead, fled, someone else killed it): look again rather than attack thin air
            self.need_refresh = True
        self._member_kill(text)
        m = EXP_RE.search(text)
        if m:
            n = int(m.group(1).replace(",", ""))
            self.exp_gained += n
            self._exp_since_line += n
            self.last_kill_rec = None
            self.last_kill_name = self._kill_credit() if n > 0 else None
            if n > 0:
                self.kills += 1
            self.need_refresh = True               # something died: look before acting (combat may go on)
            for cb in self.on_exp:
                cb(n)
            self._event("exp", n)
        m = HITS_RE.search(text)
        if m:
            self.hp, self.max_hp = int(m.group(1)), int(m.group(2))
            self.max_hp_read = True
        m = MANA_RE.search(text)
        if m:
            self.ma, self.max_ma = int(m.group(1)), int(m.group(2))
        if COMBAT_ON_RE.search(text):
            self.in_combat = True
            self.combat_on_at = time.time()
            self.resting = False
            self._event("combat", True)
        if COMBAT_OFF_RE.search(text):
            self.in_combat = False
            self.need_refresh = True
            self.combat_off_at = time.time()   # (control.py: no restart before the look that follows it)
            ours = time.time() - (getattr(self, "gear_at", 0) or 0) < self.GEAR_OFF_SECS
            if self.view is not None and self.view.name not in ("(dark)", "(blind)") and not ours:
                self.view.monsters = []        # what we saw is stale (it just died) — look again before acting
            # (12-17) ...but not when OUR OWN gear command ended the combat. Nothing died, nothing
            # left, and the list we are holding is the truth. Wiping it here is what let 'sn' go out
            # in the Dragon Nest with two dragons in the room.
            # (sim_1213: in the dark the look shows nothing, so wiping the list lost the nanati that walked in or hit
            #  us — the realm prints *Combat Off* on every re-attack, too. Kept: the dead one goes on its death line
            #  (_kill_credit) or on "You don't see X here", one that left on its 'You don't see')
            self._event("combat", False)
        if REST_ON_RE.search(text):
            self.resting = True
        if re.search(r"(?:^|\]:\s*)you may not be in autocombat when you do that", text.strip(), re.I) and \
                time.time() - (getattr(self, "_sys_sent", 0) or 0) < 6 and getattr(self, "_sys_cmd", ""):
            self._event("sys_combat", self._sys_cmd)   # (Dan 12-22: break and sys out at once, before the round)
        md = DEATH_RE.search(text)
        if md and '"' not in text[:md.start()] and not TALK_ECHO_RE.match(text):
            # (0.8.202: never words inside quotes — someone's speech; nor the echo of something you said)
            self.dead = True
            self.deaths += 1
            self.in_combat = False
            self.candidates = []
            self.pending.clear()              # (0.8.201, bug hunt: moves typed before dying aren't the respawn's)
            self._event("death")
        if CONFUSED_FAIL_RE.search(text.strip()):
            self.confused_fail_at = time.time()
        if CANT_ACT_RE.search(text.strip()):
            self.cant_act_at = time.time()       # asleep / paralyzed / too stunned: the walk gives it a moment
            if "right now" in text.lower():
                self.need_refresh = True         # (Paradigm: something's engaged with us — look, so fight() sees it)
        if re.match(r"^you feel (?:nauseous|sick|ill)\b", text.strip(), re.I):
            self.sick = True                  # the rotting beholder's stench: commands get eaten for a while
        elif re.match(r"^you feel less sick|^you no longer feel (?:sick|nauseous)", text.strip(), re.I):
            self.sick = False
        if MOVE_FAIL_RE.search(text):
            self._move_failed(text)
        mp = PEEK_NONE_RE.search(text)
        if mp:
            # (hunt 12-06 follower_walk: the peek stayed queued for good - Revolution's 'Heard something - looking' after
            #  a follow step peeked a way the new room hasn't got; ~96 a day piled up, later rooms were taken as the
            #  wrong answers, the walk-less follower never cleared them: 'refresh' / 'abil' / 'pro' all wait on an empty
            #  queue, and a fear run was read as the peek - '@where' said 3/724, 'pro' 3/725)
            peeks = [e for e in self.pending if e[0] == "peek"]
            dw = mp.group(1).lower()
            dw = {"downwards": "D", "upwards": "U"}.get(dw) or norm_dir(dw)
            hit = next((e for e in peeks if e[1] == dw), peeks[0] if peeks else None)
            if hit is not None:
                self.pending.remove(hit)
        if GLOBE_ON_RE.search(text):
            if not self.globe_on():
                self._event("globe", True)
            self.globe_at = time.time()
        elif GLOBE_OFF_RE.search(text) and getattr(self, "globe_at", 0):
            self.globe_at = 0.0
            self._event("globe", False)
        if DARK_RE.search(text):
            self.dark_at = time.time()           # can't see the room: 'pro' says where we are (automation)
            self._dark_room("(blind)" if self.globe_on() else "(dark)")
        elif BLIND_SEE_RE.search(text):
            self._dark_room("(blind)")
        if JAIL_RE.search(text):
            self.pending.clear()              # carried off: wherever we land isn't one step from here
            self.candidates = []
            self._event("jail", text)
        if ARRIVE_RE.search(text):
            t0 = text.strip()
            ps = leading_prompts(t0)                 # '[HP=740/MA=476]:Revolution walks into the room…' (bug hunt 11-29)
            if ps and ps[0].start() == 0:
                t0 = t0[ps[-1].end():].strip()
            who = (t0.split() or [""])[0].lower()
            mine = who in {n.split()[0].lower() for n in (self.party or {}) if n}
            if not mine:
                self._monster_walked_in(t0)
            if not mine and not self.need_refresh:
                self.need_refresh = True
                self._arrive_refresh = True          # (only this asked for the look: the next room display answers it)
            # (our own party walking in behind us shows us nothing new: looking again for them held every step
            # ~0.33 s — MudPilot-led steps took 2.2 s where MegaMUD's took 1.75, 2026-11-01)
            if mine:
                # no look for them, so note who came / went: a left-behind follower never saw its leader come back
                # for it, never sent its @ok, and the leader stood with it 45 s - "they look ready but never sent @ok"
                # (party sim 12-12; extras.leader_watch reads this). Not put on the room's list: a member who leaves
                # with no line we read (a fear run) would stay 'here' and fool comeback (party regroup sim)
                low = t0.lower()
                way = "out" if re.search(r"just left|out of the room|\bleaves\b|"
                                         r"\b(?:moves|runs|wanders) (?:to the )?(?:north|south|east|west|up|down)",
                                         low) else \
                    "in" if re.search(r"into the room|just arrived|arrives? from|enters? the room|\bin from\b",
                                      low) else ""
                if way:
                    self.member_moves = dict(getattr(self, "member_moves", None) or {})
                    self.member_moves[who] = (time.time(), way)
                if way == "in" and re.search(r"\b(?:walks|wanders|runs|stomps|marches|strolls|limps|crawls|flies|"
                                             r"swims|moves|scuttles|lumbers)\b", low):
                    # seen coming in: not sneaking (a sneaker's arrival shows nothing) — automation's sneak by
                    # reads this (Dan, 12-12: dragging a non-sneaker, sneak by is just combat on)
                    self.member_loud = dict(getattr(self, "member_loud", None) or {})
                    self.member_loud[who] = [x for x in self.member_loud.get(who, []) if time.time() - x < 120] + \
                        [time.time()]
            self._event("arrival", text)
        self._unseen_monster(text.strip())
        mn = NOT_HERE_RE.search(text)
        if mn and self.view is not None and self.view.monsters:
            def _bare(x):
                x = x.strip().lower()
                return re.sub(r"^(?:an?|the|some)\s+", "", x)
            gone = _bare(mn.group(1))                # (an instant-respawn monster put on a dark room's list that isn't
            keep = [(sh, r) for sh, r in self.view.monsters if _bare(sh) != gone]   # there after all: off it)
            if len(keep) != len(self.view.monsters):
                self.view.monsters = keep
                self.view_seq += 1
        if AWAKE_RE.search(text):
            self.need_refresh = True              # "The statue animates, and attacks!" — a monster just appeared
            self._event("arrival", text)

    WALK_IN_RE = re.compile(r"^(?:an? |the )?([a-z][a-z' -]*?) (?:[a-z]+s (?:in(?:to)?(?: the room)?|into the room)"
                            r"(?: from\b.*)?|just arrived(?: from\b.*)?)[.!]?\s*$", re.I)

    def _monster_walked_in(self, t):
        """Dan, 12-13: "Nanati sorceress walks into the room from the west … should automatically attack it without
        having to see it displayed in the room." A monster's arrival line puts it on the room's list straight away
        (the look that follows still corrects the list), so the fight starts on this tick rather than after the room
        is shown again — and in a dark room, where the room is never shown, at all."""
        m = self.WALK_IN_RE.match(t or "")
        if not m:
            return
        name = m.group(1).strip()
        if not name or name.split()[0].lower() in {n.split()[0].lower() for n in (self.party or {}) if n}:
            return
        w = getattr(self, "world", None)
        rec = w.identify_monster(name, room=self.room) if w is not None and getattr(w, "loaded", False) else None
        if not rec:
            return                                   # a player ('Lexia walks into the room…'), not a monster
        self.mon_threat_at = time.time()             # (in the dark: something's coming after us — automation holds)
        if any(e and e[0] == "move" for e in self.pending):
            # we're stepping: it may be the room we're leaving — but in the dark the next room never lists anyone, so
            # keep it for that room if it turns out dark (Dan, 12-17: "A large ghoul lopes into the room… A small
            # undead priest strides in from nowhere. A shade materializes in the room." as he stepped in, then he
            # stepped on). Wrong room: the attack's "Your command had no effect" takes it off again
            self._step_arrivals = [x for x in (getattr(self, "_step_arrivals", None) or [])
                                   if time.time() - x[2] < 4] + [(name, rec, time.time())]
            return
        v = self.view
        if v is None:
            v = self.view = RoomView("(dark)", None, t=time.time())
        if any(sh.lower() == name.lower() for sh, _r in v.monsters):
            return
        v.monsters = list(v.monsters) + [(name, rec)]
        self.view_seq += 1
        self.walked_in_at = time.time()           # automation: fight it now, the look answers in its own time
        self._event("unseen_monster", name)

    def _unseen_monster(self, t):
        """Dan, 2026-10-28: Buddy in a dark room while the party fought a sentry — it can't see the room, so it never
        saw the monster and stood there. A monster that attacks you or the party, or that a party member moves to
        attack, is in this room: put it on the room's list so the fight logic takes it on. (Combat Off clears it.)"""
        if t and t[0].islower() and MON_SPELL_HITS_RE.match(t[0].upper() + t[1:]):
            # (Dan, 12-17, Gnaj's tunnels: "big gnaj zombie fires a blast of energy at you for 24 damage!" — the realm
            #  writes some monster spells with no capital; in the pitch dark that was the only sign it was there)
            t = t[0].upper() + t[1:]
        if not t or not t[0].isupper():
            return
        m = JOIN_ATTACK_RE.match(t)
        ms = None if m else MON_SPELL_HITS_RE.match(t)
        mm = None if (m or ms) else (MEMBER_AT_RE.match(t) or MEMBER_HIT_RE.match(t))
        dark_ = bool(self.view and getattr(self.view, "name", None) in ("(dark)", "(blind)"))
        if mm and mm.group(1).lower() in ("the", "a", "an", "your", "you"):
            mm = None                                # ("The nanati sorceress claws Tommy for 7 damage!" is a monster's)
        if mm and mm.group(1).lower() not in {n.split()[0].lower() for n in (self.party or {})} and \
                not (dark_ and MEMBER_HIT_RE.match(t)):    # (a stranger: only a real hit, not a gesture)
            mm = None                                # (a member only: "Bob points a finger at" is no business of ours)
            # (Dan, 12-20: in the dark, Tank stood while "Runthing pounds cave worm" went on next to him — "he should
            #  attack in the dark too". Can't see the room: anyone's fight in it tells us what's here)
        if mm and mm.group(2).lower() in FRIENDLY_VERBS and "finger" not in t:
            mm = None                                # "Revolution looks at the goblin" isn't a fight
        if m:
            who, mon = m.group(1), m.group(2)
        elif mm:
            # Dan, 12-18: "attack a monster in a dark room if it sees the party engage" — a caster engages with a spell
            # gesture ("Revolution clenches a fist and points a finger at scorpion crab."), a fighter with a hit; in
            # the dark that's the only sign of what the party is fighting
            who, mon = mm.group(1), mm.group(3)
            if not self.view or self.view.name not in ("(dark)", "(blind)"):
                return                               # lit: the room list already has it
            mon = self._member_target(mon)
        elif ms:
            mon, who = ms.group(1)[0].lower() + ms.group(1)[1:], ms.group(2)   # (a player's name finds no monster)
        else:
            m = MON_HITS_RE.match(t)
            if not m:
                return
            mon, who = m.group(1), m.group(2)
            mon = self._attacker_name(mon)
            if re.search(r"dying|\bdies\b|death|collapses|falls dead|flees|runs away|vanishes|shatters", t, re.I):
                return                               # "The sentry insults you with his dying breath."
            # talking or a gesture isn't an attack: "The ghost gives you a stern look, "Be wary…"" put a 'ghost' (an
            # evil one) on the list and Miserable PVE cast at Justice Darkbane (2026-11-06)
            verb = t[len("The ") + len(mon):].split()[0].lower() if len(t) > len("The ") + len(mon) else ""
            if '"' in t or verb in FRIENDLY_VERBS or NPC_REPLY_RE.search(t):
                return
        party = {n.split()[0].lower() for n in (self.party or {})}
        if who.lower() != "you" and who.lower() not in party and not (dark_ and re.fullmatch(r"[A-Z][a-z]+", who)):
            return                                   # (in the dark: a monster on any player here is in this room)
        w = getattr(self, "world", None)
        rec = w.identify_monster(mon) if w is not None and getattr(w, "loaded", False) else None
        if not rec:
            return                                   # only real monsters ("The door slams shut" isn't one)
        if who.lower() == "you":
            self.mon_threat_at = time.time()         # (in the dark: something's on us — automation holds the walk)
        v0 = self.view
        ml = mon.lower()
        if v0 is not None and any(sh.lower() == ml or (re.search(rf"\b{re.escape(ml)}\b", sh.lower()) and
                                                       not sh.lower().endswith(" " + ml)) for sh, _r in v0.monsters):
            return                                   # 'the ghost' = the Ghost of Justice Darkbane that's already here
            # (but 'nanati sorceress' isn't the 'big nanati sorceress' listed: the realm names each by its full name —
            #  "The big nanati sorceress swipes at you" / "The nanati sorceress claws Tommy", sim_1213)
        v = self.view
        if v is None:
            v = self.view = RoomView("(dark)", None, t=time.time())
        if any(sh.lower() == mon.lower() for sh, _r in v.monsters):
            return
        v.monsters = list(v.monsters) + [(mon, rec)]
        self.view_seq += 1
        self._event("unseen_monster", mon)

    def _attacker_name(self, mon):
        """Mayhem (0.8.253, 12-16, stock board): "The dark goblin archer shoots an arrow at you with their shortbow!"
        read as a monster called 'dark goblin archer shoots an' (the verb + its object swallowed into the name), which
        is no monster — so the archer shot him for minutes until he typed 'l'. When the whole name isn't a monster,
        try it cut just before a verb ('… archer' + 'shoots'), longest first."""
        w = getattr(self, "world", None)
        if w is None or not getattr(w, "loaded", False) or w.identify_monster(mon):
            return mon
        words = mon.split()
        for i in range(len(words) - 1, 0, -1):
            if words[i].endswith("s") and w.identify_monster(" ".join(words[:i])):
                return " ".join(words[:i])
        return mon

    # words between a member's name and the monster that are the attack, not the monster's name
    _MEMBER_VERB_WORDS = {"and", "on", "upon", "at", "into", "onto", "the", "a", "an", "with", "to", "its", "his",
                          "her", "their"}

    def _member_target(self, mon):
        """Hunt 12-20 (fight2): a member's hit read in the dark put the attack's words into the monster's name —
        "Dimebag casts godstrike on nanati for 70 damage!" → 'godstrike on nanati', "Miserable slices and dices angry
        nanati sorceress…" → 'and dices angry nanati sorceress', "Tommy critically punches nanati…" → 'punches
        nanati' (MME knew them by the name's tail). The bot then swung at them: 'pu godstrike on lady of the dark',
        'smash punches angry nanati sorceress' — "Your command had no effect", a round each, 8+ times on 12-20.
        Keep MME's name and the size/mood words just before it; stop at a verb ('dices', 'punches'), an adverb
        ('critically') or a joining word ('on', 'and')."""
        w = getattr(self, "world", None)
        names = getattr(w, "monster_names", None) if w is not None and getattr(w, "loaded", False) else None
        if not names:
            return mon
        words = mon.split()
        start = next((i for i in range(len(words)) if names.get(" ".join(words[i:]).lower())), None)
        if not start:
            return mon
        j = start
        while j > 0:
            p = words[j - 1].lower()
            if p in self._MEMBER_VERB_WORDS or p.endswith("ly") or \
                    (p.endswith("s") and not p.endswith(("ous", "ss"))):
                break
            j -= 1
        return " ".join(words[j:])

    LOOK_STALE_SECS = 8

    def _drop_stale_looks(self):
        """A look / peek the game never answered (its answer was read with something else) sits at the front for good,
        and from then on every room display goes to the command before it: Dimebag (Omni, 12-16) peeked east ('l e')
        behind a stale look — the room next door went down as ours, and it swung 'aa thin nanati shadow' at it for
        minutes ("Your command had no effect."), our real room read as the peek. The game answers in a second or two:
        one older than LOOK_STALE_SECS isn't coming."""
        now = time.time()
        stale = [e for e in self.pending if e and e[0] in ("look", "peek") and len(e) > 3
                 and isinstance(e[3], (int, float)) and now - e[3] > self.LOOK_STALE_SECS]
        for e in stale:
            try:
                self.pending.remove(e)
            except ValueError:
                pass

    def _pop_display_entry(self, kinds=("move", "look", "peek")):
        self._drop_stale_looks()
        while self.pending:
            e = self.pending.popleft()
            if e[0] in kinds:
                return e
        return None

    def _pick_display_entry(self, name, shown):
        """Which waiting command does this room display answer? The oldest — except when a look (Enter) and a peek
        ('l d', sent on "You hear movement to the down") are both waiting: the game doesn't always answer them in the
        order sent. Grimor (0.8.227.20, 12-02): the room below came back first, was taken as ours, and the bot attacked
        its big giant rat from upstairs ('Your command had no effect.'), while our real room went down as the peek.
        Tell them apart by what's shown: our room's name + exits, or the room the peek looks into."""
        kinds = ("move", "look", "peek")
        self._drop_stale_looks()
        waiting = [e for e in self.pending if e[0] in kinds]
        if len(waiting) < 2 or waiting[0][0] not in ("look", "peek"):
            return self._pop_display_entry()
        first = waiting[0]
        other = next((e for e in waiting[1:] if e[0] in ("look", "peek") and e[0] != first[0]), None)
        if other is None:
            return self._pop_display_entry()
        peek = first if first[0] == "peek" else other
        w, cands = self.world, list(self.candidates or [])
        if cands:
            here = any(w.match_room(k, name, shown) for k in cands)
            d = peek[1]
            there = bool(d) and any(w.match_room(n, name, shown) for n in
                                    (w.neighbor(k, d) for k in cands) if n)
        else:
            v = self.view
            if not (v and v.exits is not None and v.name and v.name != "?"):
                return self._pop_display_entry()
            here = v.name.lower() == name.lower() and set(v.exits) == set(shown or ())
            there = not here
        want = "peek" if (there and not here) else "look" if (here and not there) else None
        if want is None or want == first[0]:
            return self._pop_display_entry()
        pick = other
        self.pending.remove(pick)
        return pick

    def _move_failed(self, text):
        # the oldest pending move (or a look into a direction that isn't there) did not happen
        for i, e in enumerate(self.pending):
            if e[0] == "peek" and ("no exit" in text.lower() or "door is closed" in text.lower()):
                # ('l s' at a closed door: "The door is closed in that direction!" - hunt 12-06 follower_walk, the peek
                #  sat in the queue 11 h, Revolution in the fallen angel's room 12-05 09:39)
                del self.pending[i]
                return
            if e[0] == "move" and e[3:] != ("follow",):    # (the leader's step already happened: not ours to fail)
                del self.pending[i]
                self.move_failed += 1
                if GATE_REFUSE_RE.search(text):
                    self.gate_refused = (tuple(self.room) if self.room else None, e[1], text.strip(), time.time())
                if DOOR_CLOSED_RE.search(text) and norm_dir(str(e[1])):
                    self.door_closed_dir = e[1]
                    self.door_closed_at = (tuple(self.room) if self.room else None, time.time())
                self._event("move_failed", e[1])
                return

    def globe_on(self) -> bool:
        """An unnatural darkness (globe of darkness, infernal darkness) is on us: no light helps, it lifts by itself."""
        t = getattr(self, "globe_at", 0) or 0
        return bool(t) and time.time() - t < GLOBE_MAX_SECS

    def _dark_room(self, label="(dark)"):
        # one answer per command, oldest first: Enter's answer isn't a move's (taking the next move for it put
        # the map a room ahead, then the move's own answer found nothing)
        e = self._pop_display_entry()
        self._dark_kind, self._dark_from = (e[0] if e else None), list(self.candidates)
        if e and e[0] == "look" and e[3:] == ("follow",):
            self._dark_kind = "moved"            # (a follow banner with no direction: the leader moved us — merged_review)
        if e and e[0] == "move" and self.candidates:
            # typed ahead ('s s' faster than the game answers): from where the step before landed, not from
            # where we were when it was typed (both steps landed on the same room — two rooms off on level 2)
            nxt = self._predict(self.candidates, e[1]) or (self._predict(e[2], e[1]) if e[2] else [])
            if nxt:
                self.candidates = nxt
                self.steps_walked += 1
                self.view = RoomView(label, None, t=time.time())
                self._instant_spawns(self.view)
                self.view_seq += 1
                self._emit_room()
                return
        if (e is None or e[0] in ("look", "move")) and (self.view is None or self.view.name != label):
            # (Dan, 12-12: Miserable logged back in to a dark Catacombs room and stood there 45 min — a look's
            #  "very dark" answer, or one with nothing queued (just logged in), never made the view '(dark)', so the
            #  light spell never went: it only lights a '(dark)' view. Same room, still dark: say so)
            if e and e[0] == "move":
                self.candidates = []                 # moved somewhere we can't predict: don't keep the old room
            self.view = RoomView(label, None, t=time.time())
            self._instant_spawns(self.view)          # (a follower walked in by its leader: the boss is here too)
            self.view_seq += 1

    def _instant_spawns(self, v):
        """Dan, 2026-12-09 (Miserable blind on the Mummy Loop, walking s/n past it for a minute): a monster that's back
        the moment it dies, in its own set room (MME: spawn room here, no regen time — the mummy 1/1309, the cave worm
        1/866, the slime beast), is there every time you walk in. Blind or dark you can't see it: put it on the list
        anyway so the fight logic attacks it by name ('You don't see…' takes it off again)."""
        w = getattr(self, "world", None)
        if w is None or not getattr(w, "loaded", False) or len(self.candidates) != 1:
            return
        key = tuple(self.candidates[0])
        cache = self.__dict__.setdefault("_instant_cache", {})
        if key not in cache:
            mons = []
            try:
                for rec, how in w.room_spawns(key):
                    # (evil and worth exp: the mummy, cave worm, slime beast, hydra — not the shopkeepers and quest
                    #  NPCs that also stand in their own room for good)
                    if key in [tuple(x) for x in (rec.get("spawn_rooms") or [])] and not (rec.get("regen_h") or 0)                             and rec.get("name") and rec.get("align") == 2 and (rec.get("exp") or 0) > 0:
                        mons.append(rec)
            except Exception:
                mons = []
            cache[key] = mons
        # (Dan 12-25, the lady of the dark: "Soon as you walk into a boss's room if you can't see you should try to
        #  engage it, not wait a round for it to engage you … I would like everybody to engage it, not just the
        #  leader") — a boss whose own room this is, unless its timer says it's still dead
        bk = self.__dict__.setdefault("_boss_room_cache", {})
        if key not in bk:
            try:
                bk[key] = [rec for rec, _how in w.room_spawns(key) if rec.get("boss") and rec.get("name")
                           and key in [tuple(x) for x in (rec.get("spawn_rooms") or [])] and rec.get("align") != 1]
            except Exception:
                bk[key] = []
        dead_fn = getattr(self, "boss_dead", None)
        bosses_ = []
        for rec in bk[key]:
            try:
                if dead_fn is not None and dead_fn(rec.get("num")):
                    continue
            except Exception:
                pass
            bosses_.append(rec)
        for rec in list(cache[key]) + bosses_:
            if not any(sh.lower() == rec["name"].lower() for sh, _r in v.monsters):
                v.monsters = list(v.monsters) + [(rec["name"], rec)]
                self._event("unseen_monster", rec["name"])

    def _dark_exits(self, shown):
        """Bug hunt 2026-11-29: the dark still shows the exits. Dead reckoning that doesn't fit them is wrong — dropped
        into 1/100 instead of 1/1, a Go to with no 'pro' walked on a room behind and said "Arrived" one room short.
        Keep the reckoned rooms whose exits fit; none fit: the rooms within 2 moves that do (several: the Go to tells
        them apart as it walks, Paradigm asks 'pro'); nothing fits at all: leave it be."""
        w, cands = self.world, list(self.candidates)
        if not cands:
            return
        def fits(k):
            r = w.room(k)
            return bool(r) and {d for d, e in r.exits.items() if e.visible} <= shown <= set(r.exits)
        fit = [k for k in cands if fits(k)]
        if not fit:
            base = getattr(self, "_dark_from", None) or cands
            seen, frontier = set(base), list(base)
            fit = [k for k in base if fits(k)]
            for _ in range(2):
                nxt = []
                for k in frontier:
                    r = w.room(k)
                    for ex in (r.exits.values() if r else []):
                        if ex.to and ex.to not in seen:
                            seen.add(ex.to)
                            nxt.append(ex.to)
                            if fits(ex.to):
                                fit.append(ex.to)
                frontier = nxt
        if fit and fit != cands:
            self.candidates = fit[:40]

    # ------------------------------------------------------------ room display
    def _room_display(self, exits_line: str):
        block = self._block
        self._block = []
        exits_text = EXITS_RE.match(exits_line).group(1)
        shown, closed = set(), set()
        if "none" not in exits_text.lower():
            for part in _split_list(exits_text):
                w = part.split()[-1] if part.split() else ""
                d = norm_dir(EXIT_WORD_DIRS.get(w.lower(), w))   # 'secret passage below' = down (0.8.202)
                if d:
                    shown.add(d)
                    if re.search(r"\b(?:closed|locked)\b", part, re.I):
                        closed.add(d)
        self._closed_now = closed
        # collect Also here / You notice (may wrap onto several lines)
        monsters, players, items = [], [], []
        name, name_idx = None, -1
        joined = []
        for segs, text in block:
            if joined and not joined[-1][1].rstrip().endswith(".") and \
                    (joined[-1][1].lower().lstrip().startswith(("also here", "you notice"))) and text.strip():
                joined[-1] = (joined[-1][0] + segs, joined[-1][1] + " " + text.strip())
            else:
                joined.append((segs, text))
        for i, (segs, text) in enumerate(joined):
            m = ALSO_RE.match(text)
            if m:
                for who in _split_list(m.group(1)):
                    who = who.rstrip("*").strip()          # "Deacon*" = a party member
                    # 'Bob(Hidden)', 'giant rat (Charmed)': the name without the tag (0.8.202)
                    who = re.sub(r"(?<=\S)\s*\([A-Za-z ]+\)$", "", who).rstrip("*").strip()
                    rec = self.world.identify_monster(who)
                    if rec:
                        monsters.append((who, rec))
                    elif who[:1].isupper():
                        players.append(who)
                    else:
                        monsters.append((who, None))
                continue
            m = NOTICE_RE.match(text)
            if m:
                items = parse_item_list(m.group(1))
        # room name: nearest line above the exits that is a known MME room name;
        # prefer bright-cyan lines (MajorMUD colours room names that way)
        for i in range(len(joined) - 1, -1, -1):
            segs, text = joined[i]
            t = text.strip()
            if not t or ALSO_RE.match(text) or NOTICE_RE.match(text):
                continue
            cyan = any(st.fg == 6 and st.bold for s, st in segs if s.strip())
            if self.world.is_room_name(t) and (cyan or name is None):
                name, name_idx = t, i
                if cyan:
                    break
        if name is None and any(DARK_RE.search(t) for _sg, t in joined):
            # "The room is very dark - you can't see anything" + exits: the dark arrival already moved us
            kind = getattr(self, "_dark_kind", "peek")
            view = RoomView("(blind)" if self.globe_on() else "(dark)", shown, monsters, items, players, time.time())
            if kind == "peek":
                # (bug hunt 12-06: a peek into a dark room isn't where we are — it replaced our room's view and its
                # monster list)
                self.peek_view = view
                for cb in self.on_peek:
                    cb(view)
                return
            self._dark_exits(shown)
            v0 = self.view
            # (merged_review 12-06: only our own look — a display nobody asked for (a teleport, a fear run, a summon)
            #  is another dark room, and the old one's monsters stuck to it at every look after)
            if kind == "look" and v0 is not None and v0.name in ("(dark)", "(blind)") and not monsters:
                # still in the same dark room: keep the monsters we can't see but know are here (they attacked us
                # or the party went for them) — Enter mid-fight dropped them every look (bug hunt 12-06)
                view.monsters = list(v0.monsters)
            arr = getattr(self, "_step_arrivals", None)
            if arr and kind != "look":
                have = {sh.lower() for sh, _r in view.monsters}
                for nm, rec, at in arr:
                    if time.time() - at < 4 and nm.lower() not in have:
                        view.monsters = list(view.monsters) + [(nm, rec)]
                        have.add(nm.lower())
                self._step_arrivals = []
            self.view = view
            self.view_seq += 1
            self._emit_room()
            return
        if name is None:
            # a bright-cyan line is the room's title even when the map doesn't know the name (gang houses on Omni:
            # the description under the title was taken for the name)
            for segs, text in reversed(joined):
                t = text.strip()
                if t and not ALSO_RE.match(text) and not NOTICE_RE.match(text) and len(t) < 60 \
                        and any(st.fg == 6 and st.bold for s, st in segs if s.strip()):
                    name = t
                    break
        self._title_guess = name is None
        if name is None:
            # unknown room: still record the view but can't place it
            for segs, text in reversed(joined):
                if text.strip() and not ALSO_RE.match(text) and not NOTICE_RE.match(text):
                    name = text.strip()
                    break
        view = RoomView(name or "?", shown, monsters, items, players, time.time(), closed)
        entry = self._pick_display_entry(name or "", shown)
        if entry and entry[0] == "peek":
            # looking into the next room: keep it apart, it isn't where we are
            self.peek_view = view
            for cb in self.on_peek:
                cb(view)
            return
        self.view = view
        self.view_seq += 1
        if self._need_refresh and entry and entry[0] in ("look", "move"):
            # (Dan, 12-10: "everything MudPilot does should happen as fast as possible") the look a kill / Combat Off
            # asked for: any look or move answer read after that line is newer than it — no second Enter
            self.need_refresh = False
        elif self._need_refresh and not entry and time.time() - getattr(self, "_need_refresh_at", 0) < 3:
            # the room the board prints by itself right after a kill (Paradigm, ~0.2 s later): newer too
            self.need_refresh = False
        if getattr(self, "_arrive_refresh", False):
            self.need_refresh = False                # the arrival came before this display: it's already in it
        self._locate(entry, name or "", shown)
        self._resolve_monsters(view)
        self._emit_room()

    def _resolve_monsters(self, view):
        """pMUD: several MME monsters share a name (zombie 70 vs 500 exp) — once we know the room, take the one
        that lives here (its lair list), else one that lairs on this map."""
        w = self.world
        if not getattr(w, "dup_names", None) or not view.monsters:
            return
        cands = list(self.candidates or [])
        room = cands[0] if len(cands) == 1 else None
        mp = cands[0][0] if cands and all(c[0] == cands[0][0] for c in cands) else None
        if room is None and mp is None:
            return
        out = []
        for who, rec in view.monsters:
            if rec and rec["name"].lower() in w.dup_names:
                rec = w.identify_monster(who, room=room, map_=mp) or rec
            out.append((who, rec))
        r = w.rooms.get(room) if room else None
        try:
            npc = int(r.npc or 0) if r else 0
        except (TypeError, ValueError):
            npc = 0
        idx = [i for i, (_who, rec) in enumerate(out) if npc and rec and rec.get("num") == npc]
        if len(idx) > 1:
            # 0.8.227.10 (Dan, the Wooden Hut's two Enigma Lords): a room has one placed NPC — the others sharing its
            # name are its twin (#921, summoned when the 3-HP friendly #755 is hit), not more of the NPC. The last
            # one listed stays the NPC (the game lists the newcomer first)
            alts = [a for a in w.dup_names.get((out[idx[0]][1].get("name") or "").lower(), []) if a.get("num") != npc]
            if alts:
                other = max(alts, key=lambda a: (a.get("in_game") or 0, a.get("exp") or 0))
                for i in idx[:-1]:
                    out[i] = (out[i][0], other)
        view.monsters = out

    def _predict(self, cands, move):
        out = []
        for c in cands:
            if norm_dir(str(move)) and str(move) in DIRS:
                n = self.world.neighbor(c, move)
            else:
                n = None
                r = self.world.room(c)
                for ex in (r.exits.values() if r else []):
                    if ex.accepts(str(move)):
                        # (every exit that takes it, not just the last: 2/2519's two 'go alley' exits — loopsA LA4)
                        if ex.to and ex.to not in out:
                            out.append(ex.to)
            if n and n not in out:
                out.append(n)
        return out

    def _moved_in(self, key):
        """0.8.223 (Dan, m1018 #2b): our own move landed in another room. Moving away ends the fight, but the game
        (the practice server at least) doesn't always print *Combat Off* — a stale 'in combat' ran the run check over
        and over with nothing hitting (81 runs in 4 minutes). Cleared here when nothing's in the new room; with
        monsters here the bot clears it a few seconds on if none of them hits us (Automation._stale_combat)."""
        self.moved_at = (key, time.time())
        if self.in_combat and not (self.view and self.view.monsters):
            self.in_combat = False
            self._event("combat", False)

    def _locate(self, entry, name, shown):
        if entry and entry[0] == "move" and norm_dir(str(entry[1] or "")):
            # (report 12-26, a ninja: 'hide' in the worm's room, 'e' out, a sneak that failed silently, 'w' back in
            #  without "Sneaking..." — and 'bs cave worm', as if still hidden. Leaving the room ends the hide)
            self.hidden_room = None
        if entry and entry[0] == "move" and getattr(self, "_sneak_move", False):
            self._sneak_move = False
            if self.sneaking and not getattr(self, "_sneak_banner", True) and norm_dir(str(entry[1] or "")):
                self.sneaking = False             # a normal move that arrived without "Sneaking..." = sneak lost
        w = self.world
        prev = list(self.candidates)
        if entry and entry[0] == "peek":
            return  # looking into an adjacent room doesn't move us
        rr = getattr(self, "_resume_room", None)
        if rr:
            # the room we were in when MudPilot closed for a restart (control.py resume.json): the first room shown
            # after logging back in is that one if it matches — look-alikes next door don't count
            self._resume_room = None
            if time.time() - rr[1] < 900 and not prev and (not entry or entry[0] == "look") \
                    and w.room(rr[0]) is not None and w.match_room(rr[0], name, shown):
                self.candidates = [rr[0]]
                self.history.append(rr[0])
                return
        if entry and entry[0] == "move":
            # typed ahead ('n n e e n' faster than the game answers): each move goes from where the one
            # before it landed — not from where we were when it was typed
            pred = [k for k in self._predict(prev, entry[1]) if w.match_room(k, name, shown)] if prev else []
            if not pred and entry[2]:
                pred = [k for k in self._predict(entry[2], entry[1]) if w.match_room(k, name, shown)]
            title = not getattr(self, "_title_guess", False)   # (a description line isn't the room's name)
            if not pred and title and len(prev) == 1 and getattr(w, "named_rooms", None):
                # (bug hunt 12-20) the one way on is a room MME has no name for, which took a wrong name once (a step
                # while the tracker was a room off): exits fit — it's this room, under the name the game shows now
                raw = self._predict(prev, entry[1])
                if len(raw) == 1 and raw[0] in w.named_rooms and w.match_room(raw[0], w.rooms[raw[0]].name, shown) \
                        and w.name_room(raw[0], name):
                    pred = raw
            if pred:
                if len(pred) == 1 and title:
                    try:
                        w.name_room(pred[0], name)        # (a nameless map room: it's called what the game says)
                    except Exception:
                        pass
                self.candidates = self._narrow(pred, prev)
                self.steps_walked += 1
                if not prev or pred[0] not in prev:
                    self._moved_in(pred[0])
                self.history.append(pred[0])
                return
        # look / unexpected display / failed prediction: did we stay put?
        stay = [k for k in prev if w.match_room(k, name, shown)]
        if stay and entry and entry[0] == "move" and self._before_echo(entry):
            # (hunt 12-20 roomid_twins: Omniverse shows the room again by itself now and then — omniv1 12-20 00:00:44,
            #  Dragon Nest 7/1371 shown just after step 14's 'se' went out, before the board echoed 'se'. Read as the
            #  move's answer it 'stayed', the loop "Resynced to step 14/19" and sent 'se' twice. Still waiting for it)
            self.pending.appendleft(entry)
            self.candidates = stay
            return
        if stay and not entry:
            # (0.8.201, bug hunt: a room shown with nothing asked for — a summon, a teleport trap, being dragged —
            # into a look-alike next door (the Rocky Trail chains) read as "never moved". Keep both: here, and the
            # look-alikes one step away; the next room that tells them apart picks one)
            step = self._near(prev, set(w.candidates(name, shown)), 1)
            self.candidates = stay + [k for k in step if k not in stay]
            return
        if stay and entry[0] == "look":
            self.candidates = stay
            return
        glob = w.candidates(name, shown)
        if not glob:
            glob = [k for k in w.by_name.get(name.lower(), [])]  # exits mismatch: name only
        if not glob:
            self.candidates = []
            return
        if stay:
            self.candidates = stay
            return
        unique = len(glob) == 1
        if len(glob) > 1 and prev:
            near = self._near(prev, set(glob), 4)
            if near:
                glob = near
        self.candidates = self._narrow(glob, prev)[:500]
        if len(self.candidates) == 1:
            self.history.append(self.candidates[0])
            lr = getattr(self, "_last_raw", None)
            if not entry and lr and lr[0] and time.time() - lr[1] < 5 and len(lr[2]) == 1 \
                    and time.time() - (getattr(self, "_sys_sent", 0) or 0) > 20 and lr[2][0] != self.candidates[0] \
                    and len(prev) == 1 and prev[0] == lr[2][0] and unique \
                    and not self.world.look_alike(lr[2][0]):
                # (only when both ends are rooms nothing else looks like — in the pyramid a guess between
                # twins once 'learned' that asking the sphinx in a dead end teleports you)
                # you typed something and ended up somewhere MME has no exit to: learn the way
                self._last_raw = None
                for cb in getattr(self, "on_learn", []):
                    cb(lr[2][0], lr[0], self.candidates[0])

    def _narrow(self, cands, prev):
        """Look-alike rooms (48 'Rocky Trail's): keep the one(s) the evidence points at — pMUD's tie-breaks.
        1. an exit back to the room we were sure of a moment ago;  2. the monsters standing here are ones
        MME says live in that room (its lair list / NPC). Never narrows to nothing."""
        if len(cands) < 2:
            return list(cands)
        w = self.world
        out = list(cands)
        if len(prev) == 1:
            back = [c for c in out if any(ex.to == prev[0] for ex in (w.room(c).exits.values() if w.room(c) else []))]
            if back and len(back) < len(out):
                out = back
        v = self.view
        if v and v.closed and len(out) > 1:
            # a closed / locked door on screen: keep the look-alikes that have a door that way (pMUD)
            doors = [c for c in out if all((w.room(c).exits.get(d) is not None and
                                            w.room(c).exits[d].kind in ("door", "key")) for d in v.closed if w.room(c))]
            if doors and len(doors) < len(out):
                out = doors
        if len(out) > 1 and not prev:
            lr = getattr(self, "last_known", None)       # where you were when MudPilot last closed
            if lr in out:
                out = [lr]
        nums = {rec["num"] for _sh, rec in (v.monsters if v else []) if rec and rec.get("num") is not None}
        if nums and len(out) > 1:
            def lives_here(c):
                r = w.room(c)
                if not r:
                    return False
                ids = {int(x) for x in re.findall(r"\d+", (r.lair or "").split(":")[-1])} if r.lair else set()
                try:
                    ids.add(int(r.npc or 0))
                except (TypeError, ValueError):
                    pass
                return bool(ids & nums)
            fit = [c for c in out if lives_here(c)]
            if fit and len(fit) < len(out):
                out = fit
        return out

    def _near(self, origins, targets, depth):
        """Rooms in `targets` reachable from any origin within `depth` steps."""
        seen = set(origins)
        frontier = list(origins)
        hits = []
        for _ in range(depth):
            nxt = []
            for c in frontier:
                r = self.world.room(c)
                if not r:
                    continue
                for ex in r.exits.values():
                    if ex.to not in seen:
                        seen.add(ex.to)
                        nxt.append(ex.to)
                        if ex.to in targets:
                            hits.append(ex.to)
            if hits:
                return hits
            frontier = nxt
        return hits
