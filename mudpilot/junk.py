"""The usual junk: dropped by default, never picked up (0.8.227.17, Dan: "all stones to be default drop … any crimson
scale shit, blackwood cudgel, arlysian rod, most the shit from blackwood or bloodwood chests that's useless to our 6
characters"). Settings → Loot → "Drop the usual junk". A character's own item rule for one of these ('diamond: get')
wins over this list. From MME's great blackwood / smoking blackwood / bloodwood chest loot tables."""

STONES = (
    "agate stone", "amethyst stone", "aquamarine stone", "azurite stone", "black opal", "bloodstone",
    "carnelian stone", "diamond", "emerald", "fire opal", "garnet", "hematite stone", "moonstone", "obsidian stone",
    "onyx stone", "opal", "opaline crystal", "pearl", "piece of amber", "piece of crystal", "piece of jade", "ruby",
    "sapphire", "topaz stone",
)

CRIMSON_SCALE = (
    "crimson helm", "crimson scale gauntlets", "crimson scalemail leggings", "crimson scalemail tunic",
)

CHEST_JUNK = (
    "blackwood cudgel", "arlysian rod", "arlysian dagger", "iron wand", "blackwood harp", "bone club", "bone ring",
    "vorpal hatchet", "templar greatsword", "cruel bone greatsword", "longsword", "serpent staff", "runed longbow",
    "wicked bone scythe", "gargantuan stone maul", "jewel-encrusted warhammer", "ruby staff",
    "serrated spiked shield", "battered chainmail hauberk", "brown leather boots", "silver bracelet",
    "trollskin boots", "diamond-encrusted bracelet", "amber pearl earrings",
)

DEFAULT_DROPS = frozenset(STONES + CRIMSON_SCALE + CHEST_JUNK)


def is_junk(name: str) -> bool:
    n = (name or "").strip().lower()
    return n in DEFAULT_DROPS or n.rstrip("s") in DEFAULT_DROPS
