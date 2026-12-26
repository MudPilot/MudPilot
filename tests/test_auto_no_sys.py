"""Dan, 12-17: Tommy died, came back in the Silvermere temple and sent '@comeback 1 2189' every minute; Dimebag
(leader) walked off, was stopped, the next @comeback set it off again and its Go to used 'sys goto sil' — the whole
party left a boss. "This should never happen automatically." Now: a dead follower doesn't ask; only your own Go to
uses a sys goto; after you Stop going after someone, their @comeback is ignored for a while."""
import os, sys, tempfile, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", tempfile.mkdtemp(prefix="mudpilot_autonosys_"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
from mudpilot.tokens import router
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Dimebag"; st.char_level = 55; st.sys_gotos = True
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
b, w, g = s.bot, s.world, s.state
TEMPLE, ARLYSIA = (1, 2189), (17, 2259)
nb = next(e.to for e in w.room(TEMPLE).exits.values() if e.to)
g.set_room(ARLYSIA); g.carrying, g.level, g.wealth, g.party, g.in_combat = "", 55, 0, {}, False
g.view = RoomView(w.room(ARLYSIA).name, set(), [], [], [], time.time())
walk = w.route(ARLYSIA, nb)
R = router(b)
b._goto_auto = None
check("your own Go to: sys goto used", (R.shortcut(ARLYSIA, nb, walk) or (0, {}))[1].get("cmd") == "sys goto sil")
b._goto_auto = tuple(nb)
check("a Go to someone else started (@comeback, errand…): no sys goto",
      (R.shortcut(ARLYSIA, nb, walk) or (0, {}))[1].get("cmd") != "sys goto sil")

# the stamp comes from Bot.goto: a remote-started Go to is marked automatic
b._goto_auto = None
b.goto(nb)
check(f"Bot.goto from code that isn't the window marks it automatic ({b._goto_auto})", b._goto_auto == tuple(nb))
b.stop()

# 12-24 (Dan): boss hunts may sys goto — Hunt now and the timed ones; other automatic Go tos still don't
b._goto_by_next = "bosshunt._start ← bosshunt.hunt_now ← app.<lambda>"
b.goto(nb)
check(f"Hunt now (clicked): your own — sys goto allowed ({b._goto_auto})", b._goto_auto is None)
b.stop()
b._goto_by_next = "bosshunt._start ← bosshunt.tick ← automation.tick"
b.goto(nb)
check(f"timed boss hunt: sys goto allowed too ({b._goto_auto})", b._goto_auto is None)
b.stop()
b._goto_yours = None                 # (a Go to of yours to the same room within the hour: still yours — 12-24)
b._goto_by_next = "errands.tick ← automation.tick ← session.poll"
b.goto(nb)
check(f"an errand's Go to: still no sys goto ({b._goto_auto})", b._goto_auto == tuple(nb))
b.stop(); b._goto_yours = None
b.s.questrun.run = {"ab": 134, "phase": "items"}
b._goto_by_next = "errands.tick ← automation.tick ← session.poll"
b.goto(nb)
check(f"…but an errand for a quest run you started may sys goto ({b._goto_auto})", b._goto_auto is None)
b.s.questrun.run = None
b.stop()

# 12-25 (Dan): a player's @summon / @goto is asked for on purpose — may sys goto; @comeback still may not
b._goto_yours = None
s.remote._mark_asked(nb)
b._goto_by_next = "remote.<lambda>"
b.goto(nb)
check(f"@summon / @goto: sys goto allowed ({b._goto_auto})", b._goto_auto is None)
b.stop(); b._goto_yours = None
b._goto_by_next = "remote.<lambda>"
b.goto(nb)
check(f"@comeback (not marked): still no sys goto ({b._goto_auto})", b._goto_auto == tuple(nb))
b.stop(); b._goto_yours = None

# 2. after you stop going after Tommy, his @comeback is ignored
b._cb_stopped = {"tommy": time.time()}
r = s.remote.c_comeback("Tommy", "1 2189")
check(f"stopped → Tommy's @comeback ignored ({r})", r and "stopped" in r and not b.walking)
b._cb_stopped = {"tommy": time.time() - 3600}

# 3. a dead follower doesn't ask the leader to come
st2 = config.Settings(); st2.save = lambda: None; st2.my_name = "Tommy"
s2 = Session(st2, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s2._no_log_file = True
sent = []
s2.send = lambda c, *a, **k: sent.append(c)
logs2 = []
s2.log = lambda m, *a, **k: logs2.append(m)
s2.state.set_room(TEMPLE); s2.state.view = RoomView("Temple", {"N"}, [], [], [], time.time())
s2._connected_at = time.time() - 60
s2._rejoin = {"leader": "Dimebag", "t": time.time(), "tries": 0, "asked": 0, "then": None}
s2.bot.dead_hold = time.time()
try:
    s2._rejoin_tick()
except Exception as e:
    print("rejoin_tick:", e)
check(f"dead: no @comeback sent ({sent})", not any("@comeback" in c for c in sent))
s2.bot.dead_hold = 0
s2._rejoin["cb_asked"] = 0
try:
    s2._rejoin_tick()
except Exception as e:
    print("rejoin_tick:", e)
check(f"alive (you restarted it): asks as before ({sent})", any("@comeback" in c for c in sent))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
