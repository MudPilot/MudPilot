"""PVE with Buddy (level 1), 2026-10-28: eco walked past what couldn't hurt the level-55 leader while it beat Buddy,
then meditated next to it. A monster on a party member is a fight; stopped (resting, held), eco doesn't skip.
And who's resting comes from 'par' ("[H: 94%]R"), not an "@mpsync st" telepath."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_level = 55; st.eco_travel = True
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
rec = s.world.monster_names["orc lieutenant"]
g.candidates = [(1, 1000)]
g.max_hp, g.hp, g.max_ma, g.ma = 830, 820, 519, 500
g.party = {"Miserable": {"t": time.time(), "flags": ""}, "Buddy": {"t": time.time(), "flags": ""}}
g.view = RoomView("Orc Barracks", {"S", "E", "W"}, [("fierce orc lieutenant", rec)], [], ["Buddy"], time.time())
g.view_seq += 1
b.walking, b.loop = True, False
b.path = type("P", (), {"title": "Go to 1/297 Bank", "steps": [], "is_loop": False})()
b._swap = None
mobs = [("fierce orc lieutenant", rec)]
check("walking past a lieutenant that can't hurt a level 55", b._eco_filter(mobs) == [])
b.note_line("The fierce orc lieutenant all-out slashes Buddy for 42 damage!")
# (Dan, 12-30: swinging at someone alone no longer stops the walk — what it does counts: 42 is under the leader's own
#  66 limit, but Buddy's MudPilot told us his 130 max HP, and the hit limit is the weakest member's)
check("…it hits Buddy for 42 (under a level 55's limit, nothing known of Buddy): walked past", b._eco_filter(mobs) == [])
b._weakest_hp = lambda read_only=False: 130
check("…with Buddy's 130 max HP known (limit 25): now it's a fight", b._eco_filter(mobs) == mobs)
del b._weakest_hp
b._aggro = {}
g.resting = True
check("resting with it in the room: fight it, don't walk past", b._eco_filter(mobs) == mobs)
g.resting = False
# resting from 'par'
ps = s.partysync
ps.peers = {"Buddy": {"rest": 0, "t": time.time()}}
g.party["Buddy"]["flags"] = "R"
g.party["Buddy"]["hp"], g.party["Buddy"]["ma"] = 80, 100
g.party["Buddy"]["t"] = time.time()
check("'par' shows Buddy resting (R)", ps.peer_resting() == "Buddy")
g.party["Buddy"]["hp"] = 100
check("…but full and sitting (only resting because we are): doesn't count (12-13 deadlock)", ps.peer_resting() is None)
g.party["Buddy"]["hp"] = 80
g.party["Buddy"]["flags"] = ""
check("…and up again", ps.peer_resting() is None)
st.party_sync = True
s.telnet.sock = object(); s._entered = True
ps.asked = {"buddy"}
sent.clear(); g.resting = True; ps.tick(); g.resting = False; ps.tick()
check(f"no '@mpsync st' telepaths ({sent})", not any("@mpsync st" in c for c in sent))

# (12-10) in a party, eco still fights what can hold / knock you down; solo it walks past
troll = s.world.monster_names.get("hill troll")
if troll:
    b._aggro = {}; g.resting = False; b.cfg.eco_hit_cap = 9999
    check(f"hill troll can knock down ({b.mob_holds(troll)})", "knock" in b.mob_holds(troll).lower())
    tm = [("hill troll", troll)]
    b.eco_limits = lambda: (10 ** 9, 10 ** 9)
    check("in a party: the troll is fought", b._eco_filter(tm) == tm)
    solo = g.party; g.party = {}
    check("solo: walked past", b._eco_filter(tm) == [])
    g.party = solo
    st.eco_fight_holders = False
    check("off: walked past in a party too", b._eco_filter(tm) == [])
    st.eco_fight_holders = True
check("a lieutenant (no hold) is still walked past", not b.mob_holds(rec))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
