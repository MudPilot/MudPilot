"""Report 12-31: in a pitch-black room, an attack spell at a monster that has left gets 'You do not see lady of the
dark here!' (not "don't"). That must take her off the room's list, or the bot casts at nothing for hours."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot.gamestate import GameState, RoomView
ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)
W = type("W", (), {"rooms": {}, "by_name": {}, "by_hash": {}, "monsters": {}, "monster_names": {}, "items": {},
                   "item_names": {}, "spells": {}, "room": lambda self, k: None})
g = GameState(W())
for line in ("You do not see lady of the dark here!", "[HP=407/MA=451]:You do not see lady of the dark here!",
             "You don't see lady of the dark here!"):
    g.view = RoomView("(dark)", None, monsters=[("lady of the dark", None), ("large nanati", None)], t=time.time())
    seq = g.view_seq
    g.feed_line([(line, None)])
    check(f"{line!r}: she's off the list ({g.view.monsters})", [m for m, _ in g.view.monsters] == ["large nanati"])
    check("…and the view changed", g.view_seq > seq)
g.view = RoomView("(dark)", None, monsters=[("the lady of the dark", None)], t=time.time())
g.feed_line([("You do not see lady of the dark here!", None)])
check(f"'the' in front doesn't matter ({g.view.monsters})", not g.view.monsters)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
