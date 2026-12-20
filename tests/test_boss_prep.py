"""(12-10) Go to a boss: get ready in the room before (party together, HP up, blesses topped up), then in; Goto's
'outside <boss>'s room' row; followers top up on '@mpsync prep'."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config, danger
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda *a, **k: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
logs, sent = [], []
s.log = lambda m, *a, **k: logs.append(m)
s.send = lambda c, from_bot=False: sent.append(c)
# a boss room with a way in
boss_room, boss = None, None
for k, bs in w.bosses_by_room().items():
    r = w.room(k)
    hb = [x for x in bs if x.get("exp", 0) > 0 and b.hostile(x)]
    if r and hb and len(r.exits) >= 1:
        boss_room, boss = k, hb[0]; break
check(f"found a boss room ({boss_room} {boss and boss['name']})", boss_room)
nxt = b.outside_of(boss_room)
check(f"outside_of: a room next door ({nxt})", nxt and any(tuple(e.to) == boss_room for e in w.room(nxt).exits.values()))
# from two rooms out: the one on the route
far = next((tuple(e.to) for e in w.room(nxt).exits.values() if tuple(e.to) not in (boss_room, nxt)), None)
if far:
    g.candidates = [(far, w.room(far))]
    o2 = b.outside_of(boss_room)
    check(f"from {far}: the last room before it on the way ({o2})", o2 and any(tuple(e.to) == boss_room for e in w.room(o2).exits.values()))

# the get-ready stop
g.candidates = [(nxt, w.room(nxt))]
g.max_hp, g.hp, g.max_ma, g.ma = 800, 800, 300, 300
danger.fight_estimate = lambda d, recs, **k: 500.0
g.party = {"Miserable": {"t": time.time(), "flags": ""}, "Revolution": {"t": time.time(), "flags": ""}}
g.view = RoomView("Outside", {"N"}, [], [], [], time.time()); g.view_seq += 1
s.partysync.peers = {"Revolution": {"t": time.time()}}
check("holds while Revolution isn't here", b._boss_prep(boss_room) is True and "Revolution" in b.status)
check(f"…and tells the MudPilot followers to top up ({sent})", "/Revolution @mpsync prep 90" in sent)
g.view = RoomView("Outside", {"N"}, [], [], ["Revolution"], time.time()); g.view_seq += 1
g.hp = 500
check("party here, HP 62%: rests up first", b._boss_prep(boss_room) is True and "rest" in b.status and b._danger_hp >= 90)
g.hp = 800
st.buffs = [{"cast": "bles", "every": 600, "enabled": True}]
b._buff_cast["bles"] = time.time() - 500
b._not_my_spell = lambda bb: False
check("a bless with 100 s left: recast before going in", b._boss_prep(boss_room) is True and "bles" in b.status)
b._buff_cast["bles"] = time.time() - 10
check("all set: goes in", b._boss_prep(boss_room) is False and any("Ready — going in" in m for m in logs))
check("…once (not again for this room)", b._boss_prep(boss_room) is False)
check("outside the prep, 100 s left isn't due", (b._buff_cast.__setitem__("bles", time.time() - 500) or True)
      and b.buff_status(st.buffs[0])[0] is False)
# way overpowered: straight in
b._prep_done = None; b._prep = None
danger.fight_estimate = lambda d, recs, **k: 50.0
check("expected under 15% of HP: no stop", b._boss_prep(boss_room) is False and any("walking straight in" in m for m in logs))
st.boss_prep = False; b._prep_done = None; danger.fight_estimate = lambda d, recs, **k: 500.0
check("off: no stop", b._boss_prep(boss_room) is False)
st.boss_prep = True
# the 90 s cap (rests don't count)
b._prep_done = None; b._prep = None
g.view = RoomView("Outside", {"N"}, [], [], [], time.time()); g.view_seq += 1
b._boss_prep(boss_room); b._prep["spent"] = 95
check("gives up waiting after 90 s", b._boss_prep(boss_room) is False and any("stopped waiting" in m for m in logs))

# follower side
st2 = config.Settings(); st2.save = lambda *a, **k: None; st2.my_name = "Revolution"
f = Session(st2); f._no_log_file = True
f.bot.x.leader = lambda: "Miserable"
f.partysync.command("Stranger", "prep 60")
check("prep from a stranger: ignored", f.bot.prep_margin() == 0)
f.partysync.command("Miserable", "prep 60")
check("prep from the leader: blesses top up", f.bot.prep_margin() > 0)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
