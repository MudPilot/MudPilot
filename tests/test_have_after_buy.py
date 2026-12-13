"""12-13: the party bought potions of levitation from the alchemist ('ask alchemist potion' sent by @do; the game only
says "Here's one. That will be 100 gold, please."), then answered the leader's '@have potion of levitation' "no"
from the inventory read before buying — so the leader kept detouring back to the alchemist. After an @do, or an NPC
sale line, @have reads 'i' first."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Dimebag"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
r = s.remote
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


s.state.carrying = "5 platinum pieces, silk gloves (Hands), titanium fork, log raft"
r._inv_dirty = False
check("nothing changed: answers straight away", r.c_have("Miserable", "potion of levitation") == "no potion of levitation")
r.c_do("Miserable", "ask alchemist potion")
sent.clear()
out = r.c_have("Miserable", "potion of levitation")
check(f"after an @do: reads 'i' first ({out}, {sent})", out is None and "i" in sent)
s.state.carrying = "4 platinum pieces, silk gloves (Hands), titanium fork, log raft, 3 potion of levitation"
answers = []
r.reply = lambda ch, who, line: answers.append(line)
r.inv_answer()
check(f"…then yes ({answers})", answers == ["yes: 3 potion of levitation"])
r._inv_dirty = False
r.feed_line('The gnome alchemist says, "Here\'s one. That will be 100 gold, please."')
check("an NPC sale line marks the pack changed", r._inv_dirty)
r._inv_dirty = False
r.feed_line('"Here\'s one. That will be 100 gold, please."')
check("…also when the quote is on its own line", r._inv_dirty)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
