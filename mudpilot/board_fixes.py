"""Ways through places MME's map gets wrong, from players who've walked them.

A *segment* is a fixed run of moves that must be walked as written (MME has shortcuts through doors that never
open). Any route that passes through a segment's rooms toward its end is made to follow it. A segment is only
used on a map where every one of its moves exists, so another board's MME data is never bent by it.

A *task* is something to do in a room before the route can go on (kill the floating key, pick up its key)."""
from __future__ import annotations

SEGMENTS = [
    {
        # Dan, 2026-10-27: the only way across level 3 of the Great Pyramid. MME's shortcuts (east from 12/2045,
        # south from 12/2048, east from 12/2044…) go through doors that never open from that side.
        "name": "Great Pyramid level 3 (golden lion key)",
        "start": (12, 2002),
        "moves": ["S", "E", "S", "S", "E", "E", "E", "E", "E", "N", "W", "N", "N", "W", "W",   # → 12/2005
                  "E", "S", "W", "W", "S", "E", "U"],                                          # → 12/2052
        "pre": {17: ["use lion key w"]},          # the key door west of 12/2034
        "key": 1175,                              # golden lion key
        "key_from": 15,                           # moves from here on need the key (it's got in 12/2005)
    },
    {
        # pMUD's Level 4 maze (Spell FOURTEEN). It comes back through 12/2052, so the right way on can't be told
        # from the room alone: progress through it is remembered (note_move) and a replan carries on from there.
        "name": "Great Pyramid level 4 maze",
        "start": (12, 2052),
        "moves": ["W", "W", "N", "N", "N", "N", "E", "E", "S", "W", "S", "S", "E", "S",     # back to 12/2052
                  "E", "E", "N", "N", "N", "W", "S", "U"],                                # → 12/2077
    },
]

# pMUD: of the pyramid's '[1000 picklocks/strength]' doors only these open by themselves (on a timer). The
# rest of them on levels 3-5 never open for us — except the ones on a walked-for-real segment above.
TIMED_DOORS = {((12, 2004), "N"), ((12, 2017), "E"), ((12, 2022), "S"), ((12, 2032), "S")}
SHUT_ZONE = (12, 2002, 2085)          # map, first and last room where the other 1000-doors count as shut

# exit commands MME's text gets wrong (pMUD's answers)
# Paradigm changed the top sphinx's answer: stock MajorMUD (and pMUD) say 'time', Paradigm's is 'E' (Dan: capital
# matters). MME's text has it lower-case.
EXIT_ACTIONS = {((12, 2085), "U"): ["ask sphinx E"]}

# doors a command in their own room opens with an item: (room, dir) → (room name has, commands, item, tries).
# 0.8.223 (m12 #3): the warehouse door 1/1104 N ('[1000 picklocks/strength]', 18 rooms behind it, the 2/26 boss lair
# among them) opens with 'use crowbar' (MME's own textblock 287: checkitem 570, a strength test, remoteaction 1104).
# MME keeps the door's action with no command, so it read as a door nothing opens. The strength test can fail: a few
# tries. MME's data, not a Paradigm quirk: every board where the room fits.
# 0.8.227.89 (a player's report, 12-11): the Ancient Darkwood Tree's west door to Morukai, 9/1423 W ('[1000
# picklocks/strength]'), opens when you ask the shadow guards about Orfeo ("You may pass.") — MME's talk text for them
# (textblock 1424 'Orfeo') has no action, so the walk stood there sending 'open west' ("The door is locked.").
# No item: None.
DOOR_ACTIONS = {((1, 1104), "N"): ("warehouse door", ["use crowbar"], 570, 4),
                ((9, 1423), "W"): ("ancient darkwood tree", ["ask shadow orfeo"], None, 2)}


def _door_actions(world):
    for (room, d), (name, cmds, item, tries) in DOOR_ACTIONS.items():
        r = world.rooms.get(room)
        e = r.exits.get(d) if r and name in (r.name or "").lower() else None
        if e is None or e.kind != "door":
            continue
        if not e.actions:
            e.add_action({"n": 1})
        for a in e.actions:
            a.update({"cmds": list(cmds), "item": item, "room_cmd": True, "tries": tries})

