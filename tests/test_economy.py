"""Economy bug hunt (2026-11-30): the usual junk is only a default — never gear the character wears or swaps to
(MiserablePVE's Meditate gear mode wears a silver bracelet), nor an item it asks for by name (Loot list, Stash
these, sell / restock lists, an errand); and an errand's item is never dropped by an item rule (picked up, dropped,
picked up …)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
st.drop_default_junk = True   # (these check the usual-junk list; new profiles start with it off since 12-09)
s = Session(st); s._no_log_file = True
b, gs = s.bot, s.state
sent = []
s.send = lambda c, *a, **k: sent.append(c)
b.x.send = lambda c, *a, **k: sent.append(c)
gs.in_combat = False

check("plain junk still drops", b.item_rule("silver bracelet").get("drop"))
st.gear_modes = {"meditate": {"Wrist": "silver bracelet"}}
check("a gear mode's silver bracelet: no junk rule", not b.item_rule("silver bracelet"))
gs.carrying = "3 gold crowns, silver bracelet, opaline crystal, onyx earrings (Ears)"
b.x.drop_unwanted()
check(f"…not dropped from the pack, the crystal is ({sent})",
      not any("silver bracelet" in c for c in sent) and any("opaline crystal" in c for c in sent))
st.gear_modes = {}

sent.clear(); b._seen_worn = set()
gs.carrying = "longsword (Weapon Hand), diamond"
b.x.drop_unwanted()
check("worn this session: kept as junk", not b.item_rule("longsword"))
check("…the diamond still junk", b.item_rule("diamond").get("drop"))
b._seen_worn = set()

st.last_worn = ["brown leather boots", "onyx earrings"]
check("last_worn: kept", not b.item_rule("brown leather boots"))
st.last_worn = []

st.loot_items = ["diamond"]
check("Loot list names 'diamond': picked up, not junk", not b.item_rule("diamond"))
st.loot_items = ["*"]
check("Loot list '*' doesn't save junk", b.item_rule("diamond").get("drop"))
st.loot_items = []
st.auto_sell_items = ["ruby"]
check("on the sell list: not junk", not b.item_rule("ruby"))
st.auto_sell_items = []
st.auto_buy = "longsword 1-2"
check("on the restock list: not junk", not b.item_rule("longsword"))
st.auto_buy = ""
st.pre_med_cmd = "eq diamond-encrusted bracelet"
check("named in a swap line: not junk", not b.item_rule("diamond-encrusted bracelet"))
check("…'diamond' inside 'diamond-encrusted' doesn't count", b.item_rule("diamond").get("drop"))
st.pre_med_cmd = ""

st.item_rules = ["diamond: drop"]
check("your own 'drop' rule still drops a Loot-listed item", b.item_rule("diamond").get("drop"))
st.item_rules = []

# an errand's item: never dropped (loot picks it up for the errand; dropping it again loops)
st.item_rules = ["piece of jade: drop"]
b.errands.wanted = lambda: {"piece of jade"}
sent.clear()
gs.carrying = "piece of jade"
b.x.drop_unwanted()
check(f"errand item with a drop rule: kept ({sent})", not any("jade" in c for c in sent))
b.errands.wanted = lambda: set()
b._cool.pop("dropitem_piece of jade", None)
sent.clear()
b.x.drop_unwanted()
check(f"no errand: dropped ({sent})", any("jade" in c for c in sent))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
