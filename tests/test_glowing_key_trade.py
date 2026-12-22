"""Dan, 2026-12-21 (Omni party, Stock board): "I was trying to goto dark-elf archmage, it wouldn't go because nobody had
a glowing key. The glowing key is made by sleazy shopkeeper with an opal brooch that captain of the guard drops."
20:14:35 the party killed the captain of the guard (8/530) and Tommy picked up the opal brooch; 20:15:24 Go to 8/557
(outside the archmage's room) asked the party for a glowing key, nobody had one, and it stopped: "there's no known place
to get one (quest item?)". MME's 'ask shopkeeper brooch' at 8/486 (world.npc_gives) was known, but a trade that needs
items was never a source. Now it is: the brooch is fetched first (a member's hand-over, else the captain), then the ask.
"""
import os, sys, time as _time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, errands as errmod
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


class Clock:                                       # errands' own clock: the waits without sleeping
    t = _time.time()
    def time(self): return self.t
    strftime, localtime = staticmethod(_time.strftime), staticmethod(_time.localtime)
clock = Clock()
errmod.time = clock

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_level = 40
st.auto_get_items = True; st.check_needed_items = True; st.bash_key_doors = True; st.bash_doors_first = True
st.char_class = "Mage"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
s.state.inv_at = float("inf")
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
g, b, w = s.state, s.bot, s.world
logs, gave_up = [], []
b.log = lambda m, *a, **k: logs.append(m)
g.level, g.picklocks, g.strength, g.max_hp, g.hp = 40, 0, 80, 322, 322
g.party = {"Miserable": {}, "Dimebag": {}, "Tommy": {}}
info = {"Tommy": {"lvl": 24, "hp": 257, "ac": 15, "kit": [191, 474, 811, 1000]},     # (20:14:47: Tommy has the brooch)
        "Dimebag": {"lvl": 27, "hp": 265, "ac": 42, "kit": [191, 214, 831, 1000]}}
s.partysync.members = lambda: ["Dimebag", "Tommy"]
s.partysync.info = lambda: info
s.comeback.leading = lambda: True
s.route_char()
KEY, BROOCH, ORB = 808, 811, w.item_names["bloodstone orb"]["num"]
STORE, CAPTAIN, STAIRS = (8, 486), (8, 530), (8, 557)
legs = []
b.goto_bg = lambda tgt, then=None, done=None, **k: legs.append(tuple(tgt))
real_give_up = b.give_up
b.give_up = lambda why, *a, **k: gave_up.append(why)


def inv(carry):
    g.carrying, g.keys = carry, ""
    g.inv_seq += 1


def at(room, monsters=()):
    g.candidates = [room]
    g.view = RoomView(name=w.room(room).name, exits=set(),
                      monsters=[(m, w.monster_names.get(m)) for m in monsters])


def tick(n=1, secs=0.0):
    for _ in range(n):
        clock.t += secs
        b._cool.clear()
        b.errands.tick()


def kinds():
    return [(t["kind"], w.item_name(t["num"])) for t in (b.errands.active or {}).get("todo", [])]


def fresh():
    for k in ("_way_memo", "_shortcut_no", "_opener_ok"):
        b.__dict__.pop(k, None)
    b.errands.active = None
    b.errands.asking_key = b.errands.asking = None
    b.errands.known_have.clear()
    sent.clear(); legs.clear(); gave_up.clear(); logs.clear()


# ---- 1. the 20:15 case: Tommy carries the brooch → hand-over, the shopkeeper, then on to 8/557
inv("icehammer (Two handed)")
at(CAPTAIN)
src = b.errands.source_for(KEY, STAIRS)
check(f"the glowing key has a source: the shopkeeper's trade ({src and (src['kind'], src['room'], src.get('cmd'))})",
      src and src["kind"] == "ask" and src["room"] == STORE and src.get("cmd") == "ask shopkeeper brooch")
check(f"…with the brooch to get first ({[(c['kind'], c['num']) for c in (src or {}).get('chain', [])]})",
      src and [c["num"] for c in src.get("chain") or []] == [BROOCH])
cost = b._item_cost(KEY, STAIRS)
check(f"…a member has the brooch: priced as the walk to 8/486 and on, no kill ({cost})",
      cost is not None and cost < 80)
fresh()
b.goto(STAIRS)
check(f"Go to 8/557 plans: ask the party for a key, the brooch, the trade ({kinds()})",
      kinds() == [("party", "glowing key"), ("monster", "opal brooch"), ("ask", "glowing key")])