# quest NPCs left alone in their own room: room → (room name has, the NPC's monster number).
# Dan, 2026-11-27: the Wooden Hut's friendly Enigma Lord (#755: 3 HP, 0 exp) dies to one hit and summons the hostile
# one (#921, same name, 2M exp, 3,800 HP). The hostile one is fought; the friendly one is never attacked or caught in
# an area spell — even after its twin hit us under the same name — so you can talk to him yourself (Dan: "I'd rather
# just ask him what I need to ask him manually"). Checked against the room's name and NPC, so another board's map
# isn't touched.
QUEST_NPCS = {(17, 2586): ("wooden hut", 755)}


def quest_npc(world, room):
    """(room name has, NPC number) for a protected quest NPC's room on this map, else None."""
    t = QUEST_NPCS.get(tuple(room)) if room else None
    r = world.rooms.get(tuple(room)) if t else None
    if not r or t[0] not in (r.name or "").lower():
        return None
    try:
        if int(r.npc or 0) != t[1]:
            return None
    except (TypeError, ValueError):
        return None
    return t


# items a party never routes on: Dan, 2026-10-28 — the amber talisman way into Dark-Elf City has you jumping
# roofs, likely to fall and break up the party; the Fungus Tunnel way needs no talisman
PARTY_SPLIT_ITEMS = ("amber talisman",)

# ways players prefer: a route that goes into `into` from outside goes through `via` first, if that's at most `slack`
# times as long (+20 rooms). Only on a board where both rooms carry these names.
# Dan, 2026-10-28: Dark-Elf City through the Fungus Tunnel (7/1405) — the planner's Dragon's Teeth Hills way
# was ~10 rooms shorter, but he wants this one.
# Farm rounds for an item, by its name (Dan 12-24: "when farming saracen heads, just the 3 spawns — the entrance hall is
# a nasty room for people doing saracen quest"): only these rooms, each checked by its room name
FARM_ROOMS = {"saracen head": [((12, 2090), "Living Quarters"), ((12, 2091), "Living Quarters"),
                               ((12, 2092), "Living Quarters")]}


def farm_rooms(world, item_name):
    """The fixed farm round for an item, or None (a board whose rooms don't match)."""
    want = FARM_ROOMS.get((item_name or "").lower())
    if not want:
        return None
    out = []
    for key, nm in want:
        r = world.room(key)
        if not r or (r.name or "") != nm:
            return None
        out.append(key)
    return out


VIA = [{"name": "Dark-Elf City via the Fungus Tunnel", "via": (7, 1405), "via_name": "fungus tunnel",
        "into": (8, 44), "into_name": "black cave", "slack": 1.25}]


def prefer_via(world, start, route, route_fn):
    """Re-route through a preferred room (VIA). route_fn(a, b) plans a leg. The route (possibly unchanged)."""
    for v in VIA:
        vr, ir = world.rooms.get(v["via"]), world.rooms.get(v["into"])
        if not vr or not ir or v["via_name"] not in vr.name.lower() or v["into_name"] not in ir.name.lower():
            continue
        if start == v["via"] or not any(ex.to == v["into"] for ex in route) or any(ex.to == v["via"] for ex in route):
            continue
        goal = route[-1].to
        a = route_fn(start, v["via"])
        b = route_fn(v["via"], goal) if a is not None else None
        if a is None or b is None or not any(ex.to == v["into"] for ex in b):
            continue
        if len(a) + len(b) <= len(route) * v["slack"] + 20:
            return a + b
    return route


# exits MME doesn't have: (room, dir) → (to, raw MME-style suffix, item every walker uses up on the way)
# Dan, 2026-10-28: into the Necromancer's catacombs — drink a potion of levitation in Mossy Cave, Waterfall
ADD_EXITS = {((3, 1), "U"): ((9, 1009), "(Text: use potion of levitation)", 992)}
# the ones that are the plain game's, not Paradigm's: added on any board whose map has these rooms by these names
# (Dan, 12-13: Miserable on another BBS's stock map — "No walkable route… MME's map has no way into that area" to the
# Necromancer, because the levitation step was only added on Paradigm)
STOCK_EXITS = {((3, 1), "U"): ("Mossy Cave, Waterfall", "Waterfall, Dirt Path")}

