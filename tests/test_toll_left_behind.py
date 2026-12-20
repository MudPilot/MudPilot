"""12-14: after a boss hunt the party's Go to crossed the Silvermere toll gate; a follower with no money couldn't pay
and was left at the gate. The toll top-up never ran (the party-items check starts the walk with checked=True, which
skipped it); the follower's '@mpsync toll' got "giving them gold when we're together" and the walk went on; its three
@waits were dropped as "not in the party any more"; it sat at the gate 20 minutes. Now: the top-up runs on a checked
walk too; a toll or an @wait from a member who just dropped out sends the leader back for them; a follower left behind
for a minute asks its leader to come back for it."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

def mk(name):
    st = config.Settings(); st.save = lambda: None; st.my_name = name
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
    s.telnet.sock = object(); s._entered = True
    sent = []; s.telnet.send_line = lambda c: sent.append(c)
    logs = []; s.log = lambda m, *a, **k: logs.append(m)
    return s, sent, logs

def view(s, name, players):
    s.state.view = RoomView(name, {"E", "W"}, [], [], players, time.time()); s.state.view_seq += 1

# --- 1. a walk the party-items check started (checked=True) still tops up a member short of the toll
s, sent, logs = mk("Miserable"); b, g = s.bot, s.state
g.candidates = [(1, 1)]; g.wealth = 35000
g.party = {"Tommy": {"t": time.time()}, "Dimebag": {"t": time.time()}}
view(s, "Town Gates", ["Tommy", "Dimebag"])
s.partysync.peers = {"Tommy": {"me": {"cash": 0}, "t": time.time()}, "Dimebag": {"me": {"cash": 9000}, "t": time.time()}}
b.x._own_party = True
b.goto((1, 1383))
mp = b.path
sent.clear(); logs.clear()
s.partysync.peers["Tommy"]["me"]["cash"] = 0
b.start_path(mp, False, checked=True)
check(f"checked walk: gold handed over before the toll ({[c for c in sent if c.startswith('give')]})",
      "give 50 gold to Tommy" in sent)

# --- 2. '@mpsync toll' from a member who didn't come through: the leader goes back for them
s, sent, logs = mk("Miserable"); b, g, cb = s.bot, s.state, s.comeback
g.candidates = [(1, 1383)]; g.wealth = 35000
g.party = {"Tommy": {"t": time.time()}, "Dimebag": {"t": time.time()}}
view(s, "Main Road", ["Tommy", "Dimebag"])
b.x._own_party = True
cb.tick()                                                    # (they're members now)
b.goto((1, 1391)); b.walking = True
g.party = {"Dimebag": {"t": time.time()}}                    # par: Tommy [Invited] — not following
view(s, "Main Road", ["Dimebag"])
s.partysync.command("Tommy", "toll 500")
check(f"toll from a member left at the gate: going back for them ({[m for m in logs if 'Comeback' in m]})",
      cb.fetch and cb.fetch.get("name") == "Tommy" and "Tommy" in cb.missing)

# --- 3. an @wait from a member who dropped out a minute ago: fetch, not "not in the party any more"
s, sent, logs = mk("Miserable"); b, g, cb = s.bot, s.state, s.comeback
g.candidates = [(1, 1383)]
g.party = {"Tommy": {"t": time.time()}, "Dimebag": {"t": time.time()}}
view(s, "Main Road", ["Tommy", "Dimebag"])
b.x._own_party = True
cb.tick()
b.goto((1, 1391)); b.walking = True
g.party = {"Dimebag": {"t": time.time()}}
view(s, "Main Road", ["Dimebag"])
s.remote.c_wait("Tommy", "")
check("@wait from outside the party: going back for them", cb.fetch and cb.fetch.get("name") == "Tommy")
check("…not a hold that's dropped 20 s later", "Tommy" not in s.remote.holds)
# someone who was never in the party: just a hold, as before
s.remote.c_wait("Stranger", "")
check("a stranger's @wait isn't fetched", "Stranger" in s.remote.holds and "Stranger" not in cb.missing)

# --- 4. the follower left behind asks its leader to come back for it
f, fsent, flogs = mk("Tommy"); x, fg = f.bot.x, f.state
fg.candidates = [(1, 1381)]
x._following = "Miserable"
fg.party = {"Tommy": {"t": time.time()}}                     # (par lists Miserable as [Invited]: not ours now)
view(f, "Town Gates, Inner Bailey", [])
f.settings.leader_watch = True
x.leader_watch()
x._behind_since = time.time() - 31
x.leader_watch()
check("left behind: @wait first", any(c == "/Miserable @wait" for c in fsent))
x._behind_since = time.time() - 61
x.leader_watch()
check(f"a minute on: asks the leader to come back for it ({fsent[-1:]})", "/Miserable @comeback 1/1381" in fsent)
fsent.clear(); x.leader_watch()
check("not every tick", not any("@comeback" in c for c in fsent))

# --- 5. (12-20) the follower is still in the party (not following) when it says it couldn't pay: go back anyway
s, sent, logs = mk("Miserable"); b, g, cb = s.bot, s.state, s.comeback
g.candidates = [(1, 1383)]; g.wealth = 35000
g.party = {"Tommy": {"t": time.time()}, "Dimebag": {"t": time.time()}}
view(s, "Main Road", ["Tommy", "Dimebag"])
b.x._own_party = True
cb.tick()
b.goto((1, 1391)); b.walking = True
view(s, "Main Road", ["Tommy"])                              # Dimebag still in 'par', just not here
s.partysync.command("Dimebag", "toll 500")
check(f"toll from a member still in the party: going back for them ({[m for m in logs if 'Comeback' in m]})",
      cb.fetch and cb.fetch.get("name") == "Dimebag" and cb.fetch.get("no_invite"))
check("…and the walk holds", cb.holding() == "Dimebag")

# --- 6. (12-20) a member whose cash isn't known (died: no 'Wealth:' since) is topped up before a toll walk
s, sent, logs = mk("Miserable"); b, g = s.bot, s.state
g.candidates = [(1, 1)]; g.wealth = 35000
g.party = {"Dimebag": {"t": time.time()}}
view(s, "Town Gates", ["Dimebag"])
s.partysync.peers = {"Dimebag": {"me": {"lvl": 24}, "t": time.time()}}
b.x._own_party = True
sent.clear()
s.partysync.pay_tolls(500)
check(f"unknown cash + a toll ahead: gold handed over ({[c for c in sent if c.startswith('give')]})",
      "give 50 gold to Dimebag" in sent)
sent.clear()
s.partysync.peers = {"Dimebag": {"me": {"lvl": 24}, "t": time.time()}}
s.partysync.pay_tolls(0)
check("…but not on a walk with no toll", not any(c.startswith("give") for c in sent))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
