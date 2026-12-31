"""Report 12-31 (white dragons): resist cold over 100 turns frost breath into healing ('for -7 damage'), so the prompt
can show more HP than the max (507/457). That must not become the max: a full 454 then read as 77% and it rested."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot.gamestate import GameState
ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)
W = type("W", (), {"rooms": {}, "by_name": {}, "by_hash": {}, "monsters": {}, "monster_names": {}, "items": {},
                   "item_names": {}, "spells": {}, "room": lambda self, k: None})
g = GameState(W())
g.feed_line([("Hits:   457/457   Armour Class:  51/8  Thievery:        0", None)])
check(f"'st' gives the max ({g.max_hp})", g.max_hp == 457 and g.max_hp_read)
g.feed_partial("[HP=457/MA=60]:")
g.feed_line([("[HP=457/MA=60]:The young white dragon breathes a cone of frost on you for -50 damage!", None)])
g.feed_partial("[HP=507/MA=60]:")
check(f"over-max HP read ({g.hp})", g.hp == 507)
check(f"…but the max stays 457 ({g.max_hp})", g.max_hp == 457)
check(f"…and HP % tops out at 100 ({g.hp_pct()})", g.hp_pct() == 100.0)
g.feed_partial("[HP=454/MA=60]:")
check(f"back to 454: ~99%, not 77% ({g.hp_pct():.0f})", g.hp_pct() > 99)
g.feed_line([("Hits:   470/470   Armour Class:  51/8  Thievery:        0", None)])
check("a real rise (level up) comes from the next 'st'", g.max_hp == 470)
# before any 'st': the best prompt seen is still the guess
g2 = GameState(W())
g2.feed_partial("[HP=300/MA=10]:"); g2.feed_partial("[HP=320/MA=10]:")
check(f"no 'st' yet: the highest prompt is the max ({g2.max_hp})", g2.max_hp == 320)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
