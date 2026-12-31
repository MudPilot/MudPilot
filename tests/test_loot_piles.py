"""Hunt 12-20 (loot): coins dropped to make room aren't picked straight back up, and a pile of one item gets one 'get'
per item.
1. Tank 12-20 15:49 (stock board, 57%): 'drop 2 copper farthings' to make room for 14 silver nobles, 'get 9 copper
   farthings' in the same breath, then the next look's 2 dropped coppers were picked back up ('get 2 copper farthings').
2. omniv2 12-19 17:14: "4 black diamond" on the floor, one 'get black diamond' (the game hands over ONE), the 3 left
   read as a refused get — "Couldn't pick up the black diamond — leaving it here", then "Too heavy for me — asked
   Miserable to pick up the black diamond"."""
import os, sys, tempfile, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_loot_piles"))
from mudpilot import config
from mudpilot.gamestate import RoomView
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.char_level = 3
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.log = lambda m, *a, **k: None
b, w, g, x = s.bot, s.world, s.state, s.bot.x
sent, logs = [], []
b.send = sent.append
x.send = sent.append
s.send = lambda c, **k: sent.append(c)
b.log = lambda m, *a, **k: logs.append(m)
g.level = 3
g.candidates = [(1, 1)]
st.loot_cash, st.drop_small_coins, st.drop_coins_enc, st.stash_coins = True, True, 50, []
st.coins_not_heavy = False


def look(items):
    g.view = RoomView("Arena", {"N"}, items=items)
    g.view_seq += 1
    b._loot_wait = None
    sent.clear()
    b.loot()
    return list(sent)


# --- 1. the Tank replay: copper lying here is picked up anyway, so none is dropped "to make room"
g.enc = (2774, 4800, "Medium", 57)
g.coins = {"platinum piece": 5, "gold crown": 56, "silver noble": 2, "copper farthing": 2}
out = look([(14, "silver nobles"), (9, "copper farthings")])
check(f"silver + copper here: both picked up, no copper dropped for them ({out})",
      "get 14 silver nobles" in out and "get 9 copper farthings" in out and not any(c.startswith("drop") for c in out))

# only the better coin here: the cheap ones still make room — and aren't looted straight back up
g.candidates = [(1, 5)]
out = look([(14, "silver nobles")])
check(f"only silver here: 'drop 2 copper farthings' for it ({out})",
      "drop 2 copper farthings" in out and "get 14 silver nobles" in out)
out = look([(2, "copper farthings")])
check(f"next look: the dropped coppers aren't picked back up ({out})", not any("copper" in c for c in out))
sent.clear()
b.note_line("18 copper drop to the ground.")
check(f"a copper drop line right after doesn't 'get copper' either ({sent})", not any("get" in c for c in sent))

# full: copper here can't be picked up anyway — it's dropped for the silver, and the copper pile left
g.candidates = [(1, 6)]
g.enc = (4800, 4800, "Heavy", 100)
g.coins = {"silver noble": 2, "copper farthing": 2}
out = look([(14, "silver nobles"), (9, "copper farthings")])
check(f"full: 'drop 2 copper farthings', 'get 14 silver nobles', no copper get ({out})",
      "drop 2 copper farthings" in out and "get 14 silver nobles" in out
      and not any(c.startswith("get") and "copper" in c for c in out))
g.enc = (2774, 4800, "Medium", 57)

# two better piles: the same 2 coppers aren't dropped twice
b._no_coin = {}
g.candidates = [(1, 2)]
g.coins = {"silver noble": 2, "copper farthing": 2, "gold crown": 10}
out = look([(14, "silver nobles"), (3, "gold crowns")])
drops = [c for c in out if c.startswith("drop")]
check(f"silver and gold piles: 'drop 2 copper farthings' once, not twice ({out})",
      drops == ["drop 2 copper farthings"] and "get 14 silver nobles" in out and "get 3 gold crowns" in out)

# under the drop line nothing changes: copper and silver both picked up
g.candidates = [(1, 3)]
g.enc = (1000, 4800, "None", 20)
g.coins = {"silver noble": 2, "copper farthing": 2}
out = look([(14, "silver nobles"), (9, "copper farthings")])
check(f"light pack: both piles picked up, nothing dropped ({out})",
      "get 14 silver nobles" in out and "get 9 copper farthings" in out and not any(c.startswith("drop") for c in out))

# --- 2. a pile of one item
st.item_rules = ["black diamond: get"]
b._rules_cache = None
g.candidates = [(2, 1)]
g.enc = (1000, 4800, "None", 20)
g.carrying = ""
out = look([(4, "black diamond")])
check(f"4 black diamond: four 'get black diamond' ({out})", out.count("get black diamond") == 4)
logs.clear()
out = look([(1, "ivory bracelet")])
check(f"all taken: no 'Couldn't pick up' ({logs})", not any("Couldn't pick up" in m for m in logs))

# a big pile: 5 now, the rest on the next looks — not a refusal
g.candidates = [(2, 2)]
out = look([(12, "black diamond")])
check(f"12: five gets this look ({out.count('get black diamond')})", out.count("get black diamond") == 5)
logs.clear()
out = look([(7, "black diamond")])
check(f"next look: five more, not 'leaving it here' ({out.count('get black diamond')}, {logs})",
      out.count("get black diamond") == 5 and not any("Couldn't pick up" in m or "Too heavy" in m for m in logs))
out = look([(2, "black diamond")])
check(f"…and the last 2 ({out.count('get black diamond')}, {logs})",
      out.count("get black diamond") == 2 and not any("Couldn't pick up" in m or "Too heavy" in m for m in logs))

# a really refused get still counts as one
g.candidates = [(2, 3)]
out = look([(2, "black diamond")])
logs.clear()
out = look([(2, "black diamond")])
check(f"both still there after two gets: 'Couldn't pick up' ({logs})", any("Couldn't pick up" in m for m in logs))

# report 12-31: 'You took orc-head.' — the get worked; the orc-head still on the floor is the next kill's
st.item_rules = ["black diamond: get", "orc-head: get"]
b._rules_cache = None
g.candidates = [(2, 5)]
out = look([(1, "orc-head")])
check(f"orc-head here: 'get orc-head' ({out})", "get orc-head" in out)
g._inv_delta("You took orc-head.")
logs.clear()
out = look([(1, "orc-head")])
check(f"'You took orc-head.' then another one on the floor: not 'Couldn't pick up' / 'Too heavy' ({logs})",
      not any("Couldn't pick up" in m or "Too heavy" in m for m in logs) and "get orc-head" in out)

# a custom item command with {qty}: one command for the pile
st.get_item_cmd = "get {qty} {item}"
g.candidates = [(2, 4)]
out = look([(3, "black diamond")])
check(f"'get {{qty}} {{item}}': one 'get 3 black diamond' ({out})", out.count("get 3 black diamond") == 1)

# --- 3. share cash: a 0-coin "pickup" (too heavy) isn't shared
st.share_cash = True
g.party = {"Tester": {}, "Bob": {}}
sent.clear()
x.note_line("You picked up 0 gold crown")
check(f"'You picked up 0 gold crown': no 'share 0' ({sent})", not any(c.startswith("share") for c in sent))
sent.clear()
x.note_line("You picked up 5 gold crowns")
check(f"'You picked up 5 gold crowns': shared ({sent})", "share 5 gold crowns" in sent)
st.share_cash = False

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
