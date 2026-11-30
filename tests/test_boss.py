"""2026-11-29 bug hunt (boss): the boss a Go to is for is never a stop or a wall on the way (Go to 'Bloody Executioner-17
591' stopped before him at 17/594); a way round every boss you'd stop before is taken even when it passes a boss you'd
just fight (Go to Lud's Smithy walked up to the Bloody Executioner, 78 steps, when 88 went round him); Alt+R's
'go in' ends with the walk."""
import os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_boss"))
from types import SimpleNamespace
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import Step
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.boss_no_stop = []
st.stop_before_boss = True; st.boss_route_round = True; st.boss_stop_pct = 40
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
logs = []; s.log = lambda m, *a, **k: logs.append(m)
s.bosses.save = lambda: None; s.bosses.data = {}
b = s.bot
b.hostile = lambda rec: True
b.st.max_hp = b.st.hp = 1000
w = s.world
EXEC = [(17, 591), (17, 592), (17, 593), (17, 594)]
check("the Bloody Executioner lives in 17/591-594",
      all(any(x["name"] == "Bloody Executioner" for x in w.bosses_by_room().get(k, [])) for k in EXEC))

# 1. Go to the Bloody Executioner (17/591): not walled off in its other rooms, not stopped before at 17/594
b.st.candidates = [(17, 748)]
r = b.plan_route((17, 748), (17, 591))
check(f"Go to 17/591 goes the short way through his row ({len(r) if r else None} steps, not ~103)",
      r is not None and len(r) < 40)
step = Step("0", 0, "W", room=(17, 595), dest=(17, 594))
b.path = SimpleNamespace(title="Go to 17/591 Blackwood Forest, Winding Trail", filename=None, steps=[step, step])
b.walking, b.idx, b.loop = True, 0, False
b._goto_target = (17, 591)
check("…no stop before him at 17/594 on the way", b._boss_ahead(step) is False and not getattr(b, "_boss_hold", None))
b._goto_target = (17, 2438)
b.path = SimpleNamespace(title="Go to 17/2438 Lud's Smithy", filename=None, steps=[step, step])
check("a Go to somewhere else still stops before him", b._boss_ahead(step) is True)
b._boss_hold = None
b.path = SimpleNamespace(title="Some loop", filename=None, steps=[step, step]); b.loop = True; b._goto_target = (17, 591)
s.clock = SimpleNamespace(left=lambda now=None: None, period=5.0)
s.servertick.anchor = 0
check("a loop (leftover Go to target) still stops before him", b._boss_ahead(step) is True)
b._boss_hold = None; b.walking = False; b.path = None

# 2. a way round the stop-for boss that passes only a boss you'd fight
b.st.max_hp = b.st.hp = 6000          # the midnight unicorn is easy now; Bloody Executioner and Banished One aren't
b.st.candidates = [(17, 686)]
logs.clear()
r = b.plan_route((17, 686), (17, 2438))
tos = [ex.to for ex in r] if r else []
check(f"round the Bloody Executioner ({len(tos)} steps)", r is not None and not any(k in tos for k in EXEC))
check("…said so", any("Going round" in m for m in logs))
b.st.max_hp = b.st.hp = 1000          # every way has a boss you'd stop before: as before, up to his room
r = b.plan_route((17, 686), (17, 2438))
check("no way round every stop-for boss: the short way, as before", r is not None and len(r) == 78)

# 3. Alt+R is for that walk only
b._boss_ok = (17, 594)
b.stop("Stopped by you")
check("stop ends Alt+R's 'go in'", getattr(b, "_boss_ok", None) is None)
b._boss_ok = (17, 591)
s.bosshunt.active = {"num": 811, "name": "Bloody Executioner"}
b.stop("Stopped: Go to 17/591 takes over")
check("…but not a boss hunt's", b._boss_ok == (17, 591))
s.bosshunt.active = None
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
