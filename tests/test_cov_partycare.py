"""Coverage (bug hunt 2026-11-29): partycare's whole round — '@held' / '@blind' reports, cures seen from anyone,
poison from 'par' flags, the cure cast (6 s apart, 3 tries, only on a member in the room), freedom waiting on heals,
and my own '@held' / '@ok'."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
x, g, b = s.bot.x, s.state, s.bot
care = x.care
sent = []
x.send = lambda c, *a, **k: sent.append(c)
x._is_spell = lambda c: c.split()[0] in ("cupo", "cubl", "free")
b.slot_free = lambda: True
st.cure_poison_cmd, st.cure_blind_cmd, st.freedom_cmd = "cupo", "cubl", "free"
st.cure_disease_cmd = ""
st.party_cures = True
now = time.time()
g.party = {"Miserable": {"hp": 100, "t": now, "flags": ""}, "Revolution": {"hp": 100, "t": now, "flags": ""}}
g.view = RoomView("Hall", {"N"}, players=["Revolution"])
g.max_hp, g.hp, g.max_ma, g.ma = 100, 100, 100, 100
g.resting = False

care.feed_line('Revolution says "@blind"')
check("'@blind' from a member noted", "blind" in care.cond.get("Revolution", {}))
care.feed_line('Stranger says "@blind"')
check("not from a stranger", "Stranger" not in care.cond)
care.feed_line('Miserable says "@held"')
check("not from me", "held" not in care.cond.get("Miserable", {}))
check("tick casts the cure on them", care.tick() and sent[-1] == "cubl Revolution")
check("not again within 6 s", not care.tick())
care._tried[("Revolution", "blind")] = 0
care.tick()
care._tried[("Revolution", "blind")] = 0
care.tick()
care._tried[("Revolution", "blind")] = 0
check("3 tries then waits for a fresh report", not care.tick() and sent.count("cubl Revolution") == 3)
care.feed_line("Bob casts cure blindness on Revolution!")
check("a cure from anyone clears it", "blind" not in care.cond.get("Revolution", {}))

g.party["Revolution"]["flags"] = "P"
g.party_seq = getattr(g, "party_seq", 0) + 1
check("par 'P' = poisoned", "Poisoned" in care.conditions("Revolution"))
g.view = RoomView("Hall", {"N"}, players=[])
check("not in the room: no cast", not care.tick())
g.view = RoomView("Hall", {"N"}, players=["Revolution the Druid"])
check("in the room: cure poison", care.tick() and sent[-1] == "cupo Revolution")
g.party["Revolution"]["flags"] = "R"
g.party_seq += 1
check("clean par clears poison, shows resting", care.conditions("Revolution") == ["Resting"])

care.feed_line("Revolution telepaths: @held")
check("@held holds the walk", "member down" in getattr(b, "holds", {}))
st.rest_below_hp = 80
g.hp = 50
check("held + I need a rest: heals first, no freedom", care.healing_first() and not care.tick())
g.hp = 100
g.party["Revolution"]["t"] = time.time() + 1          # a par after the report
st.party_heal = False
check("healed up: freedom", care.tick() and sent[-1] == "free Revolution")
care.feed_line("Revolution says @ok")
check("@ok clears held and releases the walk", "held" not in care.cond.get("Revolution", {})
      and "member down" not in getattr(b, "holds", {}))
care.cond["Revolution"] = {"blind": time.time() - 200}
check("a stale report (2 min) is dropped", "Blind" not in care.conditions("Revolution") and "blind" not in care.cond["Revolution"])

n0 = len(sent)
st.cure_blind_cmd = ""
care.report_mine("blind", True)
care.report_mine("blind", True)
check("my blindness reported once", sent[n0:] == ["@blind"])
st.cure_blind_cmd = "cubl"
care.report_mine("disease", True)
check("disease with no cure of mine: reported", sent[-1] == "@diseased")
care.report_mine("held", True)
care.report_mine("knocked", True)
care.report_mine("held", False)
check("still knocked down: no @ok yet", sent[-1] != "@ok")
care.report_mine("knocked", False)
check("back on my feet: @ok", sent[-1] == "@ok")
n1 = len(sent)
care.report_mine("blind", True)
check("blind with my own cure: not reported", len(sent) == n1)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