check("…not given up", not gave_up and not any("quest item" in m for m in logs))
check(f"…the note says a member has the brooch ({(b.errands.active or {}).get('note')})",
      "asking the party for the opal brooch (a member has one)" in ((b.errands.active or {}).get("note") or ""))
tick()
check(f"asks the party for a glowing key first ({[c for c in sent if '@have' in c]})",
      "/Tommy @have glowing key" in sent and "/Dimebag @have glowing key" in sent)
b.errands.have_answer("Tommy", "{no glowing key}")
b.errands.have_answer("Dimebag", "{no glowing key}")
sent.clear()
tick(3)
check(f"nobody has a key: asks for the brooch ({[c for c in sent if '@have' in c]})",
      "/Tommy @have opal brooch" in sent)
b.errands.have_answer("Tommy", "{yes: opal brooch}")
b.errands.have_answer("Dimebag", "{no opal brooch}")
sent.clear()
tick()
check(f"…Tommy is asked to hand it over ({[c for c in sent if '@do' in c]})",
      "/Tommy @do give opal brooch to Miserable" in sent)
check("…and nobody walks to the captain for it", CAPTAIN not in legs)
inv("icehammer (Two handed), opal brooch")
legs.clear()
tick(2)
check(f"got the brooch: off to the shopkeeper ({legs}, {kinds()})", legs[-1:] == [STORE] and kinds() == [("ask", "glowing key")])
at(STORE, ["sleazy shopkeeper"])
sent.clear()
tick(1)
tick(1, secs=2)
check(f"at 8/486 with him there: 'ask shopkeeper brooch' ({[c for c in sent if c.startswith('ask')]})",
      "ask shopkeeper brooch" in sent)
inv("icehammer (Two handed), glowing key")
legs.clear()
tick()
check(f"got the key: on to 8/557 ({legs}, active {b.errands.active is not None})",
      legs[-1:] == [STAIRS] and b.errands.active is None)
check("…no give-up on the way", not gave_up)

# ---- 2. nobody has the brooch: the captain of the guard first (a boss, 100%), then the trade
fresh()
info["Tommy"]["kit"] = [191, 474, 1000]
inv("icehammer (Two handed)")
at(STORE)
src = b.errands.source_for(KEY, STAIRS)
check(f"nobody has the brooch: the chain kills the captain at 8/530 ({[(c['kind'], c.get('room')) for c in (src or {}).get('chain', [])]})",
      src and [(c["kind"], c.get("room")) for c in src.get("chain") or []] == [("monster", CAPTAIN)])
check(f"…priced as a fight with the whole walk ({src and src.get('fight')}, {src and src.get('dist')})",
      src and src.get("fight") and (src.get("dist") or 0) > 0)
b.goto(STAIRS)
check(f"Go to plans the captain, then the shopkeeper ({kinds()})",
      kinds() == [("party", "glowing key"), ("monster", "opal brooch"), ("ask", "glowing key")])
tick()
b.errands.have_answer("Tommy", "{no}"); b.errands.have_answer("Dimebag", "{no}")
tick(2)
b.errands.have_answer("Tommy", "{no}"); b.errands.have_answer("Dimebag", "{no}")
legs.clear()
tick(2)
check(f"nobody has either: off to the captain of the guard ({legs})", legs[-1:] == [CAPTAIN])
at(CAPTAIN, ["captain of the guard"])
tick()
check(f"…hunting him there ({(b.hunt_target or {}).get('name')})", (b.hunt_target or {}).get("name") == "captain of the guard")
inv("icehammer (Two handed), opal brooch")
legs.clear()
tick(2)
check(f"…brooch in hand: on to the shopkeeper ({legs})", legs[-1:] == [STORE])

# ---- 3. the shopkeeper isn't there: wait with a clear status, then give up saying when he's due — no loop
at(STORE, [])
sent.clear()
tick(1)
tick(1, secs=2)
check("he isn't here: no ask sent", "ask shopkeeper brooch" not in sent)
check(f"…a clear status ({b.status})", "sleazy shopkeeper" in (b.status or "") and "Waiting at Musty Store" in (b.status or ""))
check(f"…and a log line ({[m for m in logs if 'isn' in m][-1:]})", any("isn't at Musty Store (8/486)" in m for m in logs))
tick(5, secs=60)
check("…still waiting after 5 min, not asking", not gave_up and "ask shopkeeper brooch" not in sent)
tick(12, secs=60)
check(f"…gives up after the wait, saying so ({gave_up[-1:]})",
      gave_up and "sleazy shopkeeper didn't turn up at Musty Store (8/486)" in gave_up[-1])
