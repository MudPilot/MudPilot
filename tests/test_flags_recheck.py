"""Qzyphus 12-11: "trying to route thru rugged plateau to darksong - seems to not be recognising grimor's guildmaster
quest flag. also not showing error dialog after first time attempting goto (only logged)".
1. Grimor answered '{GuildmasterQuest (204) = not set - …}' from a quest-flag read taken before the quest step; the
   question itself starts a fresh read there, but the leader refused on the first answer. Now a blocking answer is
   asked again once the fresh read is in, and only that decides.
2. 'Party too low for the way there' only logged — a Go to you started yourself gets the popup too."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, partyflags as PF
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
sent, logs, stops, started = [], [], [], []
b.send = lambda c, *a, **k: sent.append(c)
b.log = lambda m, *a, **k: logs.append(m)
b.stop = lambda why="", **k: stops.append(why)
s.on_alert = lambda m: None
s.on_no_route = lambda m: stops.append("popup: " + m)
b.start_path = lambda mp, loop=None, checked=False, **k: started.append(mp)
b.goto = lambda *a, **k: started.append("goto") or True
g.abil_rows[("granted", 204)] = (2, time.time())
pf = b.partyflags
pf._gets_through = lambda target, aid, v: v is not None      # 'not set' doesn't get through, a value does
MP = type("MP", (), {"title": "Go to 2/10134 Fine Pavillion", "steps": []})()


def ask():
    pf.asking = {"mp": MP, "loop": False, "target": (2, 10134), "ids": [204], "t": time.time(), "ans": {},
                 "q": {"Grimor": {204}}}


# stale 'not set', then the fresh read says 2: goes (somewhere other than the Guildmaster's office)
g.candidates = [(1, 224)]
ask()
pf.answer("Grimor", "{GuildmasterQuest (204) = not set - next step: talk to Guildmaster about 'bounty'}")
sent.clear()
r = pf.tick()
check(f"a blocking 'not set': not refused yet, asks again later ({stops}, {logs[-1:]})",
      r and not stops and pf.asking and pf.asking.get("recheck_at"))
pf.tick()
check("…nothing sent before the fresh read has had time", not sent)
pf.asking["recheck_at"] = time.time() - 1
pf.tick()
check(f"…then asks Grimor again ({sent})", sent == ["/Grimor @flags 204"])
pf.answer("Grimor", "{GuildmasterQuest (204) = 2 - done}")
pf.tick()
check(f"fresh answer 2: walks ({started}, {stops})", started and not stops)

# still 'not set' on the fresh read: refused, with the popup
started.clear(); stops.clear(); sent.clear()
ask()
pf.answer("Grimor", "{GuildmasterQuest (204) = not set}")
pf.tick()
pf.asking["recheck_at"] = time.time() - 1
pf.tick()
pf.answer("Grimor", "{GuildmasterQuest (204) = not set}")
pf.tick()
check(f"still not set: refused ({stops})", any("Grimor has no" in x for x in stops) and not started)

# the answer says the next step is a talk here: the member is asked to do it, then asked again
started.clear(); stops.clear(); sent.clear()
g.candidates = [(1, 546)]
ask()
pf.answer("Grimor", "{GuildmasterQuest (204) = not set - next step: talk to Guildmaster about 'bounty' at "
                    "Guildmaster's Office (1/546)}")
pf.tick()
check(f"talk step here: '@do ask guildmaster bounty' ({sent})", "/Grimor @do ask guildmaster bounty" in sent)
pf.asking["recheck_at"] = time.time() - 1
pf.tick()
pf.answer("Grimor", "{GuildmasterQuest (204) = 1 - next step: …}")
pf.tick()
check(f"…then their new flag lets the party go ({started}, {stops})", started and not stops)
# a talk somewhere else: not sent
sent.clear(); g.candidates = [(1, 224)]
ask()
pf.answer("Grimor", "{GuildmasterQuest (204) = not set - next step: talk to Guildmaster about 'bounty' at "
                    "Guildmaster's Office (1/546)}")
pf.tick()
check(f"talk step in another room: not asked ({sent})", not any("@do" in c for c in sent))
pf.asking = None

# 2. the level-gate refusal pops up for a Go to you started
pops = []
b._own_goto_popup = lambda target, msg: pops.append(msg)
import inspect
src = inspect.getsource(type(b).goto)
check("'party too low' refusal calls the Go to popup", "aren't big enough" in src and
      src.index("_own_goto_popup", src.index("aren't big enough")) - src.index("aren't big enough") < 400)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
