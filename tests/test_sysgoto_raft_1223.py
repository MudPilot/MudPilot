"""(Dan 12-23) Tank's Multi Go to, queen ant 9/717 → Black Orc Boss 9/497: 'sys goto rhu' was taken because the way on
from where it lands (2/2519) is shorter — but it swims the Silver River, and the raft check had only seen the dry
walking way. 25 river rooms with no raft, hung up at 83 HP. A sys goto whose way on needs a raft the walk doesn't is
skipped (walk instead); with a raft in the pack it's fine."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, tokens
config.DATA_DIR = tempfile.mkdtemp(prefix="mp_sysraft_")
from mudpilot.session import Session
from mudpilot.worlddb import WorldDB
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None
st.host, st.port, st.sys_gotos = "omniversebbs.com", 3237, True
s = Session(st); s._no_log_file = True
s.world = WorldDB(os.path.join(HERE, "mudpilot", "bundled", "Stock.db"))
b, gs, w = s.bot, s.state, s.world
logs = []
b.log = lambda m, *a, **k: logs.append(m)
tokens._REALMS = None
tr = tokens.router(b)
b._goto_auto = None
gs.party = {}
for nm_, land in (("rhu", (2, 2519)), ("kha", (6, 1249)), ("sil", (1, 2189))):
    tr._sys_learn(nm_, land)
here, orc = (9, 717), (9, 497)
gs.set_room(here)
walk = w.route(here, orc)
check(f"walking 9/717 → 9/497 ({len(walk) if walk else None} rooms)", walk)
check(f"…needs no raft ({tr._unheld_carry(here, walk, set())})", not tr._unheld_carry(here, walk, set()))
on = w.route((2, 2519), orc)
need = tr._unheld_carry((2, 2519), on, set())
check(f"from where 'sys goto rhu' lands the way on swims a river ({len(on) if on else None} rooms, needs {need})", need)
b.held_items = lambda: set()
sc = tr.shortcut(here, orc, walk)
check(f"no raft: not 'sys goto rhu' ({sc and sc[1].get('cmd')})", not (sc and "rhu" in (sc[1].get("cmd") or "")))
raft = next(iter(next(iter(need))))
b.held_items = lambda: {raft}
sc = tr.shortcut(here, orc, walk)
check(f"with a raft in the pack: the sys goto is fine ({sc and sc[1].get('cmd')})", sc is not None)

# any plan the walker makes (a re-plan, a sys goto) that crosses water with no raft: back to goto(), which fetches one
# first or doesn't go (Dan 12-23: "it should always get a raft if its going on the water or just not go")
pl = b.pilot
pl.target = orc
plan = pl._steps((2, 2519), on)
check(f"walker plan from 2/2519 built ({len(plan) if plan else None} steps)", plan)
calls, stops = [], []
b.goto_bg = lambda *a_, **k: calls.append((a_, k))
b.stop = lambda why="", *a_, **k: stops.append(why)
b.held_items = lambda: set()
check("no raft: the plan isn't walked", pl._needs_boat(plan) is True)
check(f"…handed back to Go to ({calls[:1]})", len(calls) == 1 and calls[0][0][0] == orc)
check(f"…said why ({[l for l in logs if 'crosses water' in l][-1:]})", any("crosses water" in l for l in logs))
check("…again straight after: stops, doesn't swim", pl._needs_boat(plan) is True and stops and "not swimming" in stops[-1])
b.held_items = lambda: {raft}
check("with a raft: walked as planned", pl._needs_boat(plan) is False)
check("a dry plan: walked", pl._needs_boat(pl._steps(here, walk)) is False)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
