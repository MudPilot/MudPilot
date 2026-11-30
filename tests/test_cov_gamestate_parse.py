"""Coverage (bug hunt 2026-11-29): gamestate's line helpers — leading_prompts (chat-quoted prompts aren't yours),
worn_list / wielded, parse_item_list ('rope and grapple' stays one item), coin_kind — and the 'spells' listing
(duplicates dropped, an empty list, the list ending on the prompt)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot.worlddb import WorldDB
from mudpilot.ansi import Style
from mudpilot import gamestate as gs
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

lp = gs.leading_prompts
check("two prompts at the start", [m.group(1) for m in lp("[HP=684/MA=473]:[HP=680/MA=470]:")] == ["684", "680"])
check("prompt chain with (Resting) gaps", len(lp("[HP=10/MA=5]: (Resting) [HP=11/MA=5]: (Resting) X telepaths: @ok")) == 2)
check("quoted prompt in chat = none", lp("Vel gossips: [HP=5/MA=0]:") == [])
check("prompt glued after game text counts", [m.group(1) for m in lp("Sneaking...[HP=684]:")] == ["684"])
check("no-mana class resting inside brackets", lp("[HP=91 (Resting) ]:")[0].group("rin") is not None)
check("empty line", lp("") == [])
check("negative HP", lp("[HP=-5/MA=0]:")[0].group(1) == "-5")

c = "You are carrying 3 gold crowns, skull mask (Face), vortex staff (Weapon Hand), rope and grapple, an orb (Worn)."
wl = gs.worn_list(c)
check(f"worn_list ({wl})", ("skull mask", "Face") in wl and ("vortex staff", "Weapon Hand") in wl and ("orb", "Worn") in wl
      and len(wl) == 3)
check("wielded = the weapon-hand item", gs.wielded(c) == "vortex staff")
check("nothing worn", gs.worn_list("You are carrying 5 copper farthings") == [] and gs.wielded("") == "")

pil = gs.parse_item_list
check("'a sword and 2 daggers' = two items", pil("a sword and 2 daggers.") == [(1, "sword"), (2, "daggers")])
check("'rope and grapple' stays one", pil("rope and grapple, the shield") == [(1, "rope and grapple"), (1, "shield")])
check("counts and articles", pil("12 copper farthings, some silver dust, An orb") ==
      [(12, "copper farthings"), (1, "silver dust"), (1, "orb")])
check("empty", pil("  ") == [])
check("coin kinds", gs.coin_kind("12 Gold Crowns") == "gold crown" and gs.coin_kind("runic coin") == "runic coin"
      and gs.coin_kind("gold ring") is None)

g = gs.GameState(WorldDB(os.path.join(os.path.dirname(os.path.abspath(__file__)), "no-such-world.db")))
got = []
g.on_spells.append(lambda rows: got.append(rows))
def feed(t):
    g.feed_line([(t, Style())])
feed("Level Mana Short Spell Name")
feed("  3   5  mmis   magic missile")
feed("  3   5  mmis   magic missile")
feed(" 12  20  flux   mana flux")
feed("[HP=100/MA=50]:")
check(f"spell list read, duplicate dropped ({g.known_spells})", g.known_spells == ["mmis", "flux"]
      and g.known_spell_rows[1] == ["flux", "mana flux", 12, 20] and len(got) == 1)
feed("You have no spells.")
check("'no spells' empties it", g.known_spells == [] and len(got) == 2)
feed("Level Mana Short Spell Name")
feed("  1   2  blur   blur")
feed("Your spellbook glows.")
check("a non-row line ends the list too", g.known_spells == ["blur"] and len(got) == 3)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