# Gang houses on stock-map boards (Dan, 12-21, Omni): MME's map has these rooms with their exits but no name, so their
# MegaMUD code starts '000' and a Rooms.md entry with no number ('Entrance Black House Room', code 57800814) matched
# nothing — the houses never showed in the Goto list. Stock MajorMUD numbers (Paradigm's Rooms.md names them); used
# only when the board's room has no name and the exits part of its code (the last 5) matches the entry's.
BLANK_ROOMS = {
    "entrance black house room": (15, 933), "entrance blue house room": (15, 947),
    "entrance brass house room": (6, 3427), "entrance bronze house room": (6, 3450),
    "entrance copper house room": (6, 568), "entrance gold house room": (15, 862),
    "entrance green house room": (15, 923), "entrance iron house room": (6, 569),
    "entrance orange house room": (15, 874), "entrance red house room": (15, 903),
    "entrance silver house room": (15, 909), "entrance violet house room": (15, 891),
    "entrance white house room": (15, 850), "entrance yellow house room": (15, 882),
    "main road shop, black house": (15, 979), "main road shop, blue house": (15, 978),
    "main road shop, brass house": (6, 3473), "main road shop, bronze house": (6, 3475),
    "main road shop, copper house": (6, 3476), "main road shop, gold house": (15, 981),
    "main road shop, green house": (15, 976), "main road shop, iron house": (6, 3474),
    "main road shop, orange house": (15, 974), "main road shop, red house": (15, 973),
    "main road shop, silver house": (15, 980), "main road shop, violet house": (15, 977),
    "main road shop, white house": (15, 982), "main road shop, yellow house": (15, 975),
}

# rooms nobody attacks in, walking or following (Dan, 2026-12-08): the jungle's snake pit, Abandoned Temple hallway —
# it spawns up to 3 snakes a round, you'll never clear it, and every walk to the far side has to go through. Run
# straight through; fight only when you can't move or a party member is held. Clearing what follows you out is fine.
# (room, its MME name — so another board's map with the same numbers isn't caught)
NO_ATTACK_ROOMS = {(16, n): "Abandoned Temple, Hallway" for n in range(1406, 1411)}

# monsters spells don't touch, whatever MME's numbers say: melee only unless you've set a spell for it yourself
# (Game Data → Monsters). Dan, 2026-12-08: the snake pit's jeweled vipers are immune to magic.
MELEE_ONLY = {"jeweled viper"}

# monsters nobody attacks at all, in the pit or out of it — only when someone's pinned or a party member is held
# (Dan, 2026-12-08: "ideally not killing jeweled vipers at all unless someone is pinned and it's necessary")
LEAVE_ALONE = {"jeweled viper"}

PROGRESS_SECS = 900                   # forget how far through a segment we were after this long

TASKS = {
    (12, 2005): {
        "what": "get the golden lion key",
        "item": 1175, "item_name": "golden lion key", "get": "get golden lion key",
        "monster": "floating key", "melee": True,
        # it drops the key and is gone — miss it (it's whisked off to the desert) and stepping out and back
        # brings the floating key back
        "respawn": ["E", "W"],
    },
}


def is_paradigm(world, realm=None) -> bool:
    """These fixes were walked on Paradigm (pMUD): the board plays by Paradigm's rules (lair_camp.realm_of says so)
    or its MME data is Paradigm's ('data-Paradigm-1.9.1.mdb'). Stock shares the room numbers, so 'the rooms fit'
    alone applied them everywhere (0.8.201, bug hunt)."""
    return realm == "paradigm" or "paradigm" in str(getattr(world, "source", "") or "").lower()


# the wording an item's exit action really takes, on every board: MME lists 'use fork west, use titanium fork west,
# aim fork west' for the Catacombs walls; only 'aim fork west' does it (Dan, 12-13, tried them all)
ITEM_VERBS = {983: "aim"}       # titanium fork


def _item_verbs(world):
    for r in world.rooms.values():
        for e in r.exits.values():
            for a in (getattr(e, "actions", None) or []):
                v = ITEM_VERBS.get(a.get("item"))
                cm = a.get("cmds") or []
                if v and cm and not cm[0].lower().startswith(v + " "):
                    pref = [c for c in cm if c.lower().startswith(v + " ")]
                    if pref:
                        a["cmds"] = pref + [c for c in cm if c not in pref]


