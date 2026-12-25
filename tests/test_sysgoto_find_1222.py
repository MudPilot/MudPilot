"""(Dan 12-22) 1. Hog walked ~140 rooms to Gnome Village where 'sys goto kha' lands 17 away: the 'This realm has goto's'
box was off. Once a sys goto has worked on a realm, Go to plans with them (the setting isn't touched; the low-HP
escape still goes by it). A Find / Multi Go to you started counts as yours (sys goto allowed).
2. Find by monster number: two master assassins share the name — the Bosses tab / Goto row says which."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, tokens
config.DATA_DIR = tempfile.mkdtemp(prefix="mp_sys_")
from mudpilot.session import Session
from mudpilot.worlddb import WorldDB
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None
st.host, st.port, st.sys_gotos = "omniversebbs.com", 3237, False
s = Session(st); s._no_log_file = True
s.world = WorldDB(os.path.join(HERE, "mudpilot", "bundled", "Stock.db"))
b, gs, w = s.bot, s.state, s.world
logs = []
b.log = lambda m, *a, **k: logs.append(m)

tokens._REALMS = None
check("setting off, nothing proven: no sys goto planning", not tokens.sys_enabled(st))
tr = tokens.router(b)
here, gnome = (1, 2189), (6, 549)
gs.set_room(here)
walk = w.route(here, gnome)
check(f"walking Silvermere → Gnome Village is long ({len(walk) if walk else None})", walk and len(walk) > 100)
check("…no shortcut while not enabled", tr.shortcut(here, gnome, walk) is None)
# a sys goto that lands where it should: the realm has them
b._goto_auto = None
tr._sys_learn("kha", (6, 1249))
check("landing proves the realm", tokens.sys_enabled(st))
check(f"…said so once ({[l for l in logs if 'has sys goto' in l]})", sum("has sys goto" in l for l in logs) == 1)
check("…the setting itself untouched", st.sys_gotos is False)
tokens._REALMS = None
check("…remembered across restarts", tokens.sys_enabled(st))
st2 = config.Settings(); st2.host, st2.port = "paramud.mudinfo.net", 2323
check("…another realm isn't", not tokens.sys_enabled(st2))
# landings learned before the update count (Hog had used sys goto already)
import json
os.remove(tokens._realms_file()); tokens._REALMS = None; tokens._OLD_CHECKED = False
check("old sys_gotos.json in the folder: enabled", tokens.sys_enabled(st) and os.path.exists(tokens._realms_file()))
gs.party = {}
sc = tr.shortcut(here, gnome, walk)
check(f"Go to Gnome Village: sys goto kha ({sc and sc[1].get('cmd')}, {len(sc[2]) if sc else None} rooms on)",
      sc and sc[1].get("cmd", "").startswith("sys goto kh") and len(sc[2]) < 30)
b._goto_auto = (6, 549)
check("…not on an automatic Go to (comeback etc.)", tr.shortcut(here, gnome, walk) is None)
src = open(os.path.join(HERE, "mudpilot", "automation.py"), encoding="utf-8").read()
check("a Find / Multi Go to / @name meet counts as yours",
      'by.startswith(("monfind.", "multigoto.", "meet.", "bosshunt.", "questrun."))' in src)
# (Dan 12-24) the party-flags re-plan of a quest run's Go to keeps it the quest run's: sys goto allowed
def _owner(by, prev="?"):
    if prev != "?":
        b._goto_auto = prev
    b._goto_by_next = by
    try:
        b.goto(gnome)
    except Exception as ex:
        print("goto:", ex)
    b.stop("test")
    return b._goto_auto
check("questrun's Go to: yours", _owner("questrun.go") is None)
check("…its party-flags re-plan stays yours", _owner("partyflags.tick", None) is None)
b._goto_yours = None
check("a comeback's Go to: not yours", _owner("comeback.tick") == tuple(gnome))
check("…its party-flags re-plan stays not yours", _owner("partyflags.tick", tuple(gnome)) == tuple(gnome))
b._goto_yours = (tuple(gnome), time.time() - 7200)
check("an hour-old Go to of yours doesn't count", _owner("comeback.tick") == tuple(gnome))

# 2. Find by number
mas = [m for m in w.monsters.values() if (m.get("name") or "").lower() == "master assassin"]
check(f"two master assassins on the stock map ({[m['num'] for m in mas]})", len(mas) >= 2)
if len(mas) >= 2:
    a_, b_ = mas[0], mas[1]
    room = (a_.get("spawn_rooms") or [here])[0]
    s.monfind.start(f"master assassin at {room[0]}/{room[1]}", by="test", num=b_["num"])
    r = s.monfind.run
    check(f"Find with a number looks for that one only ({r and r['nums']})", r and r["nums"] == {b_["num"]})
    s.monfind.stop("test")
    s.monfind.start("master assassin", by="test")
    r = s.monfind.run
    check(f"…typed '@find master assassin' still takes either ({r and r['nums']})", r and len(r["nums"]) >= 2)
    s.monfind.stop("test")
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