# he comes back during the wait: trades
fresh()
b.goto(STAIRS)
b.errands.active["todo"] = [dict(t, party_done=True) for t in b.errands.active["todo"] if t["kind"] == "ask"]
tick(1)
tick(1, secs=2)
check("(a fresh errand at 8/486, he's out) waits", "ask shopkeeper brooch" not in sent and not gave_up)
at(STORE, ["sleazy shopkeeper"])
tick(1, secs=30)
check(f"…he's back: trades ({[m for m in logs if 'back' in m][-1:]})", "ask shopkeeper brooch" in sent)
# known dead with an hour to go: says when he's due, at once
fresh()
s.bosses.data["348"] = {"name": "sleazy shopkeeper", "dead_since": clock.t - 600, "last_kill": clock.t - 600}
s.bosses.respawn_secs = lambda n: 3600.0 if int(n) == 348 else 0.0
b.goto(STAIRS)
b.errands.active["todo"] = [dict(t, party_done=True) for t in b.errands.active["todo"] if t["kind"] == "ask"]
at(STORE, [])
tick(1)
tick(1, secs=2)
check(f"killed 10 min ago (1 h respawn): gives up now, saying when he's back ({gave_up[-1:]})",
      gave_up and "back about" in gave_up[-1] and "isn't at Musty Store" in gave_up[-1])
s.bosses.data.pop("348", None)

# ---- 4. the trade can't be done: say exactly what's missing
fresh()
inv("icehammer (Two handed)")
real_ts = b._fight_too_strong
b._fight_too_strong = lambda recs, here=True: 900.0 if any((r or {}).get("name") == "captain of the guard"
                                                           for r in recs) else real_ts(recs, here)
src = b.errands.source_for(KEY, STAIRS)
check(f"captain too strong, nobody has a brooch: no source ({src})", src is None)
tw = b.errands.trade_why(KEY)
check(f"…the reason names the trade and the brooch's dropper ({tw})",
      tw and tw.startswith("glowing key: ask the sleazy shopkeeper (8/486) with an opal brooch (drops from the captain "
                           "of the guard, 8/530") and "too strong" in tw)
g.party = {"Miserable": {}}
s.partysync.members = lambda: []
fresh()
b.goto(STAIRS)
check(f"solo Go to refuses with that reason, not 'quest item?' ({gave_up[-1:]})",
      gave_up and "ask the sleazy shopkeeper (8/486) with an opal brooch" in gave_up[-1] and "quest item" not in gave_up[-1])
g.party = {"Miserable": {}, "Dimebag": {}, "Tommy": {}}
s.partysync.members = lambda: ["Dimebag", "Tommy"]
fresh()
b.goto(STAIRS)
check(f"party Go to: asks the party for a key ({kinds()})", kinds() == [("party", "glowing key")])
tick()
b.errands.have_answer("Tommy", "{no}"); b.errands.have_answer("Dimebag", "{no}")
tick(2)
check(f"…nobody has one: the reason says what's missing ({gave_up[-1:]})",
      gave_up and "glowing key: ask the sleazy shopkeeper (8/486) with an opal brooch" in gave_up[-1]
      and "quest item" not in gave_up[-1])
b._fight_too_strong = real_ts

# ---- 5. the bloodstone orb (a trade that needs nothing) is as before
fresh()
inv("icehammer (Two handed)")
src = b.errands.source_for(ORB, (8, 398))
check(f"the orb: a plain 'ask commander orb' at 8/459 ({src and (src['kind'], src['room'], src.get('cmd'))})",
      src and src["kind"] == "ask" and src["room"] == (8, 459) and src.get("cmd") == "ask commander orb"
      and not src.get("chain") and not src.get("trade"))
check("…one step, no trade fields", b.errands._expand(src) == [src])
from mudpilot.megamud_files import MPath
mp = MPath(name="Go to 8/398 test", author="", start_hash="", end_hash="")
b._goto_target = (8, 398)
okp, why = b.errands.plan(mp, False, [ORB])
check(f"…planned as the one ask ({okp}, {kinds()})", okp and kinds() == [("ask", "bloodstone orb")])
at((8, 459), [])
b.errands.active["todo"][0]["party_done"] = True
sent.clear()
tick(1)
check(f"…asked straight away at 8/459, no NPC wait ({[c for c in sent if c.startswith('ask')]})",
      "ask commander orb" in sent)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