# Quest runs that need items from monsters' deaths (3rd neutral: Kai Master → Storm Spirit, gemstone juggernaut →
# Heartstone, efreeti → Eternal Fire): those kills go first, before anything you'd lose by dying, and these first of
# all (Dan 12-25: "I would like kai master to be the first boss it kills since that's the one most likely to go bad —
# if you die with the items on you they poof and you're starting over on a 3 hour regen")
KILL_FIRST = ("kai master",)
# an NPC you can only ask wearing something (mudinfo, 3rd neutral: "wear gnomish fish-helm when going to the water
# spirit") — by item name: the item asked for → the item to fetch and wear first
ASK_WEARING = {"ice tear": "gnomish fish-helm"}

# (Dan 12-25: "The moat in Dark-Elf City — it should just run or sneak past everything. You gobble dirty water and take
#  damage the whole time, in addition to drowning if you're not fast enough, so that area shouldn't be a fight area
#  unless you're looping.") Rooms by name that count as deadly (run past everything, never stop) while travelling.
# (report 12-29: the trip to the castle goes 8/633 down through the Rancid Underwater Passage, 8/631-632 — the same
#  dirty water, MME room spell 453, ~20 serpents. Not on the list, the party stood there waiting and fought)
RUN_THROUGH_ROOMS = {"black moat", "rancid underwater passage"}

# (Dan 12-25: "not need a raft to go from the pier to Island Beach Landing — it's 1 room on the water, not worth getting
#  a raft for") water rooms you just swim through: their room spell (Stock: 753, up to 20 damage) is dropped, so no
#  raft errand, no raft check, no detour. Checked by name so another board's room with that number is left alone.
NO_RAFT_ROOMS = {(1, 2342): "The Silver River, Silvermere Docks"}


def _no_raft_rooms(world):
    rs = getattr(world, "room_spells", None)
    if not rs:
        return
    for k, name in NO_RAFT_ROOMS.items():
        r = world.rooms.get(k)
        if r is not None and (r.name or "") == name and k in rs:
            del rs[k]
            for c in ("_room_top_dmg", "_hc"):
                (world.__dict__.get(c) or {}).pop(k, None)


def apply(world, realm=None) -> int:
    """Check each segment against this map; keep the ones that fit. Returns how many apply.
    realm: lair_camp.realm_of(session) — not Paradigm (and not Paradigm's MME data): nothing applies."""
    world.paradigm = is_paradigm(world, realm)
    _door_actions(world)
    _item_verbs(world)
    _no_raft_rooms(world)
    if not world.paradigm:
        world.segments, world.room_tasks, world.seg_progress = [], {}, {}
        world.segment_exits, world.shut_doors, world.carry_exits = set(), set(), {}
        world.timed_doors = set()
        _add_exits(world, stock_only=True)
        return 0
    ok = []
    for seg in SEGMENTS:
        cur = tuple(seg["start"])
        nodes, exits = [cur], []
        good = cur in world.rooms
        for mv in seg["moves"]:
            r = world.rooms.get(cur)
            ex = r.exits.get(mv) if r else None
            if ex is None:
                good = False
                break
            exits.append(ex)
            cur = ex.to
            nodes.append(cur)
        if good:
            ok.append({**seg, "nodes": nodes, "exits": exits})
    world.segments = ok
    world.room_tasks = {k: v for k, v in TASKS.items() if k in world.rooms} if ok else {}
    world.seg_progress = {}
    # 1000-strength doors that never open: shut for routing (timed ones and walked segments excepted)
    opens = {id(e) for seg in ok for e in seg["exits"]}
    world.segment_exits = set(opens)
    for room, d in TIMED_DOORS:
        e = (world.rooms.get(room).exits.get(d) if world.rooms.get(room) else None)
        if e is not None:
            opens.add(id(e))
    world.timed_doors = opens - world.segment_exits     # they open by themselves: not "nobody can open it" (0.8.201)
    mp, lo, hi = SHUT_ZONE
    world.shut_doors = {id(e) for (m, n), r in world.rooms.items() if m == mp and lo <= n <= hi
                        for e in r.exits.values()
                        if e.kind == "door" and "1000 picklocks" in (e.etype or "").lower() and id(e) not in opens}
    world.carry_exits = {}
    _add_exits(world)
    for (room, d), cmds in EXIT_ACTIONS.items():
        e = world.rooms.get(room).exits.get(d) if world.rooms.get(room) else None
        for a in (getattr(e, "actions", None) or []):
            a["cmds"] = list(cmds)
    return len(ok)


