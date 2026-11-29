"""0.8.227.12 (Dan): a boss room we're only passing through — time the round and walk through it instead of stopping
before it. Only bosses that stay put (Harbinger of the Void, Type 3), not the Bloody Executioner; the end of a walk,
or no beat to time by, stops as before; a boss that turns up in the next room is remembered as following."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_boss_pass"))
from types import SimpleNamespace
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import Step
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.boss_no_stop = []; st.boss_stop_pct = 0
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
logs = []; s.log = lambda m, *a, **k: logs.append(m)
s.bosses.save = lambda: None; s.bosses.data = {}
b = s.bot
b.hostile = lambda rec: True
b.st.max_hp = 500
HARB, EXEC = (16, 10249), (17, 591)
w = s.world
check("Harbinger of the Void is a boss in 16/10249", any("Harbinger" in x["name"] for x in w.bosses_by_room().get(HARB, [])))
A, C = (16, 10248), (16, 10250)
steps = [Step("0", 0, "N", room=A, dest=HARB), Step("0", 0, "N", room=HARB, dest=C), Step("0", 0, "S", room=C, dest=A)]
mp = SimpleNamespace(title="Void loop", filename=r"C:\x\Void.mp", steps=steps)
b.path, b.walking, b.idx, b.loop = mp, True, 0, True
class Clock:
    period = 5.0; rem = 1.0; learned = True; last_round = 0
    def left(self, now=None): return (self.rem, self.rem / self.period)
s.clock = Clock()
check("stationary boss on the way, round timing known: no stop", b._boss_ahead(steps[0]) is False
      and not getattr(b, "_boss_hold", None))
check("…its room is a run-through room now", HARB in b._runthru_rooms())
check("…logged", any("on the way" in m for m in logs))
rt = b._runthru_rooms()
check("…late in the round: held at the door", b._round_wait(steps[0], rt) is True)
s.clock.rem = 4.7
check("…a round just went off: in", b._round_wait(steps[0], rt) is False)
b.idx = 1
check("…no attacking in there", b._step_flag("NOATTACK"))
# no beat to time by: stop as before
b.idx = 0; b._boss_pass = None
s.clock.left = lambda now=None: None
s.servertick.anchor = 0
check("no round timing: stops before it", b._boss_ahead(steps[0]) is True)
b._boss_hold = None
del s.clock.left
# the end of a Go to: stop
b.loop = False; b.idx = 0
mp2 = SimpleNamespace(title="Go to X", filename=None, steps=[steps[0]])
b.path = mp2
check("the end of the walk: stops before it", b._boss_ahead(steps[0]) is True)
b._boss_hold = None; b.path, b.loop = mp, True
# the Bloody Executioner follows: stop
ex = [x for x in w.bosses_by_room().get(EXEC, []) if x["name"] == "Bloody Executioner"]
check("the Bloody Executioner is in 17/591", bool(ex))
st2 = Step("0", 0, "N", room=(17, 590), dest=EXEC)
b._boss_pass = None
check("…he follows: stops before him", b._boss_ahead(st2) is True)
b._boss_hold = None
# learning: a boss that turns up in the next room
harb = [x for x in w.bosses_by_room()[HARB] if "Harbinger" in x["name"]][0]
fake = dict(harb, attack_data=dict(harb.get("attack_data") or {}, mtype=0), num=harb["num"])
b._boss_passing = (HARB, [fake], time.time())
b._boss_pass_check(HARB)
t_in = b._boss_passing[2]
b.st.view = RoomView(name="x", exits=set(), monsters=[(fake["name"], fake)], t=t_in + 1)
b._boss_pass_check(C)
check("a boss in the next room after passing: remembered as following",
      (s.bosses.data.get(str(fake["num"])) or {}).get("follows") is True and b._boss_follows(fake))
check("…logged", any("followed us" in m for m in logs))
check("…but a Type 3 (stationary) one never counts as following", not b._boss_follows(harb))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
