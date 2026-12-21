"""12-20 comeback_offline (live, omniv1 10:34-10:39): the party died in The Iceforge 3/632, Tommy dropped ("Tommy just
disconnected!!!"), the leader's sys goto escape took it to the temple. Tommy's "just entered the Realm." asked @where;
he was still at the menu and didn't answer, so the leader set off 175 rooms (+ a raft errand) back to 3/632 "where we
last saw them" — the room that had just killed the party. Tommy logged off again 6 s later; that drop was noted but the
walk went on, and the errand asked Tommy '@have log raft' and bought him one.
1. Back in, no @where answer: not walked to where they dropped — wait here (still held) and ask again later
   (a room or two away it still looks, as before).
2. Back in during our own teleport's window: they come to us (as for @comeback), no fetch.
3. Dropped again while we walk to them (still listed in the 'par'): the walk is called off.
4. Party items: a member who logged off isn't asked @have.
5. Waiting for the party to come through: a member who logged off isn't waited for."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from types import SimpleNamespace
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
LOG = []; _ol = s.log; s.log = lambda m, *a, **k: (LOG.append(m), _ol(m, *a, **k))
s.telnet.sock = object(); s._connected_at = time.time() - 60
sent = []
s.telnet.send_line = lambda c: sent.append(c)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
g, cb, b = s.state, s.comeback, s.bot
st.party_comeback = True
DROP, HOME = (17, 1638), (17, 1640)
for _ in range(300):                                 # (the board's map may still be loading)
    if s.world.room(DROP) and s.world.room(HOME):
        break
    time.sleep(0.1)
gotos, called_off = [], []
b.goto_bg = lambda target, then=None, done=None, **k: gotos.append(tuple(target))
b.call_off_goto = lambda target, why: called_off.append((tuple(target), why))
def fresh():
    cb.fetch = None; cb.missing = {}; cb.queued = []; cb.teleport = None
    sent.clear(); gotos.clear(); called_off.clear(); LOG.clear()
    g.party = {"Miserable": {"t": time.time() - 100}, "Tommy": {"t": time.time() - 100}}   # (a 'par' before it all)
    cb.answered = {}
    b.x._own_party = True; b.x._following = None
    g.candidates = [HOME]
    cb.last_seen = {"tommy": (DROP, time.time() - 60)}

# 1. back in, no answer
fresh()
cb.feed_line("Tommy just disconnected!!!")
check(f"dropped: noted ({cb.missing})", (cb.missing.get("Tommy") or {}).get("why") == "dropped")
cb.feed_line("Tommy just entered the Realm.")
check(f"back in: asks @where ({sent})", "/Tommy @where" in sent and cb.fetch and cb.fetch["phase"] == "asked")
cb.fetch["t"] -= 11
cb.tick()
check(f"no answer: not walked back to where he dropped ({gotos})", not gotos)
check(f"…still waiting for him here ({cb.missing}, holding {cb.holding()})",
      cb.fetch is None and cb.holding() == "Tommy")
sent.clear(); s._party_sent = {}
if (cb.missing.get("Tommy") or {}).get("quiet"):
    cb.missing["Tommy"]["quiet"] -= 31   # (30 s on: not a repeat)
cb.tick()
check(f"…asks @where again later ({sent})", "/Tommy @where" in sent and cb.fetch and cb.fetch["phase"] == "asked")
cb.answer("Tommy", "{The Iceforge - map 17 room 1638; exits: west}")
check(f"…his answer still brings us to him ({cb.fetch and cb.fetch['phase']}, {gotos})",
      cb.fetch and cb.fetch["phase"] == "going" and cb.fetch["room"] == DROP)
# …dropped a room away (12-20 08:55: Tommy was back in next door): still looks there
fresh()
cb.last_seen = {"tommy": ((17, 1639), time.time() - 60)}
cb.feed_line("Tommy just disconnected!!!")
cb.feed_line("Tommy just entered the Realm.")
cb.fetch["t"] -= 11
cb.tick()
check(f"…dropped next door: looks there, as before ({gotos})", gotos == [(17, 1639)])
# a member who never disconnected (stopped following) and doesn't answer: still searched for as before
fresh()
cb.feed_line("Tommy is no longer following you.")
check("stopped following: asks @where", cb.fetch and cb.fetch["phase"] == "asked")
cb.fetch["t"] -= 11
cb.tick()
check(f"…no answer: back to where we last saw him, as before ({gotos})", gotos == [DROP])

# 2. back in during our own teleport's window
fresh()
cb.feed_line("Tommy just disconnected!!!")
g.candidates = [HOME]
cb.teleport = {"t": time.time() - 30, "what": "sys goto sil", "from": DROP, "seq": -1, "members": ["Tommy"],
               "gone": set(), "told": {}, "invited": {}, "said": set(), "landed": time.time() - 25}
cb.feed_line("Tommy just entered the Realm.")
check(f"back in after our teleport: no @where, no fetch ({sent}, {cb.fetch})",
      cb.fetch is None and "/Tommy @where" not in sent)
check(f"…he's told to come to us ({cb.teleport['gone']})", "Tommy" in cb.teleport["gone"])
cb.tick()
check(f"…'come to me' sent ({sent})", any(x.startswith("/Tommy {teleported - come to me") for x in sent))


# 3. dropped again on the way to him, still listed in the 'par'
fresh()
cb.feed_line("Tommy is no longer following you.")
cb.answer("Tommy", "{The Iceforge - map 17 room 1638; exits: west}")
check("walking to him", cb.fetch and cb.fetch["phase"] == "going")
cb.feed_line("Tommy just disconnected!!!")
check(f"he drops: the walk to him is called off ({called_off})", called_off and called_off[0][0] == DROP)
check(f"…and we wait for him ({cb.fetch}, {cb.missing})",
      cb.fetch is None and (cb.missing.get("Tommy") or {}).get("why") == "dropped")

# 4. party items: not asked of a member who logged off
fresh()
w, e = s.world, b.errands
RAFT = w.item_names["log raft"]["num"]
g.party = {"Miserable": {"t": time.time()}, "Tommy": {"t": time.time()}, "Dimebag": {"t": time.time()}}
cb.feed_line("Tommy just disconnected!!!")
mp = SimpleNamespace(title="Go to 3/632 The Iceforge", steps=[])
e.party_check(mp, False, [frozenset({RAFT})])
check(f"@have asked of Dimebag, not of Tommy (logged off) ({sent})",
      "/Dimebag @have log raft" in sent and not any(x.startswith("/Tommy @have") for x in sent))
e.asking = None
sent.clear(); g.party = {"Miserable": {"t": time.time()}, "Tommy": {"t": time.time()}}
check("…only Tommy in the party: nothing to ask", not e.party_check(mp, False, [frozenset({RAFT})]) and not sent)
e.asking = None

# 5. waiting for the party to come through a portal: not for one who logged off
fresh()
g.candidates = [HOME]
g.party = {"Miserable": {"t": time.time()}, "Tommy": {"t": time.time()}}
cb.feed_line("Tommy just disconnected!!!")
b._bring = {"names": ["Tommy"], "cmd": "go rift", "dest": HOME, "from": DROP, "t": time.time() - 40}
held = b._waiting_for_party_through(time.time())
check(f"portal wait: not held for Tommy (logged off) ({held}, {b._bring}, {sent})",
      not held and b._bring is None and not any(x.startswith("/Tommy") for x in sent))


print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