def _add_exits(world, stock_only=False):
    """ADD_EXITS onto this map. stock_only (not Paradigm): only STOCK_EXITS, and only where both rooms carry the
    names they have in the plain game's map."""
    from .worlddb import parse_exit
    for (room, d), (to, raw, item) in ADD_EXITS.items():
        r = world.rooms.get(room)
        if r is None or to not in world.rooms:
            continue
        if stock_only:
            names = STOCK_EXITS.get((room, d))
            if not names or (r.name, world.rooms[to].name) != names:
                continue
        e = r.exits.get(d)
        if e is None:
            e = r.exits[d] = parse_exit(d, f"{to[0]}/{to[1]} {raw}")
            from .worlddb import exits_changed
            exits_changed()
        if e is not None and e.to == to and item:
            world.carry_exits[id(e)] = item


def note_move(world, frm, to):
    """We walked frm → to: if that's a step of a segment, remember how far along it we are (a room the segment
    passes twice, like 12/2052 in the level 4 maze, then means 'the second time')."""
    import time
    for seg in getattr(world, "segments", None) or []:
        sn = seg["nodes"]
        steps = [p for p in range(len(sn) - 1) if sn[p] == frm and sn[p + 1] == to]
        if not steps:
            if to == sn[0] and frm not in sn:
                world.seg_progress.pop(seg["name"], None)   # (re)entering from outside: start over
            continue
        prog = _progress(world, seg)
        later = [p for p in steps if p >= prog - 1]
        world.seg_progress[seg["name"]] = ((later or steps)[0] + 1, time.time())


def _progress(world, seg) -> int:
    import time
    p, t = (getattr(world, "seg_progress", None) or {}).get(seg["name"], (0, 0))
    return p if time.time() - t < PROGRESS_SECS else 0


def splice(world, start, steps, have=None):
    """A route (list of exits from start) that crosses a segment toward its end follows the segment instead."""
    segs = getattr(world, "segments", None)
    if not segs or steps is None:
        return steps
    nodes = [tuple(start)] + [e.to for e in steps]
    for seg in segs:
        sn = seg["nodes"]
        tgt = nodes[-1]
        if tgt in sn[1:-1]:
            # going to a room inside the segment (the floating key's 12/2005): along the segment too
            pt = max(p for p, k in enumerate(sn) if k == tgt) if have and seg.get("key") in have else \
                min(p for p, k in enumerate(sn) if k == tgt)
            for i, k in enumerate(nodes[:-1]):
                pos = [p for p, kk in enumerate(sn) if kk == k and p < pt]
                if pos:
                    return list(steps[:i]) + list(seg["exits"][pos[0]:pt])
    for seg in segs:
        end = seg["nodes"][-1]
        if end not in nodes:
            continue
        j = nodes.index(end)
        have_key = bool(have and seg.get("key") in have)
        for i in range(j):
            if nodes[i] not in seg["nodes"]:
                continue
            pos = [p for p, k in enumerate(seg["nodes"][:-1]) if k == nodes[i]]
            prog = _progress(world, seg)
            pos = [p for p in pos if p >= prog] or pos      # a room it passes twice: carry on, don't start over
            if have_key:
                later = [p for p in pos if p >= seg.get("key_from", 0)]
                pos = later or pos
            p = pos[0]
            return list(steps[:i]) + list(seg["exits"][p:]) + list(steps[j:])
    return steps


def pre_for(world, room, ex):
    """Extra commands a segment wants before this exit ('use lion key w')."""
    for seg in getattr(world, "segments", None) or []:
        for p, e in enumerate(seg["exits"]):
            if e is ex and seg["nodes"][p] == room:
                return list(seg.get("pre", {}).get(p, []))
    return []
