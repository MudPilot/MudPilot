"""party_live (bug hunt 2026-12-06, party Miserable + Revolution logs/traces 12-05/06):
1. the @where answer naming the leader's own room (a sneaking follower walks in silently after the room shows) left a
   fetch 'going' that later stopped the loop 'Found Revolution on the way' (36 of 56 answers);
2. the stuck watchdog stopped a Go to mid-voyage (Terra Fuego crossing ~8 min > 5-min watchdog) and told the phone;
3. a knock-down that splits the party: the 'member down' hold kept the leader a room away for the full 30 s, and the
   member's @ok (said once up) was lost while out of the party.
(The @wait (confused) → no @ok half is rbox_live's patch.)"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session

fails = 0
def check(name, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + name)
    fails += 0 if ok else 1

st = config.Settings(); st.save = lambda: None; st.my_name = "Revolution"
s = Session(st); s._no_log_file = True
out = []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): out.append(x)
    def close(self): self.connected = False
s.telnet = T()
x = s.bot.x
def line(t):                                  # the order session._line uses
    s.comeback.feed_line(t); s.msgrules.feed_line(t); s.bot.note_line(t)

# 1. leader side: the @where answer names the room we're standing in (Sneak by: the follower sneaks in after our room
#    shows, so 'Also here' never lists them — 36 of 56 answers on 12-05/06). They're with us: no fetch left 'going'
#    that later stops the loop with 'Found Revolution on the way'.
from mudpilot.megamud_files import path_from_route
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st2 = config.Settings(); st2.save = lambda: None; st2.my_name = "Miserable"; st2.char_level = 47
m = Session(st2, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); m._no_log_file = True
sent = []
m.send = lambda c, from_bot=False: sent.append(c)
g, b, cb = m.state, m.bot, m.comeback
g.party = {"Miserable": {"t": time.time()}, "Revolution": {"t": time.time()}}
b.x._own_party = True
rooms = [(9, 1292), (9, 1293), (9, 1294), (9, 1295), (9, 1296)]
g.candidates = [rooms[0]]
b.goto((9, 1425))
cb.last_seen = {"revolution": (rooms[0], time.time() - 40)}
for r in rooms:
    g.history.append(r)
g.candidates = [rooms[-1]]
sent.clear(); cb.tick()
check(f"30 s without seeing Revolution: @where ({sent})", "/Revolution @where" in sent)
was = b.walking
cb.answer("Revolution", "{Caves of Chaos - map 9 room 1296; exits: n, s}")
check(f"answer names our own room: nothing left to fetch ({cb.fetch})", cb.fetch is None)
check(f"…the walk just carries on ({b.walking}, {b.status!r})", was and b.walking and "Found" not in (b.status or ""))
check("…and they count as seen just now", time.time() - cb.last_seen["revolution"][1] < 5)
# one room behind is still fetched as before
cb._scatter_asked = {}; cb.last_seen = {"revolution": (rooms[0], time.time() - 40)}
sent.clear(); cb.tick()
cb.answer("Revolution", "{Caves of Chaos - map 9 room 1295; exits: n, s}")
check(f"a room behind: still going to get them ({cb.fetch and cb.fetch.get('phase')})", cb.fetch and cb.fetch["phase"] == "going")

# 2. the stuck watchdog at sea: 'Boarding — about 8 min at sea' and 5 min in, 'Watchdog: no progress for 5 min' stopped
#    the Go to and sent 'Stuck' to the phone (party 12-05 23:13 → 23:18)
b.stop("test"); cb.fetch = None
w = m.world
st2.watchdog_on, st2.watchdog_mins = True, 5
m.telnet = T(); m._entered = True
wd = m.watchdog
lp = path_from_route(w, (1, 3), w.route((1, 3), (1, 16)) + w.route((1, 16), (1, 3)), name="L")
g.candidates = [(1, 3)]; g.party = {}
b.start_path(lp, loop=True, checked=True)
b._boat = {"land": (14, 1812), "until": time.time() + 200, "secs": 480, "from": (14, 759), "ship": set()}
wd.tries = []; wd._moving(); wd._progress_t = time.time() - 400
wd.tick()
check(f"at sea 6+ min: not 'stuck' ({wd.tries}, walking={b.walking})", not wd.tries and b.walking)
b._boat["until"] = time.time() - 1                  # the voyage (+90 s slack) is long over: stuck again counts
wd._moving(); wd._progress_t = time.time() - 400
wd.tick()
check(f"…once the voyage is long over, the watchdog works again ({len(wd.tries)})", len(wd.tries) == 1)

# 3. a knock-down splits the party (Revolution 'Told the party: @held', 'is no longer following'; party 12-05/06: 14 of 22
#    waited out the full 30 s). Leader: the 'member down' hold mustn't stop the one-room walk back to them.
g.party = {"Miserable": {"t": time.time()}, "Revolution": {"t": time.time()}}
b.stop("test"); wd.tries = []; st2.watchdog_on = False
m.state.candidates = [(9, 1296)]
b.goto((9, 1425))
m.bot.x.care.feed_line('Revolution says "@held"')
check(f"@held → walk held ({b.walk_holds()})", "member down" in b.walk_holds())
cb.fetch = {"name": "Revolution", "phase": "going", "room": (9, 1295), "t": time.time()}
check(f"…but walking back to them isn't held ({b.walk_holds()})", "member down" not in b.walk_holds())
cb.fetch = {"name": "Buddy", "phase": "going", "room": (9, 1295), "t": time.time()}
check("…fetching someone else: still held for Revolution", "member down" in b.walk_holds())
cb.fetch = None
# follower: up again while still out of the party → @ok once back in
out.clear(); x.care._reported = set(); s.state.party = {"Revolution": {}, "Miserable": {}}
x.care.report_mine("knocked", True)
check(f"knocked down → @held ({out})", "@held" in out)
s.state.party = {}; out.clear()
x.care.report_mine("knocked", False)
check(f"up while the party's split: nobody to tell yet ({out})", not out)
x.care.tick()
check(f"…still out: nothing ({out})", not out)
s.state.party = {"Revolution": {}, "Miserable": {}}
x.care.tick()
check(f"back in the party → @ok ({out})", out == ["@ok"])
out.clear(); x.care.tick()
check(f"…once ({out})", not out)
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
