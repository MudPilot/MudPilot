"""Report 12-21: leading a party to the Caverns Under Black House (everyone needs a rope and grapple). The leader had
none: it walked 41 rooms to the General Store for its own, came back, asked the member '@have', and walked to the
store again for theirs. Now an item every walker needs that we're off to buy anyway is asked about first, and the
member's and ours are bought on one trip."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import Step
st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.char_level = 15
st.auto_get_items = True; st.check_needed_items = True
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.state.inv_at = float("inf")
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
s.on_no_route = lambda m: None
w, b, g, er = s.world, s.bot, s.state, s.bot.errands
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


def path(title, steps):
    return type("P", (), {"steps": steps, "title": title, "is_loop": False, "filename": "", "needed_item": "",
                          "resolved": True})()


ROPE = w.item_names["rope and grapple"]["num"]
g.level, g.max_hp, g.hp, g.max_hp_read = 15, 150, 150, True
g.party = {"Tester": {}, "Buddy": {}}
s.comeback.leading = lambda: True
b.x.leading = lambda: True
shop = {"kind": "shop", "room": (1, 334), "dist": 41, "what": "sold: General Store (1/334)"}
er.source_for = lambda n, *a, **k: dict(shop, num=n)
b.carry_sets = lambda mp: [frozenset({ROPE})]
b.missing_items = lambda mp: ([ROPE], [])
b.path_toll = lambda mp: 0
b.held_items = lambda: set()
b.partyflags.check = lambda *a, **k: False
planned = []
real_plan = er.plan
er.plan = lambda mp, loop, missing, near=None, **kw: planned.append(list(missing)) or (True, "")
b._goto_target = (1, 1450)
main = path("Go to 1/1450 Black House, Basement", [Step("D", 0, "D", [], (1, 1313), (1, 1450))])

# ---- the party is asked before the leader's own trip to the shop
sent.clear()
b.start_path(main)
check(f"asks the party about the rope first ({sent})", "/Buddy @have rope and grapple" in sent and not planned)
check("…a round that plans the walk again after", er.asking and er.asking.get("recheck"))

# ---- Buddy has none: one trip buys both
er.have_answer("Buddy", "{no rope and grapple}")
er.tick()
a = er.active or {}
todo = [(t["num"], t.get("for")) for t in a.get("todo", [])]
check(f"one errand buys ours and Buddy's ({todo})", (ROPE, None) in todo and (ROPE, "Buddy") in todo
      and len(todo) == 2)
check("…no separate errand of our own", not planned)
check("…still headed for the Go to after", a.get("target") == (1, 1450))

# ---- Buddy has one: just our own errand, as before
er.cancel(); er._rounds.clear(); er.known_have.clear(); er.given_to.clear(); planned.clear()
sent.clear()
b.start_path(main)
check(f"asked again on a new trip ({sent})", "/Buddy @have rope and grapple" in sent)
er.have_answer("Buddy", "{yes: rope and grapple}")
er.tick()
check(f"Buddy has one: our own errand for the rope ({planned})", planned and ROPE in planned[0])

# ---- leader already has a rope: nothing asked before an errand (the walk's own @have round handles it)
er.cancel(); er._rounds.clear(); er.known_have.clear(); planned.clear()
b.missing_items = lambda mp: ([], [])
b.held_items = lambda: {ROPE}
sent.clear()
held = b._party_cant_buy(main, None, [])
check(f"leader carries one: no early ask from the errand check ({sent})", not held and not sent)
er.plan = real_plan
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
