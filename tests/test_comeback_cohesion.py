"""12-20 hunt (cohesion / comeback):
1. A member re-sends @comeback every minute (omniv1 12-19 17:16-17:22, Tommy back at the temple): each one planned the
   Go to again — with its 90 s route question — so the leader walked ~30 s in every 2 minutes. Already on the way to
   that room: no new plan.
2. 0.8.296's 'found, not in the party → invite' needed a 'par' from the last 60 s: one read before the game dropped
   them still listed them, and the leader walked off. Now a 'par' from before the trip to them is checked again.
3. In a party of two the dropped member leaves 'You are not in a party' (own-party flag cleared) — it still invites.
4. A follower walking to its leader (teleport 'come to me') never invites the leader.
5. 'Your party has been disbanded' with two members gone: the second is fetched after the first, not forgotten."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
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
g, cb, r, b = s.state, s.comeback, s.remote, s.bot
room = (17, 1640)
g.candidates = [(17, 1638)]
g.party = {"Tommy": {"t": time.time()}, "Dimebag": {"t": time.time()}}
b.x._own_party = True

# 1. the same @comeback again while walking there: no second plan
plans = []
r._goto_bg = lambda who, key, where: (plans.append(key), f"walking to {where}")[1]
r.c_comeback("Dimebag", "17 1640")
b.walking, b._goto_target = True, room
msg = r.c_comeback("Dimebag", "17 1640")
check(f"repeat @comeback while on the way: not planned again ({plans}, '{msg}')", len(plans) == 1)
check("…still fetching them", cb.fetch and cb.fetch["phase"] == "going" and cb.fetch["room"] == room)
r.c_comeback("Dimebag", "17 1641")
check(f"…a different room is a new trip ({plans})", len(plans) == 2)
b.walking = False; b._goto_target = None

# 2. a 'par' from before the trip still lists him: ask again before walking off
cb.fetch = None; sent.clear(); g.candidates = [(17, 1638)]
g.party = {"Tommy": {"t": time.time()}, "Dimebag": {"t": time.time()}}
g.party_read_at = time.time() - 5                  # (read before he was dropped)
r.c_comeback("Dimebag", "17 1640"); cb.fetch["no_invite"] = True
cb.fetch["t"] = time.time()
g.candidates = [room]; b.walking = False
cb.tick(); cb.tick()
check(f"found, last 'par' from before the trip: asks 'par' ({sent})", "par" in sent and "invite Dimebag" not in sent)
check("…and waits for it", cb.fetch is not None)
g.party = {"Tommy": {"t": time.time()}}; g.party_read_at = time.time() + 0.01
cb.tick()
check(f"…the answer doesn't list him: invites him ({sent})", "invite Dimebag" in sent)
g.party = {"Tommy": {"t": time.time()}, "Dimebag": {"t": time.time() + 1}}
cb.tick()
check("…joined: done", cb.fetch is None)
# …and still listed in the fresh one: carries on, no invite
cb.fetch = None; sent.clear(); g.candidates = [(17, 1638)]
g.party_read_at = time.time() - 5
r.c_comeback("Dimebag", "17 1640"); cb.fetch["no_invite"] = True; cb.fetch["t"] = time.time()
g.candidates = [room]
cb.tick()
g.party_read_at = time.time() + 0.01
cb.tick()
check(f"fresh 'par' lists him: no invite, carries on ({sent})", "invite Dimebag" not in sent and cb.fetch is None)

# 3. a party of two: 'You are not in a party' cleared the own-party flag
cb.fetch = None; sent.clear(); g.candidates = [(17, 1638)]
g.party = {"Dimebag": {"t": time.time()}}
r.c_comeback("Dimebag", "17 1640"); cb.fetch["no_invite"] = True; cb.fetch["t"] = time.time()
g.party = {}; b.x._own_party = False; g.party_read_at = time.time() + 0.01
g.candidates = [room]
cb.tick(); cb.tick()
check(f"party of two, dropped member found: invites him ({cb.fetch})",
      cb.fetch and cb.fetch["phase"] in ("invite", "invited") and not cb.fetch.get("no_invite"))

# 4. walking to our leader after its teleport: never invite the leader
b.x._following = None                              # (the party broke: following nobody, own-party flag off)
cb.fetch = None; sent.clear(); g.candidates = [(17, 1638)]
cb.fetch = {"name": "Tommy", "phase": "going", "room": room, "back": None, "t": time.time(), "no_invite": True,
            "summoned": True}
g.party = {}; g.party_read_at = time.time() + 0.01; g.candidates = [room]
cb.tick(); cb.tick()
check(f"follower reaching its leader: no invite ({sent})", "invite Tommy" not in sent)
b.x._own_party = True

# 5. disbanded with two members gone
cb.fetch = None; cb.missing = {}; cb.queued = []; sent.clear()
g.candidates = [(17, 1638)]
cb._last_members = ["Miserable", "Tommy", "Dimebag"]
b.walking = True
cb.feed_line("Your party has been disbanded.")
check(f"disbanded: looking for the first ({cb.fetch and cb.fetch['name']})", cb.fetch and cb.fetch["name"] == "Tommy")
check(f"…the second is noted and queued ({cb.missing}, {cb.queued})",
      "Dimebag" in cb.missing and "Dimebag" in (cb.queued or []))
b.walking = False
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
