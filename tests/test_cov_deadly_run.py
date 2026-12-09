"""Coverage (bug hunt 2026-11-29): the shop-item counter helpers (_stretch_counter, _ask_counter) for rooms that hurt
for more than your whole max HP. (Automation._deadly_run, which used to call them, was dead code and was removed
2026-12-09; _hurt_choice handles hurting runs.)"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, hazards
from mudpilot.session import Session
from mudpilot.worlddb import Exit
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
b, w = s.bot, s.world
here, tgt = (1, 1), (1, 9)
route = [Exit("N", (1, 2), "", True, False, "normal"), Exit("N", (1, 3), "", True, False, "normal"),
         Exit("N", (1, 9), "", True, False, "normal")]
alt = [Exit("E", (1, 5), "", True, False, "normal")] * 5
state = {"alt": alt, "dmg": 500}
w.char = {"max_hp": 300}
w.stretch_allowed = lambda t: False
w.hurt_stretches = lambda r, have=None: ([([(1, 2), (1, 3)], state["dmg"])] if r is route else [])
w.room_damage = lambda room, carried=(): 0
w.route = lambda *a, **k: state["alt"]
w._hp_whose = lambda: "your"
w.room_spells = {(1, 2): 77, (1, 3): 77}
b._party_carry_way = lambda h, t, r: r
b._boss_free_route = lambda h, t, r, have=None: r
b.held_items = lambda: set()
b.avoid_set = lambda: frozenset()
asks = []

# ---- only way: a shop item that stops them
state["alt"] = None
hazards_counters, hazards_price = hazards.counters, hazards.shop_price
hazards.counters = lambda w_, sp: [1234] if sp == 77 else []
hazards.shop_price = lambda bot, num: 2500 if num == 1234 else None
w.item_name = lambda num: "swamp boots"
check("_stretch_counter: the shop item", b._stretch_counter(([(1, 2), (1, 3)], 500)) == (1234, 2500, "swamp boots"))
b.held_items = lambda: {1234}
check("_stretch_counter: already carried = none", b._stretch_counter(([(1, 2), (1, 3)], 500)) is None)
b.held_items = lambda: set()
w.char = {"max_hp": 300, "max_hp_who": "Buddy"}
check("_stretch_counter: limit is a follower's HP = none", b._stretch_counter(([(1, 2)], 500)) is None)
w.char = {"max_hp": 300}
check("_ask_counter: nobody to ask", not b._ask_counter(tgt, ([(1, 2)], 500), (1234, 2500, "swamp boots"), None))
said = []
check("_ask_counter: no", not b._ask_counter(tgt, ([(1, 2)], 500), (1234, 2500, "swamp boots"),
                                            lambda *a: (said.append(a[2]), False)[1]))
check("_ask_counter: text names the item and price", said and "swamp boots (25 gold" in said[0])
check("_ask_counter: yes = counts as carried for this Go to",
      b._ask_counter(tgt, ([(1, 2)], 500), (1234, 2500, "swamp boots"), lambda *a: True)
      and w.stretch_counter.get(tgt) == 1234 and b._counter_buy["item"] == 1234)
hazards.counters, hazards.shop_price = hazards_counters, hazards_price
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
